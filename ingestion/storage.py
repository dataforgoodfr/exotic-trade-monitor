"""
Helpers S3 pour Clever Cloud Cellar (object storage privé par défaut).

Les opérations sont pensées par DOSSIER (un dossier source = un ensemble de fichiers),
pour coller à la structure dbt_ETM/input_sources/<source>/last_version|archive/<date>/.

Variables d'environnement attendues (via .env en local, injectées
directement par Clever Cloud en production) :
    CLEVER_KEY_ID, CLEVER_KEY_SECRET
    CELLAR_HOST (sans https://), CELLAR_REGION, CELLAR_BUCKET (optionnelles)
"""

import datetime
import json
from pathlib import Path

import boto3
from botocore.client import Config

from ingestion.config import CELLAR_CONFIG, CONFIG, SETTINGS, logger

_s3_client = None


def has_credentials() -> bool:
    """Retourne True si les clés Cellar sont configurées."""
    return SETTINGS.clever_key_id is not None and SETTINGS.clever_key_secret is not None


def get_s3_client():
    """Crée (une seule fois) et retourne un client S3 configuré pour Cellar."""
    global _s3_client
    if _s3_client is None:
        key_id = SETTINGS.clever_key_id
        key_secret = SETTINGS.clever_key_secret
        if key_id is None or key_secret is None:
            raise RuntimeError(
                "CLEVER_KEY_ID et CLEVER_KEY_SECRET sont manquants : "
                "définissez-les dans le fichier .env ou l'environnement."
            )
        _s3_client = boto3.client(
            "s3",
            region_name=CELLAR_CONFIG.region,
            endpoint_url=CELLAR_CONFIG.endpoint_url,
            aws_access_key_id=key_id.get_secret_value(),
            aws_secret_access_key=key_secret.get_secret_value(),
            config=Config(
                signature_version="s3v4",
                request_checksum_calculation="WHEN_REQUIRED",
                response_checksum_validation="WHEN_REQUIRED",
            ),
        )
    return _s3_client


def upload_folder(local_dir: str | Path, source_folder: str) -> None:
    """Upload tous les fichiers d'un dossier local sous source_folder sur Cellar."""
    local_dir = Path(local_dir)
    if not local_dir.is_dir():
        raise NotADirectoryError(f"Dossier introuvable : {local_dir}")

    files = sorted(p for p in local_dir.rglob("*") if p.is_file())
    if not files:
        print(f"⚠ aucun fichier dans {local_dir}, rien à uploader")
        return

    s3 = get_s3_client()
    bucket = CELLAR_CONFIG.bucket
    print(f"📦 {local_dir} → s3://{bucket}/{source_folder}/ ({len(files)} fichiers)")
    for file in files:
        relative_path = file.relative_to(local_dir).as_posix()
        remote_key = f"{source_folder}/{relative_path}"
        print(f"  ⬆ {file.name} → s3://{bucket}/{remote_key}")
        s3.upload_file(str(file), bucket, remote_key)
    print("✓ upload du dossier terminé")


def upload_json(data: dict, remote_key: str) -> None:
    """Upload un petit objet JSON (ex: métadonnées de version)."""
    get_s3_client().put_object(
        Bucket=CELLAR_CONFIG.bucket,
        Key=remote_key,
        Body=json.dumps(data, indent=2).encode("utf-8"),
        ContentType="application/json",
    )


def archive_old_versions(source_prefix: str) -> None:
    s3 = get_s3_client()
    bucket = CELLAR_CONFIG.bucket
    # mettre les anciennes versions dans archive/{load_date} et supprimer last_version
    resp = s3.list_objects_v2(Bucket=bucket, Prefix=f"{source_prefix}/last_version/")
    keys_to_archive = [o.get("Key", None) for o in resp.get("Contents", [])]
    if keys_to_archive:
        try:
            obj = s3.get_object(Bucket=bucket, Key=f"{source_prefix}/metadata.json")
        except s3.exceptions.NoSuchKey:
            logger.warning(f"No metadata.json for {source_prefix}: archiving skipped")
            return
        raw = obj["Body"].read()
        data = json.loads(raw)
        date_str = data.get("load_date")
        logger.info(
            f"Archiving {len(keys_to_archive)} objects from {source_prefix}/last_version to {source_prefix}/archive/{date_str}"
        )
        for key in keys_to_archive:
            new_key = key.replace("last_version", f"archive/{date_str}")
            s3.copy({"Bucket": bucket, "Key": key}, bucket, new_key)
            s3.delete_object(Bucket=bucket, Key=key)
        logger.info(f"Deleting metadata.json from {source_prefix}/last_version")
        s3.delete_object(Bucket=bucket, Key=f"{source_prefix}/metadata.json")
    else:
        logger.info(f"Nothing to archive in {source_prefix}")
    resp = s3.list_objects_v2(Bucket=bucket, Prefix=f"{source_prefix}/archive/")
    dates = [
        o.get("Key", None).split("/")[-2] if o.get("Key", None) else None
        for o in resp.get("Contents", [])
    ]
    dates_sorted = sorted(set(dates))
    # enlever les anciennes versions si on a plus de CELLAR_CONFIG.archive_max_versions
    to_keep = CELLAR_CONFIG.archive_max_versions
    if len(dates_sorted) > to_keep:
        dates_to_delete = dates_sorted[:-to_keep]
        logger.info(
            f"Deleting {len(dates_to_delete)} old archived versions for {source_prefix}: {dates_to_delete}"
        )
        for date in dates_to_delete:
            prefix = f"{source_prefix}/archive/{date}/"
            resp = s3.list_objects_v2(Bucket=bucket, Prefix=prefix)
            keys_to_delete = [o.get("Key", None) for o in resp.get("Contents", [])]
            if keys_to_delete:
                delete_objects = {"Objects": [{"Key": key} for key in keys_to_delete]}
                s3.delete_objects(Bucket=bucket, Delete=delete_objects)
                logger.info(
                    f"Deleted {len(keys_to_delete)} objects under prefix {prefix}"
                )


def publish(output_dir: Path, load_date: datetime.date | None = None) -> None:
    """Publie un dossier de sortie local sur Cellar et met à jour <source>/metadata.json."""
    resolved_dir = Path(output_dir).resolve()
    resolved_root = CONFIG.input_sources.resolve()

    if not resolved_dir.is_dir():
        raise NotADirectoryError(f"Dossier introuvable : {output_dir}")

    try:
        relative = resolved_dir.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(
            f"Le dossier {output_dir} n'est pas dans {resolved_root}"
        ) from exc

    if len(relative.parts) < 2:
        raise ValueError(
            f"Le dossier à publier doit être sous <source>/<sous-dossier> : {output_dir}"
        )

    if not any(p.is_file() for p in resolved_dir.rglob("*")):
        raise ValueError(f"Aucun fichier à publier dans {resolved_dir}")

    remote_folder = relative.as_posix()
    metadata_key = f"{relative.parts[0]}/metadata.json"
    effective_date = (load_date or datetime.date.today()).isoformat()

    archive_old_versions(relative.parts[0])
    upload_folder(resolved_dir, remote_folder)
    upload_json({"load_date": effective_date}, metadata_key)


if __name__ == "__main__":
    client = get_s3_client()
    response = client.list_objects_v2(Bucket=CELLAR_CONFIG.bucket)
    for obj in response.get("Contents", []):
        print(obj["Key"])
