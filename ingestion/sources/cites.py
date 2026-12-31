import io
import logging
import shutil
import zipfile
import zlib
from pathlib import Path
from typing import NoReturn

import requests

from ingestion.config import CONFIG, logger

# ---------------------------------------------------------
# PARAMÈTRES (ingestion/config.yaml, instance partagée de config.py)
# ---------------------------------------------------------
OUTPUT_DIR: Path = CONFIG.cites_output_dir
OUTPUT_DIR_TEMP: Path = OUTPUT_DIR.parent / "temp"


def _restore_and_raise(message: str) -> NoReturn:
    logger.error(message)
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    if OUTPUT_DIR_TEMP.exists():
        shutil.move(OUTPUT_DIR_TEMP, OUTPUT_DIR)
    raise RuntimeError(message)


def run() -> Path:
    logger.info("Loading CITES trades files from %s...", CONFIG.cites.url_archive)
    OUTPUT_DIR.parent.mkdir(parents=True, exist_ok=True)

    # Déplace le fichier temporairement
    if OUTPUT_DIR.exists():
        if OUTPUT_DIR_TEMP.exists():
            shutil.rmtree(OUTPUT_DIR_TEMP)
        shutil.move(OUTPUT_DIR, OUTPUT_DIR_TEMP)

    # Téléchargement
    try:
        response = requests.get(CONFIG.cites.url_archive, timeout=120)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        _restore_and_raise(f"❌ Erreur lors du téléchargement : {e}")

    # Vérifie que le contenu téléchargé est bien un zip valide
    zip_bytes = io.BytesIO(response.content)
    if not zipfile.is_zipfile(zip_bytes):
        _restore_and_raise("❌ Le fichier téléchargé n'est pas un zip valide")

    # Extraction (is_zipfile ne détecte pas un zip abîmé à l'intérieur)
    try:
        with zipfile.ZipFile(zip_bytes) as zip_ref:
            zip_ref.extractall(OUTPUT_DIR)
    except (zipfile.BadZipFile, zlib.error) as e:
        _restore_and_raise(f"❌ Erreur lors de l'extraction du zip : {e}")
    logger.info("✅ Export terminé : %s", OUTPUT_DIR)

    # Compte le nombre de fichiers CSV directement dans OUTPUT_DIR
    nb_csv = len(list(OUTPUT_DIR.glob("*.csv")))
    logger.info("Nombre de fichiers CSV dans %s : %d", OUTPUT_DIR, nb_csv)
    if nb_csv == 0:
        _restore_and_raise("❌ Aucun fichier CSV trouvé après extraction")

    # Supprime le téléchargement précédemment mis dans le dossier temporaire
    if OUTPUT_DIR_TEMP.exists():
        shutil.rmtree(OUTPUT_DIR_TEMP)

    return OUTPUT_DIR


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run()
