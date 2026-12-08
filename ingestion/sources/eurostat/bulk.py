"""Lecture et collecte des archives mensuelles NC8 au format 7z."""

import re
from datetime import datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import py7zr

from ingestion.config import logger

from .constants import BULK_ROOT, FILES_URL, FLOWS, TIME
from .datasets import Dataset
from .export import export_atomic
from .http import request_get


def read_bulk_nc8(content: bytes, dataset: Dataset) -> pd.DataFrame:
    """Ne conserve que les vrais codes NC8 ciblés, jamais les codes HS6 suffixés XX."""
    with TemporaryDirectory() as directory:
        with py7zr.SevenZipFile(BytesIO(content)) as archive:
            names = archive.getnames()
            if len(names) != 1 or Path(names[0]).name != names[0]:
                raise ValueError(
                    "Archive Eurostat inattendue : un seul fichier est attendu."
                )
            archive.extractall(path=directory)
        chunks = []
        for chunk in pd.read_csv(
            Path(directory) / names[0], dtype=str, chunksize=100_000
        ):
            chunk = chunk.loc[
                chunk["PRODUCT_NC"].isin(dataset.products) & chunk["FLOW"].isin(FLOWS)
            ].copy()
            chunks.append(chunk)
    df = pd.concat(chunks, ignore_index=True)
    columns = {
        "REPORTER": "reporter_code",
        "PARTNER": "partner_code",
        "PRODUCT_NC": "product_code",
        "FLOW": "flow_code",
        "PERIOD": "time_period",
        "TRADE_TYPE": "trade_type",
        "STAT_PROCEDURE": "stat_procedure",
        "SUPPL_UNIT": "unite_complementaire",
        **dataset.measures,
    }
    df = df[list(columns)].rename(columns=columns)
    df["time_period"] = df["time_period"].str[:4] + "-" + df["time_period"].str[4:]
    df["unite_complementaire"] = df["unite_complementaire"].replace("PST", "p/st")
    for column in dataset.measures.values():
        df[column] = pd.to_numeric(df[column], errors="raise")
    # NO_SU : aucun comptage d'individus, même si le fichier contient un zéro.
    # TODO: gérer l’absence de quantité complémentaire si les mesures sont modifiées.
    df.loc[df["unite_complementaire"].eq("NO_SU"), "quantite_complementaire"] = pd.NA
    return df.dropna(subset=list(dataset.measures.values()), how="all")


def run_bulk_dataset(dataset: Dataset) -> None:
    """Collecte les archives NC8 des périodes demandées et exporte un CSV atomique.

    Les archives sont filtrées selon TIME, puis leurs lignes selon les produits
    et flux configurés. Une absence d'archives ou de données lève RuntimeError.
    Toute erreur avant l'export préserve le CSV précédent de ce jeu.
    """
    directory = BULK_ROOT + dataset.bulk_directory
    with request_get(FILES_URL, {"dir": directory}) as response:
        months = sorted(
            set(
                re.findall(
                    re.escape(dataset.bulk_prefix) + r"(\d{6})\.7z", response.text
                )
            )
        )
    periods = {period.replace("-", "") for period in TIME}
    months = [month for month in months if month in periods]
    if not months:
        raise RuntimeError(f"Aucune archive mensuelle disponible pour {dataset.code}.")
    frames = []
    extracted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for month in months:
        filename = f"{directory}/{dataset.bulk_prefix}{month}.7z"
        with request_get(FILES_URL, {"file": filename}) as response:
            df = read_bulk_nc8(response.content, dataset)
        logger.info(
            f"[Ingestion-Eurostat] {dataset.code} {month} : {len(df)} lignes NC8"
        )
        frames.append(df)
    final = pd.concat(frames, ignore_index=True)
    if final.empty:
        raise RuntimeError(f"Aucune donnée NC8 récupérée pour {dataset.code}.")
    final["extracted_at"] = extracted_at
    export_atomic(final, dataset.filename)
    logger.info(
        f"[Ingestion-Eurostat] {dataset.code} : {len(final)} lignes exportées dans {dataset.filename}"
    )
