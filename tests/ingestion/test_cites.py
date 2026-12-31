import io
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
import requests

from ingestion.config import CONFIG
from ingestion.sources import cites

MockDownload = Callable[[requests.Response | Exception], list[str]]


def _make_zip(files: dict[str, str], compression: int = zipfile.ZIP_STORED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _make_damaged_zip(compression: int) -> bytes:
    """Build a zip that opens fine but whose second file can't be extracted."""
    content = _make_zip({"a.csv": "Id\n1\n", "b.csv": "Id\n2\n"}, compression)
    data_start = content.index(b"b.csv") + len(b"b.csv")
    return content[:data_start] + b"\xff" + content[data_start + 1 :]


def _make_response(content: bytes = b"", status_code: int = 200) -> requests.Response:
    response = requests.Response()
    response.status_code = status_code
    response._content = content
    return response


@pytest.fixture
def output_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect the CITES output folders to a temporary directory."""
    output_dir = tmp_path / "cites" / "last_version"
    monkeypatch.setattr(cites, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(cites, "OUTPUT_DIR_TEMP", output_dir.parent / "temp")
    return output_dir


@pytest.fixture
def mock_download(monkeypatch: pytest.MonkeyPatch) -> MockDownload:
    """Replace the HTTP call with a given result, returning the requested URLs."""

    def _mock(result: requests.Response | Exception) -> list[str]:
        urls: list[str] = []

        def _get(url: str, **_kwargs: object) -> requests.Response:
            urls.append(url)
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(cites.requests, "get", _get)
        return urls

    return _mock


def test_run_downloads_and_extracts_csv_files(
    output_dir: Path,
    mock_download: MockDownload,
) -> None:
    archive = _make_zip(
        {
            "trade_db_1.csv": "Id,Taxon\n1,Loxodonta africana\n",
            "trade_db_2.csv": "Id,Taxon\n2,Panthera leo\n",
        }
    )
    urls = mock_download(_make_response(archive))

    assert cites.run() == output_dir

    assert urls == [CONFIG.cites.url_archive]
    assert {path.name: path.read_text() for path in output_dir.iterdir()} == {
        "trade_db_1.csv": "Id,Taxon\n1,Loxodonta africana\n",
        "trade_db_2.csv": "Id,Taxon\n2,Panthera leo\n",
    }


def test_run_replaces_previous_version(
    output_dir: Path,
    mock_download: MockDownload,
) -> None:
    output_dir.mkdir(parents=True)
    (output_dir / "old.csv").write_text("Id\n1\n")
    leftover = cites.OUTPUT_DIR_TEMP / "leftover.csv"
    leftover.parent.mkdir()
    leftover.write_text("Id\n0\n")
    mock_download(_make_response(_make_zip({"new.csv": "Id\n2\n"})))

    cites.run()

    assert [path.name for path in output_dir.iterdir()] == ["new.csv"]
    assert not cites.OUTPUT_DIR_TEMP.exists()


FAILURES = [
    pytest.param(
        requests.ConnectionError("network down"),
        "Erreur lors du téléchargement",
        id="connection-error",
    ),
    pytest.param(
        _make_response(status_code=500),
        "Erreur lors du téléchargement",
        id="http-500",
    ),
    pytest.param(
        _make_response(b"<html>maintenance</html>"),
        "n'est pas un zip valide",
        id="not-a-zip",
    ),
    pytest.param(
        _make_response(_make_zip({"readme.txt": "no data"})),
        "Aucun fichier CSV",
        id="zip-without-csv",
    ),
    pytest.param(
        _make_response(_make_damaged_zip(zipfile.ZIP_STORED)),
        "Erreur lors de l'extraction",
        id="damaged-zip-bad-crc",
    ),
    pytest.param(
        _make_response(_make_damaged_zip(zipfile.ZIP_DEFLATED)),
        "Erreur lors de l'extraction",
        id="damaged-zip-bad-compressed-data",
    ),
]


@pytest.mark.parametrize(("result", "message"), FAILURES)
def test_run_restores_previous_version_on_failure(
    output_dir: Path,
    mock_download: MockDownload,
    result: requests.Response | Exception,
    message: str,
) -> None:
    output_dir.mkdir(parents=True)
    (output_dir / "old.csv").write_text("Id\n1\n")
    mock_download(result)

    with pytest.raises(RuntimeError, match=message):
        cites.run()

    assert [path.name for path in output_dir.iterdir()] == ["old.csv"]
    assert (output_dir / "old.csv").read_text() == "Id\n1\n"
    assert not cites.OUTPUT_DIR_TEMP.exists()


@pytest.mark.parametrize(("result", "message"), FAILURES)
def test_run_leaves_no_output_on_first_failure(
    output_dir: Path,
    mock_download: MockDownload,
    result: requests.Response | Exception,
    message: str,
) -> None:
    mock_download(result)

    with pytest.raises(RuntimeError, match=message):
        cites.run()

    assert not output_dir.exists()
    assert not cites.OUTPUT_DIR_TEMP.exists()
