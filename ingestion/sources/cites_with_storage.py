import datetime
import io
import logging
import shutil
import sys
import zipfile
from pathlib import Path
# OSEF
import requests

from ingestion.config import CONFIG, logger
from ingestion.storage import upload_folder, upload_json

# ---------------------------------------------------------
# PARAMÈTRES (ingestion/config.yaml, instance partagée de config.py)
# ---------------------------------------------------------
OUTPUT_DIR: Path = CONFIG.cites_output_dir
OUTPUT_DIR_TEMP: Path = OUTPUT_DIR.parent / "temp"

LOAD_DATE = datetime.date.today().isoformat()
# TO DO  MAX_ARCHIVE_VERSIONS = 5  # nombre de versions conservées sur Cellar


def restore_and_exit(message: str) -> None:
    logger.error(message)
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    if OUTPUT_DIR_TEMP.exists():
        shutil.move(OUTPUT_DIR_TEMP, OUTPUT_DIR)
    sys.exit(1)


def run() -> None:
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
        restore_and_exit(f"❌ Erreur lors du téléchargement : {e}")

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
    logger.info("Nombre de fichiers CSV dans %s : %d", OUTPUT_DIR, nb_csv)
    if nb_csv == 0:
        restore_and_exit("❌ Aucun fichier CSV trouvé après extraction")

    # TO DO
    # Archive l'ANCIENNE version (celle actuellement sur Cellar) dans CITES/archive/{previous_load_date}
    # {previous_load_date} : date de son téléchargement ou à la date actuelle si l'ancienne date a été perdue/corrompue

    # Publie la nouvelle version sur Cellar et met à jour la data dans metadata.json
    upload_folder(OUTPUT_DIR, "cites/last_version")
    upload_json({"load_date": LOAD_DATE}, "cites/metadata.json")

    # Supprime le téléchargement précédemment mis dans le dossier temporaire
    if OUTPUT_DIR_TEMP.exists():
        shutil.rmtree(OUTPUT_DIR_TEMP)

    logger.info("✅ Données CITES publiées sur Cellar")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run()
