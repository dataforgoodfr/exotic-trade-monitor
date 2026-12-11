"""Orchestration des collectes API et archives, puis export par jeu."""

from datetime import datetime
from pathlib import Path
from time import perf_counter

import pandas as pd

from ingestion.config import CONFIG, EurostatDatasetConfig, logger
from ingestion.sources.eurostat.api import fetch_comext_data, parse_jsonstat
from ingestion.sources.eurostat.bulk import run_bulk_dataset
from ingestion.sources.eurostat.constants import compute_periods
from ingestion.sources.eurostat.export import export_atomic
from ingestion.sources.eurostat.reference import (
    available_reporters,
    load_supplementary_units,
    products_for,
)


def run_dataset(dataset: EurostatDatasetConfig) -> None:
    if dataset.bulk_directory:
        run_bulk_dataset(dataset)
        return
    run_started_at = perf_counter()  # Durée totale, archivage et export inclus
    # Utilisé pour ajouter la date d'extraction dans le jeu de données
    extracted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    reporters = available_reporters(dataset)
    products = products_for(CONFIG.eurostat.products, dataset.product_digits)
    periods = compute_periods(CONFIG.eurostat.freq, CONFIG.eurostat.start_year)
    indicators = list(dataset.measures)
    measure_columns = list(dataset.measures.values())
    supplementary_units = (
        load_supplementary_units(products, periods)
        if dataset.supplementary_units
        else {}
    )
    logger.info(
        f"[Ingestion-Eurostat] Jeu {dataset.code} : {len(reporters)} déclarants : {', '.join(reporters)}"
    )

    # Un lot par pays/année ; produits et flux restent regroupés.
    periods_by_year: dict[str, list[str]] = {}
    for period in periods:
        periods_by_year.setdefault(period[:4], []).append(period)

    all_data = []
    batch_count = 0
    empty_batches = 0
    response_bytes = 0
    for reporter in reporters:
        for year, batch_periods in periods_by_year.items():
            logger.info(
                f"[Ingestion-Eurostat] Récupération {dataset.code} : pays={reporter}, année={year}, périodes={len(batch_periods)}..."
            )
            started_at = perf_counter()  # Durée du lot : requête et conversion
            metrics: dict[str, int] = {}
            # Toute erreur interrompt la collecte avant l'archivage et l'export.
            raw = fetch_comext_data(
                products,
                CONFIG.eurostat.flows,
                batch_periods,
                reporter,
                CONFIG.eurostat.freq,
                indicators,
                metrics=metrics,
                dataset=dataset,
            )
            df = parse_jsonstat(raw, supplementary_units, dataset)
            batch_count += 1
            response_bytes += metrics["response_bytes"]
            logger.info(
                f"[Ingestion-Eurostat] Lot {reporter}/{year} : {perf_counter() - started_at:.2f} s | "
                f"JSON décompressé={metrics['response_bytes'] / 1024:.1f} Kio | "
                f"{len(df)} lignes après pivot | "
                f"{int(df[measure_columns].count().sum()) if not df.empty else 0} mesures renseignées"
            )
            if df.empty:
                empty_batches += 1
                logger.info(
                    f"[Ingestion-Eurostat] Aucune valeur renseignée : pays={reporter}, année={year}."
                )
                continue
            df["reporter_query"] = reporter  # Code pays conservé avec le libellé
            all_data.append(df)

    # ---------------------------------------------------------
    # CONSOLIDATION ET EXPORT
    # ---------------------------------------------------------

    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        # Ajouter une colonne avec la date d'extraction dans le jeu de données (heure locale pas de l'API)
        final_df["extracted_at"] = extracted_at

        output_file = export_atomic(final_df, dataset.filename)
        logger.info(f"[Ingestion-Eurostat] ✅ Export terminé : {output_file.name}")
        # Résumé affiché uniquement après une écriture réussie.
        logger.info(f"[Ingestion-Eurostat]   Fichier : {output_file}")
        logger.info(
            f"[Ingestion-Eurostat]   Taille CSV : {output_file.stat().st_size / 1024:.1f} Kio"
        )
        logger.info(
            f"[Ingestion-Eurostat]   Durée totale : {perf_counter() - run_started_at:.2f} s"
        )
        logger.info(f"[Ingestion-Eurostat]   Lignes exportées : {len(final_df)}")
        logger.info(
            f"[Ingestion-Eurostat]   Lots traités : {batch_count}, dont {empty_batches} vides"
        )
        logger.info(
            f"[Ingestion-Eurostat]   JSON décompressé reçu au total : {response_bytes / 1024:.1f} Kio"
        )
        logger.info(
            f"[Ingestion-Eurostat]   Périmètre demandé : {len(reporters)} pays, {len(products)} produits, "
            f"{len(CONFIG.eurostat.flows)} flux ; périodes {min(periods)} à {max(periods)}"
        )
    else:
        raise RuntimeError(f"Aucune donnée récupérée pour {dataset.code}.")


def run() -> Path:
    """Extrait tous les pays de chaque jeu dans son CSV, atomique par fichier.

    Le HS6 commun permet les comparaisons ; le NC8 disponible apporte le détail.
    Les jeux se recouvrent et ne sont pas additionnables.
    Une erreur interrompt le programme et empêche la publication Cellar.
    """
    for dataset in CONFIG.eurostat.datasets.values():
        run_dataset(dataset)
    return CONFIG.eurostat_output_dir
