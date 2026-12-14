"""Écriture atomique des CSV et archivage de la version précédente."""

import os
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from ingestion.config import CONFIG


def export_atomic(df: pd.DataFrame, filename: str | None = None) -> Path:
    """Archive par copie puis remplace le CSV sans exposer d'écriture partielle.

    Le temporaire reste sur le même système de fichiers que la destination.
    Une erreur d'écriture, d'archivage ou de remplacement préserve l'ancien CSV.
    """
    if filename is None:
        filename = CONFIG.eurostat.datasets["cn8"].filename
    CONFIG.eurostat_output_dir.mkdir(parents=True, exist_ok=True)
    output_file = CONFIG.eurostat_output_dir / filename
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            suffix=".tmp",
            prefix=".eurostat-",
            dir=CONFIG.eurostat_output_dir.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            df.to_csv(temporary, index=False, sep=",")
            temporary.flush()
            os.fsync(temporary.fileno())
        if output_file.exists():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            previous_version = (
                CONFIG.eurostat_output_dir.parent / "archive" / f"archive_{stamp}"
            )
            previous_version.mkdir(parents=True)
            shutil.copy2(output_file, previous_version / filename)
        os.replace(temporary_path, output_file)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return output_file
