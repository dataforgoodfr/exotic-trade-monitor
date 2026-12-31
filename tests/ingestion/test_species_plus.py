from collections.abc import Callable

import httpx
import pytest
from pydantic import SecretStr

from ingestion.config import CONFIG, SETTINGS
from ingestion.sources import species_plus

MockHttp = Callable[..., list[httpx.Request]]


@pytest.fixture(autouse=True)
def token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "speciesplus_token", SecretStr("test-token"))


def test_download_sends_token_and_language(mock_http: MockHttp) -> None:
    requests = mock_http(httpx.Response(200, content=b"archive"))

    assert species_plus.download_archive() == b"archive"

    url = f"{CONFIG.species_plus_download_latest_url}?lang=FR"
    assert [str(request.url) for request in requests] == [url]
    assert requests[0].headers["X-Authentication-Token"] == "test-token"


def test_download_retries_a_temporary_error(mock_http: MockHttp) -> None:
    requests = mock_http(httpx.Response(503), httpx.Response(200, content=b"archive"))

    assert species_plus.download_archive() == b"archive"

    assert len(requests) == 2


def test_download_stops_on_a_refused_token(mock_http: MockHttp) -> None:
    requests = mock_http(httpx.Response(401))

    with pytest.raises(httpx.HTTPStatusError, match="401"):
        species_plus.download_archive()

    assert len(requests) == 1


def test_download_requires_a_token(
    mock_http: MockHttp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(SETTINGS, "speciesplus_token", None)
    requests = mock_http(httpx.Response(200))

    with pytest.raises(RuntimeError, match="SPECIESPLUS_TOKEN"):
        species_plus.download_archive()

    assert requests == []
