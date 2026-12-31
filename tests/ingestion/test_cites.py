import io
import zipfile
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from ingestion.config import CONFIG
from ingestion.sources import cites

MockHttp = Callable[..., list[httpx.Request]]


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


@pytest.fixture
def output_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect the CITES output folders to a temporary directory."""
    output_dir = tmp_path / "cites" / "last_version"
    monkeypatch.setattr(cites, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(cites, "OUTPUT_DIR_TEMP", output_dir.parent / "temp")
    return output_dir


def test_run_downloads_and_extracts_csv_files(
    output_dir: Path,
    mock_http: MockHttp,
) -> None:
    archive = _make_zip(
        {
            "trade_db_1.csv": "Id,Taxon\n1,Loxodonta africana\n",
            "trade_db_2.csv": "Id,Taxon\n2,Panthera leo\n",
        }
    )
    requests = mock_http(httpx.Response(200, content=archive))

    assert cites.run() == output_dir

    assert [str(request.url) for request in requests] == [CONFIG.cites.url_archive]
    assert {path.name: path.read_text() for path in output_dir.iterdir()} == {
        "trade_db_1.csv": "Id,Taxon\n1,Loxodonta africana\n",
        "trade_db_2.csv": "Id,Taxon\n2,Panthera leo\n",
    }


def test_run_replaces_previous_version(
    output_dir: Path,
    mock_http: MockHttp,
) -> None:
    output_dir.mkdir(parents=True)
    (output_dir / "old.csv").write_text("Id\n1\n")
    leftover = cites.OUTPUT_DIR_TEMP / "leftover.csv"
    leftover.parent.mkdir()
    leftover.write_text("Id\n0\n")
    mock_http(httpx.Response(200, content=_make_zip({"new.csv": "Id\n2\n"})))

    cites.run()

    assert [path.name for path in output_dir.iterdir()] == ["new.csv"]
    assert not cites.OUTPUT_DIR_TEMP.exists()


def test_run_retries_a_temporary_error(output_dir: Path, mock_http: MockHttp) -> None:
    archive = _make_zip({"new.csv": "Id\n2\n"})
    requests = mock_http(httpx.Response(500), httpx.Response(200, content=archive))

    cites.run()

    assert len(requests) == 2
    assert [path.name for path in output_dir.iterdir()] == ["new.csv"]


FAILURES = [
    pytest.param(
        httpx.ConnectError("network down"),
        "Erreur lors du téléchargement",
        id="connection-error",
    ),
    pytest.param(
        httpx.Response(500),
        "Erreur lors du téléchargement",
        id="http-500",
    ),
    pytest.param(
        httpx.Response(200, content=b"<html>maintenance</html>"),
        "n'est pas un zip valide",
        id="not-a-zip",
    ),
    pytest.param(
        httpx.Response(200, content=_make_zip({"readme.txt": "no data"})),
        "Aucun fichier CSV",
        id="zip-without-csv",
    ),
    pytest.param(
        httpx.Response(200, content=_make_damaged_zip(zipfile.ZIP_STORED)),
        "Erreur lors de l'extraction",
        id="damaged-zip-bad-crc",
    ),
    pytest.param(
        httpx.Response(200, content=_make_damaged_zip(zipfile.ZIP_DEFLATED)),
        "Erreur lors de l'extraction",
        id="damaged-zip-bad-compressed-data",
    ),
]


@pytest.mark.parametrize(("result", "message"), FAILURES)
def test_run_restores_previous_version_on_failure(
    output_dir: Path,
    mock_http: MockHttp,
    result: httpx.Response | Exception,
    message: str,
) -> None:
    output_dir.mkdir(parents=True)
    (output_dir / "old.csv").write_text("Id\n1\n")
    mock_http(result)

    with pytest.raises(RuntimeError, match=message):
        cites.run()

    assert [path.name for path in output_dir.iterdir()] == ["old.csv"]
    assert (output_dir / "old.csv").read_text() == "Id\n1\n"
    assert not cites.OUTPUT_DIR_TEMP.exists()


@pytest.mark.parametrize(("result", "message"), FAILURES)
def test_run_leaves_no_output_on_first_failure(
    output_dir: Path,
    mock_http: MockHttp,
    result: httpx.Response | Exception,
    message: str,
) -> None:
    mock_http(result)

    with pytest.raises(RuntimeError, match=message):
        cites.run()

    assert not output_dir.exists()
    assert not cites.OUTPUT_DIR_TEMP.exists()
