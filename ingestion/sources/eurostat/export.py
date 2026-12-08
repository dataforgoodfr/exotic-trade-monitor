"""Écriture atomique des CSV et archivage de la version précédente."""

import os
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from .constants import ARCHIVE_DIR, OUTPUT_DIR
from .datasets import CN8


def export_atomic(df: pd.DataFrame, filename: str = CN8.filename) -> Path:
    """Archive par copie puis remplace le CSV sans exposer d'écriture partielle.

    Le temporaire reste sur le même système de fichiers que la destination.
    Une erreur d'écriture, d'archivage ou de remplacement préserve l'ancien CSV.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / filename
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            suffix=".tmp",
            prefix=".eurostat-",
            dir=OUTPUT_DIR.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            df.to_csv(temporary, index=False, sep=",")
            temporary.flush()
            os.fsync(temporary.fileno())
        if output_file.exists():
            ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            previous_version = ARCHIVE_DIR / f"archive_{stamp}"
            previous_version.mkdir()
            shutil.copy2(output_file, previous_version / filename)
        os.replace(temporary_path, output_file)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return output_file
