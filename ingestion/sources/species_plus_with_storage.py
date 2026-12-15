import datetime
import gzip
import io
import json
import logging
import shutil
from pathlib import Path

import pandas as pd
import requests

from ingestion.config import CONFIG, SETTINGS, logger
from ingestion.storage import upload_folder, upload_json

# ---------------------------------------------------------
# PARAMÈTRES (ingestion/config.yaml, instance partagée de config.py)
# ---------------------------------------------------------
OUTPUT_DIR: Path = CONFIG.species_plus_output_dir
OUTPUT_DIR_TEMP: Path = OUTPUT_DIR.parent / "temp"

LOAD_DATE = datetime.date.today().isoformat()
# TO DO : MAX_ARCHIVE_VERSIONS = 5 # nombre de versions conservées sur Cellar


# Une table par nom ci-dessous (préfixe "tb_").
# Les clés du taxon dont la valeur est une liste, puis les deux tables
# remplies depuis les distributions (références et tags de chaque distribution).
LIST_KEYS = [
    "synonyms",
    "accepted_names",
    "common_names",
    "cites_listings",
    "eu_listings",
    "eu_decisions",
    "distributions",
    "references",
    "distribution_references",
    "distribution_tags",
]

# Colonnes attendues pour chaque table (toujours les mêmes, dans le même ordre)
# Toutes les tables filles commencent par taxon_concept_id (clé vers tb_taxon_concepts)
COLUMNS = {
    "tb_taxon_concepts": [
        "id",
        "full_name",
        "author_year",
        "rank",
        "name_status",
        "updated_at",
        "active",
        "cites_listing",
        "eu_listing",
        "higher_taxa_kingdom",
        "higher_taxa_phylum",
        "higher_taxa_class",
        "higher_taxa_order",
        "higher_taxa_family",
    ],
    "tb_accepted_names": ["taxon_concept_id", "id", "full_name", "author_year", "rank"],
    "tb_synonyms": ["taxon_concept_id", "id", "full_name", "author_year", "rank"],
    "tb_common_names": ["taxon_concept_id", "name", "language"],
    "tb_cites_listings": [
        "taxon_concept_id",
        "id",
        "is_current",
        "appendix",
        "change_type",
        "effective_at",
        "annotation",
        "party_iso_code2",
        "party_name",
        "party_type",
        "hash_annotation_symbol",
        "hash_annotation_note",
    ],
    "tb_eu_listings": [
        "taxon_concept_id",
        "id",
        "is_current",
        "annex",
        "change_type",
        "effective_at",
        "annotation",
        "hash_annotation_symbol",
        "hash_annotation_note",
        "party_iso_code2",
        "party_name",
        "party_type",
    ],
    "tb_eu_decisions": [
        "taxon_concept_id",
        "id",
        "notes",
        "start_date",
        "is_current",
        "eu_decision_type_name",
        "eu_decision_type_description",
        "eu_decision_type_type",
        "geo_entity_iso_code2",
        "geo_entity_name",
        "geo_entity_type",
        "start_event_name",
        "start_event_date",
        "start_event_url",
        "source_code",
        "source_name",
        "term_code",
        "term_name",
    ],
    "tb_distributions": ["taxon_concept_id", "id", "iso_code2", "name", "type"],
    "tb_distribution_references": ["taxon_concept_id", "distribution_id", "reference"],
    "tb_distribution_tags": ["taxon_concept_id", "distribution_id", "tag"],
    "tb_references": ["taxon_concept_id", "id", "citation", "is_standard"],
}


