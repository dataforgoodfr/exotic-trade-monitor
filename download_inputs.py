"""
V0 pour l'ingestion des données ingérées dans le storage au lieu de retélécharger localement.

Les données téléchargées dans dbt_ETM/input_sources, à l'heure actuelle uniquement CITES est dans le
bucket donc à tester à nouveau quand plus de sources seront dans le bucket.

Script basé sur l'exemple donné dans le ticket
"""

import json
import os
import sys
from pathlib import Path

import boto3
from botocore.client import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv
from tqdm import tqdm


TRACKER_FILE = "data_version_tracker.json"

BUCKET_NAME = "extract"
ENDPOINT_URL = "https://cellar-c2.services.clever-cloud.com"

SOURCES = ["CITES"]  # ajouter ici les nouvelles sources
VERSION_FOLDER = "last_version"
METADATA_FILE = "metadata.json"

# Pour lire crédentiels depuis .env et créer client S3 pour CleverCloud
def load_credentials(project_root: Path) -> tuple[str, str]:

    load_dotenv(project_root / ".env")

    key_id = os.getenv("CLEVER_KEY_ID")
    key_secret = os.getenv("CLEVER_KEY_SECRET")

    if not key_id or not key_secret:
        print(
            "❌ Missing credentials: set CLEVER_KEY_ID and "
            "CLEVER_KEY_SECRET in the .env file at the project root."
        )
        sys.exit(1)

    return key_id, key_secret

def create_s3_client(key_id: str, key_secret: str):
    """Create an authenticated S3 client for Clever Cloud Cellar."""

    return boto3.client(
        "s3",
        region_name="default",
        endpoint_url=ENDPOINT_URL,
        aws_access_key_id=key_id,
        aws_secret_access_key=key_secret,
        config=Config(signature_version="s3v4"),
    )

#chercher le fichier tracker local pour comparer état en local vs bucket
def get_tracker_file(tracker_file_path: Path) -> dict:

    if tracker_file_path.exists():
        with open(tracker_file_path, "r", encoding="utf-8") as file:
            return json.load(file)

    return {}

#Lecture du load_date dans le metadata.json de chaque source (affiché comme info de fraîcheur)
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

#Téléchargement avec barre de progression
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

#Mise à jour du tracker local avec fichiers téléchargés et etags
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


def server_pipeline_inputs(s3_client, bucket_name: str, source: str) -> dict:
    """Return remote files: {relative_path: {"key", "etag", "size"}}."""

    prefix = f"{source}/{VERSION_FOLDER}/"
    server_files = {}

    for key, info in list_remote_objects(s3_client, bucket_name, prefix).items():

        if not key or key.endswith("/"):
            continue

        if not key.lower().endswith(".csv"):
            continue

        relative_key = f"{source}/" + key.removeprefix(prefix).lstrip("/")

        server_files[relative_key] = {"key": key, **info}

    return server_files

#Repère le chemin relatif des fichiers locaux
def list_local_files(root: Path) -> list[str]:

    if not root.exists():
        return []

    return sorted(
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    )

#fonction principale
def main():

    project_root = Path(__file__).resolve().parents[0]

    pipeline_inputs_dir = project_root / "dbt_ETM" / "input_sources"
    pipeline_inputs_dir.mkdir(parents=True, exist_ok=True)

    print(f"Project root: {project_root}")
    print(f"Local destination: {pipeline_inputs_dir}\n")

    key_id, key_secret = load_credentials(project_root)
    s3_client = create_s3_client(key_id, key_secret)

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
                print(f"⚠️ No CSV files found for {source}")
                empty_sources.append(source)

            files_by_source[source] = source_files
            server_files.update(source_files)

    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "Unknown")
        print(f"❌ Cannot list bucket '{BUCKET_NAME}' ({code}): {error}")
        print("   Check the key ID / secret and the bucket name.")
        sys.exit(1)
    except BotoCoreError as error:
        print(f"❌ Connection error while listing the bucket: {error}")
        sys.exit(1)

    if not server_files:
        print("No CSV files found for any source.")
        sys.exit(1)

    success_count = 0
    failed_files = []

    for source, source_files in files_by_source.items():

        to_download = {}

        for relative_path, info in source_files.items():
            if (
                relative_path in existing_files
                and info["etag"] == local_tracker.get(relative_path)
            ):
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
                    local_tracker[relative_path] = info["etag"]
                    success_count += 1
                else:
                    failed_files.append(relative_path)

    print(f"\nDownloads completed ({success_count}/{len(server_files)})")

    with open(pipeline_inputs_dir / TRACKER_FILE, "w", encoding="utf-8") as file:
        json.dump(local_tracker, file, indent=2)

    print(f"Tracker file updated: {TRACKER_FILE}")

    if not failed_files and not empty_sources:
        print("\n✅ All done: local data is up to date.")
        sys.exit(0)

    print("\n❌ Finished with problems:")
    if failed_files:
        print(f"   - {len(failed_files)} file(s) could not be downloaded:")
        for relative_path in failed_files:
            print(f"       • {relative_path}")
    if empty_sources:
        print(f"   - No CSV found for: {', '.join(empty_sources)} (check the source name or the bucket).")
    sys.exit(1)


if __name__ == "__main__":
    main()