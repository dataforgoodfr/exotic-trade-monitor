"""
V0 pour l'ingestion des données ingérées dans le storage au lieu de retélécharger localement.

Les données téléchargées dans dbt_ETM/input_sources, à l'heure actuelle uniquement CITES est dans le
bucket donc à tester à nouveau quand plus de sources seront dans le bucket.

Script basé sur l'exemple donné dans le ticket
"""

import json
import sys
from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from tqdm import tqdm

from ingestion.config import CELLAR_CONFIG, CONFIG
from ingestion.storage import get_s3_client

TRACKER_FILE = "data_version_tracker.json"

SOURCES = [
    "cites",
    "eurostat",
    "speciesplus",
    "iucn",
    "clover",
]  # ajouter ici les nouvelles sources
VERSION_FOLDER = "last_version"
METADATA_FILE = "metadata.json"
DATA_EXTENSIONS = (
    ".csv",
    ".json",
    ".parquet",
)  # formats de données qui peuvent être téléchargés
BUCKET_NAME = CELLAR_CONFIG.bucket


# chercher le fichier tracker local pour comparer état en local vs bucket
def get_tracker_file(tracker_file_path: Path) -> dict:

    if tracker_file_path.exists():
        with open(tracker_file_path, "r", encoding="utf-8") as file:
            return json.load(file)

    return {}


# Lecture du load_date dans le metadata.json de chaque source (affiché comme info de fraîcheur)
def read_load_date(s3_client, bucket_name: str, source: str) -> str | None:

    try:
        response = s3_client.get_object(
            Bucket=bucket_name,
            Key=f"{source}/{METADATA_FILE}",
        )
        metadata = json.loads(response["Body"].read())
        return metadata.get("load_date")

    except (ClientError, BotoCoreError, json.JSONDecodeError) as error:
        print(f"⚠️ Could not read metadata for {source}: {error}")
        return None


# Téléchargement avec barre de progression
def download_file(
    s3_client,
    bucket_name: str,
    key: str,
    destination: Path,
    progress_bar: tqdm,
) -> bool:

    progress_bar.set_postfix_str(destination.name)

    try:
        s3_client.download_file(
            Bucket=bucket_name,
            Key=key,
            Filename=str(destination),
            Callback=progress_bar.update,
        )
        return True

    except (ClientError, BotoCoreError, OSError) as error:
        tqdm.write(f"❌ Download failed for {key}: {error}")
        return False


# Liste les objets du bucket sous un préfixe, avec leur etag et leur taille
def list_remote_objects(s3_client, bucket_name: str, prefix: str) -> dict:
    """List objects from Clever Cloud Cellar: {key: {"etag", "size"}}."""

    objects = {}
    paginator = s3_client.get_paginator("list_objects_v2")

    for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
        for obj in page.get("Contents", []):
            objects[obj["Key"]] = {
                "etag": obj["ETag"].strip('"'),
                "size": obj["Size"],
            }

    return objects


# Retourne les fichiers de données d'une source : {clé du bucket: {"key", "etag", "size"}}
def server_pipeline_inputs(s3_client, bucket_name: str, source: str) -> dict:

    prefix = f"{source}/{VERSION_FOLDER}/"
    server_files = {}

    for key, info in list_remote_objects(s3_client, bucket_name, prefix).items():
        if not key or key.endswith("/"):
            continue

        if not key.lower().endswith(DATA_EXTENSIONS):
            continue

        server_files[key] = {"key": key, **info}

    return server_files


# Repère le chemin relatif des fichiers locaux
def list_local_files(root: Path) -> list[str]:

    if not root.exists():
        return []

    return sorted(
        path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()
    )


# Suppression des fichiers locaux suivis par le tracker mais qui ne sont plus sur le bucket
def remove_deleted_files(
    pipeline_inputs_dir: Path,
    local_tracker: dict,
    source: str,
    source_files: dict,
) -> tuple[list[str], list[str]]:

    removed = []
    failed = []

    for relative_path in local_tracker:
        if not relative_path.startswith(f"{source}/"):
            continue

        if relative_path in source_files:
            continue

        try:
            (pipeline_inputs_dir / relative_path).unlink(missing_ok=True)
            removed.append(relative_path)
        except OSError as error:
            print(f"❌ Could not remove {relative_path}: {error}")
            failed.append(relative_path)

    return removed, failed


