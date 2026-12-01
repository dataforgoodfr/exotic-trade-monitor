import io
import shutil
import sys
import zipfile
from http import HTTPStatus
from pathlib import Path

import requests

from ingestion.config import CONFIG, logger

# ---------------------------------------------------------
# PARAMÈTRES (load_source/config.yaml, instance partagée de config.py)
# ---------------------------------------------------------
OUTPUT_DIR: Path = CONFIG.input_sources / CONFIG.cites.output_dir
OUTPUT_DIR_TEMP: Path = OUTPUT_DIR.parent / "temp"


def restore_and_exit(message: str) -> None:
    logger.error(message)
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    if OUTPUT_DIR_TEMP.exists():
        shutil.move(OUTPUT_DIR_TEMP, OUTPUT_DIR)
    sys.exit(1)


def run() -> None:
    logger.info(
        "📥 Téléchargement de l'archive CITES depuis %s", CONFIG.cites.url_archive
    )

    # Déplace le fichier temporairement
    # TO DO : historiser dans dbt_ETM/input_sources/CITES/archive
    if OUTPUT_DIR.exists():
        shutil.move(OUTPUT_DIR, OUTPUT_DIR_TEMP)

    # Téléchargement
    response = requests.get(CONFIG.cites.url_archive, timeout=30)
    if response.status_code != HTTPStatus.OK:
        restore_and_exit(
            f"❌ Erreur lors du téléchargement (code {response.status_code})"
        )

    # Vérifie que le contenu téléchargé est bien un zip valide
    zip_bytes = io.BytesIO(response.content)
    if not zipfile.is_zipfile(zip_bytes):
        restore_and_exit("❌ Le fichier téléchargé n'est pas un zip valide")

    # Extraction
    with zipfile.ZipFile(zip_bytes) as zip_ref:
        zip_ref.extractall(OUTPUT_DIR)
    logger.info("✅ Export terminé : %s", OUTPUT_DIR)

    # Compte le nombre de fichiers CSV directement dans OUTPUT_DIR
    nb_csv = len(list(OUTPUT_DIR.glob("*.csv")))
    logger.info("📄 Nombre de fichiers CSV dans %s : %s", OUTPUT_DIR, nb_csv)
    if nb_csv == 0:
        restore_and_exit("❌ Aucun fichier CSV trouvé après extraction")

    # Supprime le téléchargement précédemet mis dans le dossier temporaire
    if OUTPUT_DIR_TEMP.exists():
        shutil.rmtree(OUTPUT_DIR_TEMP)


if __name__ == "__main__":
    run()
