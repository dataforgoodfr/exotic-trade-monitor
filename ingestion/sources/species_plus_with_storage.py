import datetime
import gzip
import io
import json
import shutil
from pathlib import Path
from typing import Any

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


def download_archive() -> bytes:
    """Télécharge l'archive Species+ après avoir vérifié le token."""
    logger.info("Vérifie si le token existe")
    token = SETTINGS.speciesplus_token
    if token is None:
        raise RuntimeError(
            "SPECIESPLUS_TOKEN est manquant : définissez-le dans le fichier .env "
            "ou comme variable d'environnement."
        )

    headers = {"X-Authentication-Token": token.get_secret_value()}
    params = {"lang": CONFIG.species_plus.reporter}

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
    return response.content


def parse_taxon(taxon: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Sépare un taxon en lignes pour les tables principales et associées."""
    taxon_concept_id = taxon.get("id")
    taxon_tables = {"tb_taxon_concepts": [taxon]}

    for key in LIST_KEYS:
        table_name = f"tb_{key}"
        rows = taxon.pop(key, None) or []
        if table_name in {"tb_distribution_references", "tb_distribution_tags"}:
            taxon_tables.setdefault(table_name, []).extend(rows)
        else:
            taxon_tables[table_name] = rows

        for row in rows:
            row["taxon_concept_id"] = taxon_concept_id
            if key == "distributions":
                references = row.pop("references", [])
                tags = row.pop("tags", [])
                taxon_tables.setdefault("tb_distribution_references", []).extend(
                    {
                        "taxon_concept_id": taxon_concept_id,
                        "distribution_id": row["id"],
                        "reference": reference,
                    }
                    for reference in references
                )
                taxon_tables.setdefault("tb_distribution_tags", []).extend(
                    {
                        "taxon_concept_id": taxon_concept_id,
                        "distribution_id": row["id"],
                        "tag": tag,
                    }
                    for tag in tags
                )

    return taxon_tables


def parse_archive(archive: bytes) -> dict[str, list[dict[str, Any]]]:
    """Lit l'archive JSONL et rassemble les lignes de chaque table."""
    tables: dict[str, list[dict[str, Any]]] = {"tb_taxon_concepts": []}
    for key in LIST_KEYS:
        tables[f"tb_{key}"] = []

    logger.info("Découpage des taxons en tables...")
    with gzip.open(io.BytesIO(archive), "rt", encoding="utf-8") as archive_file:
        for line in archive_file:
            taxon_tables = parse_taxon(json.loads(line))
            for table_name, rows in taxon_tables.items():
                tables[table_name].extend(rows)
    return tables


def write_csvs(
    tables: dict[str, list[dict[str, Any]]],
    output_dir: Path,
    output_dir_temp: Path,
) -> None:
    """Écrit les tables en CSV et conserve temporairement la version précédente."""
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    if output_dir.exists():
        if output_dir_temp.exists():
            shutil.rmtree(output_dir_temp)
        shutil.move(output_dir, output_dir_temp)
    output_dir.mkdir(parents=True, exist_ok=True)

    for keys, value in tables.items():
        df = pd.json_normalize(value, sep="_")
        df = df.reindex(columns=COLUMNS[keys])
        df.to_csv(output_dir / f"{keys}.csv", index=False)
        logger.info("%s.csv : %s lignes", keys, len(df))
    logger.info("Export terminé : %s", output_dir)


def publish(output_dir: Path) -> None:
    """Publie les CSV et la date de chargement sur Cellar."""
    upload_folder(output_dir, "speciesplus/last_version")
    upload_json({"load_date": LOAD_DATE}, "speciesplus/metadata.json")


def run() -> None:
    logger.info(
        "Chargement des fichier de SPECIES+ depuis %s...",
        CONFIG.species_plus_download_latest_url,
    )
    """Orchestre le téléchargement, la transformation, l'écriture et la publication."""
    OUTPUT_DIR.parent.mkdir(parents=True, exist_ok=True)

    archive = download_archive()
    tables = parse_archive(archive)
    write_csvs(tables, OUTPUT_DIR, OUTPUT_DIR_TEMP)
    publish(OUTPUT_DIR)

    # Supprime le téléchargement précédemment mis dans le dossier temporaire
    if OUTPUT_DIR_TEMP.exists():
        shutil.rmtree(OUTPUT_DIR_TEMP)

    logger.info("✅ Données SPECIES+ publiées sur Cellar")


if __name__ == "__main__":
    run()
