import json
import shutil
from pathlib import Path

import pandas as pd
import requests
from pyjstat import pyjstat

from ingestion.config import CONFIG, logger

OUTPUT_DIR: Path = CONFIG.input_sources / CONFIG.eurostat.output_dir


# ---------------------------------------------------------
# RÉCUPÉRATION DES DONNÉES
# ---------------------------------------------------------
def fetch_comext_data(product, flow):
    params = {
        "format": "JSON",
        "lang": "FR",
        "freq": CONFIG.eurostat.freq,
        "reporter": CONFIG.eurostat.reporter,
        "time": CONFIG.eurostat.time,
        "flow": flow,
        "product": product,
        "indicators": CONFIG.eurostat.indicator,
    }
    response = requests.get(CONFIG.eurostat.base_url, params=params, timeout=60)
    response.raise_for_status()
    return response.json()


def parse_jsonstat(data, product, flow):
    """Parse une réponse JSON-stat en DataFrame tidy."""
    dataset = pyjstat.Dataset.read(json.dumps(data))
    df = dataset.write("dataframe")
    if not df.empty:
        df["product_query"] = product
        df["flow_query"] = flow
    return df


def run() -> None:

    # ---------------------------------------------------------
    # BOUCLE SUR LES CODES PRODUITS ET LES FLUX
    # ---------------------------------------------------------
    all_data = []

    for product in CONFIG.eurostat.products:
        for flow in CONFIG.eurostat.flows:
            logger.info("Récupération : produit=%s, flow=%s...", product, flow)
            try:
                raw = fetch_comext_data(product, flow)
                df = parse_jsonstat(raw, product, flow)
                if not df.empty:
                    all_data.append(df)
            except requests.exceptions.HTTPError as e:
                logger.error("Erreur pour produit=%s, flow=%s : %s", product, flow, e)

    # ---------------------------------------------------------
    # CONSOLIDATION ET EXPORT
    # ---------------------------------------------------------
    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)

        # Supprime le précédent téléchargement
        # TO DO : historiser dans dbt_ETM/input_sources/eurostat/archive
        if OUTPUT_DIR.exists():
            shutil.rmtree(OUTPUT_DIR)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        output_file = OUTPUT_DIR / "commerce_france_NC01_0301.csv"
        final_df.to_csv(
            output_file,
            index=False,
            sep=",",
            encoding="utf-8-sig",  # utf-8-sig évite les soucis d'accents dans Excel/SQL
        )
        logger.info("✅ Export terminé : commerce_france_NC01_0301.csv")
    else:
        logger.warning("Aucune donnée récupérée.")


if __name__ == "__main__":
    run()
