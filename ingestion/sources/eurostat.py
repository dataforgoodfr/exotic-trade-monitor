import json
import shutil
from datetime import datetime

import pandas as pd
import requests
from pyjstat import pyjstat

from ingestion.config import CONFIG, logger

OUTPUT_DIR = CONFIG.eurostat_output_dir
ARCHIVE_DIR = OUTPUT_DIR.parent / "archive"


# ---------------------------------------------------------
# RÉCUPÉRATION DES DONNÉES
# ---------------------------------------------------------
def fetch_comext_data(
    product: str, flow: str, years: list[str], reporter: str, freq: str, indicator: str
) -> dict:
    params = {
        "format": "JSON",
        "lang": "FR",
        "freq": freq,
        "reporter": reporter,
        "time": years,
        "flow": flow,
        "product": product,
        "indicators": indicator,
    }
    response = requests.get(CONFIG.eurostat.base_url, params=params, timeout=60)
    response.raise_for_status()
    return response.json()


def parse_jsonstat(data: dict, product: str, flow: str) -> pd.DataFrame:
    """Parse une réponse JSON-stat en DataFrame tidy."""
    dataset = pyjstat.Dataset.read(json.dumps(data))
    df = dataset.write("dataframe")
    if not df.empty:
        df["product_query"] = product
        df["flow_query"] = flow
        # ajouter la date de derniere MAJ retournée par l'api
        df["api_updated"] = data.get("updated")
    return df


# ---------------------------------------------------------
# PROGRAMME PRINCIPAL
# ---------------------------------------------------------
def run() -> None:
    # Utilisé pour ajouter la date d'extraction dans le jeu de données
    extracted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    all_data = []
    failures = []

    # Boucle sur les codes produits et les flux
    config = CONFIG.eurostat
    years = [str(year) for year in range(config.start_year, datetime.now().year + 1)]
    for product in config.products:
        for flow in config.flows:
            logger.info("Récupération : produit=%s, flow=%s...", product, flow)
            try:
                raw = fetch_comext_data(
                    product, flow, years, config.reporter, config.freq, config.indicator
                )
                df = parse_jsonstat(raw, product, flow)
                if not df.empty:
                    all_data.append(df)
            except requests.exceptions.HTTPError as e:
                logger.error("Erreur pour produit=%s, flow=%s : %s", product, flow, e)
                failures.append((product, flow))

    # ---------------------------------------------------------
    # CONSOLIDATION ET EXPORT
    # ---------------------------------------------------------

    # Ne pas enregistrer CSV si erreur dans la réponse API
    if all_data and not failures:
        final_df = pd.concat(all_data, ignore_index=True)
        # Ajouter une colonne avec la date d'extraction dans le jeu de données (heure locale pas de l'API)
        final_df["extracted_at"] = extracted_at

        # Historise dans dbt_ETM/input_sources/eurostat/archive
        if OUTPUT_DIR.exists():
            ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            shutil.move(str(OUTPUT_DIR), str(ARCHIVE_DIR / f"archive_{stamp}"))

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        output_file = OUTPUT_DIR / config.output_file

        final_df.to_csv(
            output_file,
            index=False,
            sep=",",
            encoding="utf-8-sig",  # utf-8-sig évite les soucis d'accents dans Excel/SQL
        )
        logger.info("✅ Export terminé : %s", output_file.name)
    else:
        raise RuntimeError(
            f"Export annulé. Échecs : {failures}"
            if failures
            else "Aucune donnée récupérée."
        )


if __name__ == "__main__":
    run()
