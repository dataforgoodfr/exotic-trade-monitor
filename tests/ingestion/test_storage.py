import datetime
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from ingestion import storage


class FakeS3Client:
    def __init__(self, fail_on_key: str | None = None) -> None:
        self.uploads: list[tuple[str, str, str]] = []
        self.put_objects: list[dict[str, object]] = []
        self.fail_on_key = fail_on_key

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        if self.fail_on_key is not None and key == self.fail_on_key:
            raise RuntimeError(f"Simulated upload failure on {key}")
        self.uploads.append((filename, bucket, key))

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: bytes,
        ContentType: str,
    ) -> None:
        self.put_objects.append(
            {
                "Bucket": Bucket,
                "Key": Key,
                "Body": Body,
                "ContentType": ContentType,
            }
        )


@pytest.mark.parametrize(
    ("key_id", "key_secret", "expected"),
    [
        (SecretStr("id"), SecretStr("secret"), True),
        (SecretStr("id"), None, False),
        (None, SecretStr("secret"), False),
        (None, None, False),
    ],
)
def test_has_credentials(
    monkeypatch: pytest.MonkeyPatch,
    key_id: SecretStr | None,
    key_secret: SecretStr | None,
    expected: bool,
) -> None:
    monkeypatch.setattr(
        storage,
        "SETTINGS",
        SimpleNamespace(clever_key_id=key_id, clever_key_secret=key_secret),
    )
    assert storage.has_credentials() is expected


def test_upload_folder_refuse_un_dossier_vide_par_defaut(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Aucun fichier"):
        storage.upload_folder(tmp_path, "cites/last_version")


def test_publish_ne_met_pas_a_jour_les_metadonnees_si_le_dossier_vide_est_autorise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    output_dir = tmp_path / "cites" / "last_version"
    output_dir.mkdir(parents=True)
    fake_s3 = FakeS3Client()
    monkeypatch.setattr(storage, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=tmp_path))

    storage.publish(output_dir, allow_empty=True)

    assert "aucun fichier" in capsys.readouterr().out
    assert fake_s3.uploads == []
    assert fake_s3.put_objects == []


@pytest.mark.parametrize("allow_empty", [False, True])
def test_publish_uploads_sorted_files_and_explicit_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allow_empty: bool
) -> None:
    input_sources = tmp_path / "input_sources"
    output_dir = input_sources / "cites" / "last_version"
    nested_dir = output_dir / "nested"
    nested_dir.mkdir(parents=True)
    (output_dir / "b.csv").write_text("col\n2\n", encoding="utf-8")
    (output_dir / "a.csv").write_text("col\n1\n", encoding="utf-8")
    (nested_dir / "c.csv").write_text("col\n3\n", encoding="utf-8")

    fake_s3 = FakeS3Client()
    monkeypatch.setattr(storage, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=input_sources))
    monkeypatch.setattr(storage, "CELLAR_CONFIG", SimpleNamespace(bucket="test-bucket"))

    storage.publish(
        output_dir, load_date=datetime.date(2026, 4, 15), allow_empty=allow_empty
    )

    assert fake_s3.uploads == [
        (str(output_dir / "a.csv"), "test-bucket", "cites/last_version/a.csv"),
        (str(output_dir / "b.csv"), "test-bucket", "cites/last_version/b.csv"),
        (
            str(nested_dir / "c.csv"),
            "test-bucket",
            "cites/last_version/nested/c.csv",
        ),
    ]
    assert len(fake_s3.put_objects) == 1
    meta = fake_s3.put_objects[0]
    assert meta["Bucket"] == "test-bucket"
    assert meta["Key"] == "cites/metadata.json"
    assert meta["ContentType"] == "application/json"
    assert json.loads(meta["Body"].decode("utf-8")) == {"load_date": "2026-04-15"}


def test_publish_speciesplus_and_default_load_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    input_sources = tmp_path / "input_sources"
    output_dir = input_sources / "speciesplus" / "last_version"
    output_dir.mkdir(parents=True)
    (output_dir / "tb_taxon_concepts.csv").write_text("id\n1\n", encoding="utf-8")

    fake_s3 = FakeS3Client()
    monkeypatch.setattr(storage, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=input_sources))
    monkeypatch.setattr(storage, "CELLAR_CONFIG", SimpleNamespace(bucket="test-bucket"))

    storage.publish(output_dir)

    assert [key for _, _, key in fake_s3.uploads] == [
        "speciesplus/last_version/tb_taxon_concepts.csv"
    ]
    assert len(fake_s3.put_objects) == 1
    assert fake_s3.put_objects[0]["Key"] == "speciesplus/metadata.json"
    assert json.loads(fake_s3.put_objects[0]["Body"].decode("utf-8")) == {
        "load_date": datetime.date.today().isoformat()
    }


def test_publish_rejects_missing_or_file_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    input_sources = tmp_path / "input_sources"
    input_sources.mkdir()
    some_file = input_sources / "file.csv"
    some_file.write_text("a\n1\n", encoding="utf-8")

    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=input_sources))

    with pytest.raises(NotADirectoryError):
        storage.publish(input_sources / "cites" / "last_version")

    with pytest.raises(NotADirectoryError):
        storage.publish(some_file)


def test_publish_rejects_empty_external_and_shallow_dirs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    input_sources = tmp_path / "input_sources"
    empty_dir = input_sources / "cites" / "last_version"
    empty_dir.mkdir(parents=True)

    external_dir = tmp_path / "outside" / "last_version"
    external_dir.mkdir(parents=True)
    (external_dir / "data.csv").write_text("a\n1\n", encoding="utf-8")

    shallow_dir = input_sources / "cites"
    (shallow_dir / "top.csv").write_text("a\n1\n", encoding="utf-8")

    fake_s3 = FakeS3Client()
    monkeypatch.setattr(storage, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=input_sources))

    with pytest.raises(ValueError, match="Aucun fichier"):
        storage.publish(empty_dir)

    with pytest.raises(ValueError, match="n'est pas dans"):
        storage.publish(external_dir)

    with pytest.raises(ValueError, match="sous <source>/<sous-dossier>"):
        storage.publish(input_sources)

    with pytest.raises(ValueError, match="sous <source>/<sous-dossier>"):
        storage.publish(shallow_dir)

    assert fake_s3.uploads == []
    assert fake_s3.put_objects == []


def test_publish_does_not_write_metadata_on_upload_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    input_sources = tmp_path / "input_sources"
    output_dir = input_sources / "eurostat" / "last_version"
    output_dir.mkdir(parents=True)
    (output_dir / "a.csv").write_text("col\n1\n", encoding="utf-8")
    (output_dir / "b.csv").write_text("col\n2\n", encoding="utf-8")

    fake_s3 = FakeS3Client(fail_on_key="eurostat/last_version/b.csv")
    monkeypatch.setattr(storage, "get_s3_client", lambda: fake_s3)
    monkeypatch.setattr(storage, "CONFIG", SimpleNamespace(input_sources=input_sources))
    monkeypatch.setattr(storage, "CELLAR_CONFIG", SimpleNamespace(bucket="test-bucket"))

    with pytest.raises(RuntimeError, match="Simulated upload failure"):
        storage.publish(output_dir, load_date=datetime.date(2026, 4, 15))

    assert len(fake_s3.uploads) == 1
    assert fake_s3.put_objects == []
