"""Collecte les données Eurostat puis publie les CSV sur Cellar."""

import datetime
import logging
import sys

from ingestion.config import CONFIG
from ingestion.sources import eurostat
from ingestion.storage import upload_folder, upload_json

REMOTE_FOLDER = "eurostat/last_version"
REMOTE_METADATA = "eurostat/metadata.json"

LOAD_DATE = datetime.date.today().isoformat()
# TO DO  MAX_ARCHIVE_VERSIONS = 5  # nombre de versions conservées sur Cellar

logger = logging.getLogger(__name__)


def fail(message: str) -> None:
    """Arrête le script en erreur (le job CI passe en échec)."""
    logger.error(message)
    sys.exit(1)


def run() -> None:
    logger.info("Loading Eurostat files...")

    # Récupération : appel API Eurostat + écriture dans le répertoire configuré.
    # eurostat.run() lève une erreur si l'API échoue ou ne renvoie aucune donnée.
    try:
        eurostat.run()
    except Exception as e:  # noqa: BLE001 - toute erreur de récupération doit faire échouer le job
        fail(f"Récupération Eurostat échouée, rien n'est publié : {e}")

    # TO DO
    # Archive l'ANCIENNE version (celle actuellement sur Cellar) dans eurostat/archive/{previous_load_date}

    # Publie la nouvelle version sur Cellar et met à jour la date dans metadata.json
    try:
        upload_folder(CONFIG.eurostat_output_dir, REMOTE_FOLDER)
        upload_json({"load_date": LOAD_DATE}, REMOTE_METADATA)
    except Exception as e:  # noqa: BLE001 - toute erreur d'upload doit faire échouer le job
        fail(f"Erreur lors de l'upload sur Cellar : {e}")

    logger.info("Données Eurostat publiées sur Cellar")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    run()