# fonction principale
def main():

    project_root = Path(__file__).resolve().parents[1]

    pipeline_inputs_dir = CONFIG.input_sources
    pipeline_inputs_dir.mkdir(parents=True, exist_ok=True)

    print(f"Project root: {project_root}")
    print(f"Local destination: {pipeline_inputs_dir}\n")

    s3_client = get_s3_client()

    local_tracker = get_tracker_file(pipeline_inputs_dir / TRACKER_FILE)
    existing_files = set(list_local_files(pipeline_inputs_dir))

    server_files = {}
    files_by_source = {}
    empty_sources = []

    try:
        for source in SOURCES:
            load_date = read_load_date(s3_client, BUCKET_NAME, source)
            print(f"📅 {source}: data loaded on {load_date or 'unknown date'}")

            source_files = server_pipeline_inputs(s3_client, BUCKET_NAME, source)

            if not source_files:
                print(f"⚠️ No data files found for {source}")
                empty_sources.append(source)

            files_by_source[source] = source_files
            server_files.update(source_files)

    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "Unknown")
        print(f"❌ Cannot list bucket '{BUCKET_NAME}' ({code}): {error}")
        print(
            "   Check CLEVER_KEY_ID / CLEVER_KEY_SECRET in .env and BUCKET_NAME in ingestion/config.py."
        )
        sys.exit(1)
    except BotoCoreError as error:
        print(f"❌ Connection or credentials error while listing the bucket: {error}")
        sys.exit(1)

    if not server_files:
        print("No data files found for any source.")
        sys.exit(1)

    # Le tracker local est reconstruit à chaque run pour refléter l'état actuel des fichiers locaux et bucket
    # Ne touche pas aux fichiers qui ne sont pas déclarés dans SOURCES
    # Ne touche pas aux fichiers de sources vides par sécurité (cas où bucket est vide temporairement ou problème de connexion au bucket)
    new_tracker = {
        relative_path: etag
        for relative_path, etag in local_tracker.items()
        if relative_path.split("/", 1)[0] not in files_by_source
        or relative_path.split("/", 1)[0] in empty_sources
    }

    success_count = 0
    failed_files = []
    removed_files = []
    failed_removals = []

    for source, source_files in files_by_source.items():
        if not source_files:
            continue

        to_download = {}

        for relative_path, info in source_files.items():
            if relative_path in existing_files and info["etag"] == local_tracker.get(
                relative_path
            ):
                new_tracker[relative_path] = info["etag"]
                success_count += 1
            else:
                to_download[relative_path] = info

        up_to_date = len(source_files) - len(to_download)

        if not to_download:
            print(f"⏭️ {source}: {up_to_date} file(s) already up to date")
            continue

        print(
            f"⬇️ {source}: {len(to_download)} file(s) to download, "
            f"{up_to_date} already up to date"
        )

        with tqdm(
            total=sum(info["size"] for info in to_download.values()),
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=source,
        ) as progress_bar:
            for relative_path, info in to_download.items():
                destination = pipeline_inputs_dir / relative_path
                destination.parent.mkdir(parents=True, exist_ok=True)

                if download_file(
                    s3_client,
                    BUCKET_NAME,
                    info["key"],
                    destination,
                    progress_bar,
                ):
                    new_tracker[relative_path] = info["etag"]
                    success_count += 1
                else:
                    failed_files.append(relative_path)
                    # Garde l'ancienne entrée : le fichier sera retenté (ou nettoyé) au prochain run
                    if relative_path in local_tracker:
                        new_tracker[relative_path] = local_tracker[relative_path]

    # Sources avec au moins un échec de téléchargement : pas de nettoyage ce run,
    # pour garder l'ancienne version tant que la nouvelle n'est pas arrivée
    failed_sources = {path.split("/", 1)[0] for path in failed_files}

    for source, source_files in files_by_source.items():
        if source in empty_sources:
            continue

        if source in failed_sources:
            kept = [
                path
                for path in local_tracker
                if path.startswith(f"{source}/") and path not in source_files
            ]
            for relative_path in kept:
                new_tracker[relative_path] = local_tracker[relative_path]
            if kept:
                print(
                    f"⏸️ {source}: cleanup postponed (download failures), "
                    f"{len(kept)} old file(s) kept"
                )
            continue

        removed, failed = remove_deleted_files(
            pipeline_inputs_dir,
            local_tracker,
            source,
            source_files,
        )

        if removed:
            print(
                f"🗑️ {source}: {len(removed)} file(s) removed (no longer on the server)"
            )

        removed_files.extend(removed)
        failed_removals.extend(failed)

        # Une suppression échouée reste dans le tracker pour être retentée au prochain run
        for relative_path in failed:
            new_tracker[relative_path] = local_tracker[relative_path]

    print(f"\nDownloads completed ({success_count}/{len(server_files)})")

    with open(pipeline_inputs_dir / TRACKER_FILE, "w", encoding="utf-8") as file:
        json.dump(new_tracker, file, indent=2)

    print(f"Tracker file updated: {TRACKER_FILE}")

    if removed_files:
        print(f"\n🗑️ {len(removed_files)} file(s) removed locally:")
        for relative_path in removed_files:
            print(f"       • {relative_path}")

    if not failed_files and not failed_removals and not empty_sources:
        print("\n✅ All done: local data is up to date.")
        sys.exit(0)

    print("\n❌ Finished with problems:")
    if failed_files:
        print(f"   - {len(failed_files)} file(s) could not be downloaded:")
        for relative_path in failed_files:
            print(f"       • {relative_path}")
    if failed_removals:
        print(f"   - {len(failed_removals)} file(s) could not be removed:")
        for relative_path in failed_removals:
            print(f"       • {relative_path}")
    if empty_sources:
        print(
            f"   - No data files found for: {', '.join(empty_sources)} (check the source name or the bucket)."
        )
    sys.exit(1)


if __name__ == "__main__":
    main()