def run() -> None:
    logger.info(
        "Chargement des fichier de SPECIES+ depuis %s...",
        CONFIG.species_plus_download_latest_url,
    )
    OUTPUT_DIR.parent.mkdir(parents=True, exist_ok=True)

    logger.info("Vérifie si le token existe")
    token = SETTINGS.speciesplus_token
    if token is None:
        raise RuntimeError(
            "SPECIESPLUS_TOKEN est manquant : définissez-le dans le fichier .env "
            "ou comme variable d'environnement."
        )

    # Définition des paramètres essentielle à l'appel de l'api
    headers = {"X-Authentication-Token": token.get_secret_value()}
    params = {"lang": CONFIG.species_plus.reporter}

    # --- 1. Appel de l'API pour obtenir l'url de téléchargement la plus récente ----------------
    logger.info("Appel de l'API Species+ : obtention de l'url de téléchargement")
    try:
        response = requests.get(
            CONFIG.species_plus_download_latest_url,
            headers=headers,
            params=params,
            timeout=CONFIG.species_plus.timeout_seconds,
        )
        response.raise_for_status()  # arrête tout si l'appel à l'API a échoué
    except requests.exceptions.SSLError as exc:
        logger.error("Erreur SSL : %s", exc)
        raise
    except requests.exceptions.ConnectionError as exc:
        logger.error("Erreur de connexion : %s", exc)
        raise
    except requests.exceptions.Timeout as exc:
        logger.error("Timeout : %s", exc)
        raise
    except requests.exceptions.HTTPError as exc:
        logger.error("Erreur HTTP : %s", exc)
        raise
    except requests.exceptions.RequestException as exc:
        logger.error("Autre erreur de requête : %s", exc)
        raise

    size_mib = len(response.content) / (1024 * 1024)
    logger.info("Fichier récupéré depuis %s (%d Mio)", response.url, size_mib)

    # --- 2. Découpage : une ligne par taxon + des tables filles --------------
    # Une liste vide par table ; tb_taxon_concepts = table principale (un taxon par ligne)
    tables = {"tb_taxon_concepts": []}
    for key in LIST_KEYS:
        tables[f"tb_{key}"] = []

    logger.info("Découpage des taxons en tables...")
    # Lecture du gzip en mémoire, ligne par ligne (un objet JSON par ligne = un taxon)
    with gzip.open(io.BytesIO(response.content), "rt", encoding="utf-8") as f:
        for line in f:
            taxon = json.loads(line)
            taxon_concept_id = taxon.get("id")
            for keys, value in tables.items():
                name = keys.removeprefix("tb_")
                # Retire la liste du taxon (pour qu'elle ne reste pas dans la table principale)
                to_add = taxon.pop(name, None)
                if to_add:
                    for row_dict in to_add:
                        # Ajoute l'id du taxon à chaque ligne fille (clé étrangère)
                        row_dict["taxon_concept_id"] = taxon_concept_id
                        # Les références et tags d'une distribution vont dans leurs propres tables
                        if keys == "tb_distributions":
                            for reference in row_dict.pop("references", []):
                                tables["tb_distribution_references"].append(
                                    {
                                        "taxon_concept_id": taxon_concept_id,
                                        "distribution_id": row_dict["id"],
                                        "reference": reference,
                                    }
                                )
                            for tag in row_dict.pop("tags", []):
                                tables["tb_distribution_tags"].append(
                                    {
                                        "taxon_concept_id": taxon_concept_id,
                                        "distribution_id": row_dict["id"],
                                        "tag": tag,
                                    }
                                )
                    value.extend(to_add)
            # Le reste du taxon va dans la table principale
            tables["tb_taxon_concepts"].append(taxon)

    # Remplace les anciens CSV seulement après le téléchargement et le parsing.
    if OUTPUT_DIR.exists():
        if OUTPUT_DIR_TEMP.exists():
            shutil.rmtree(OUTPUT_DIR_TEMP)
        shutil.move(OUTPUT_DIR, OUTPUT_DIR_TEMP)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for keys, value in tables.items():
        # json_normalize transforme les dictionnaires imbriqués en colonnes : {"a": {"b": 1}} -> a_b
        df = pd.json_normalize(value, sep="_")
        df = df.reindex(
            columns=COLUMNS[keys]
        )  # colonnes fixes ; colonne absente → vide
        df.to_csv(OUTPUT_DIR / f"{keys}.csv", index=False)
        logger.info("%s.csv : %s lignes", keys, len(df))
    logger.info("Export terminé : %s", OUTPUT_DIR)

    # Publie la nouvelle version sur Cellar et met à jour la data dans metadata.json
    upload_folder(OUTPUT_DIR, "speciesplus/last_version")
    upload_json({"load_date": LOAD_DATE}, "speciesplus/metadata.json")

    # Supprime le téléchargement précédemment mis dans le dossier temporaire
    if OUTPUT_DIR_TEMP.exists():
        shutil.rmtree(OUTPUT_DIR_TEMP)

    logger.info("✅ Données SPECIES+ publiées sur Cellar")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run()
