from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest

from ingestion.config import CONFIG
from ingestion.http_client import get_with_retry
from ingestion.sources.eurostat.http import request_get

MockHttp = Callable[..., list[httpx.Request]]

URL = "https://example.org/data"
OK = httpx.Response(200, content=b"data")


@pytest.mark.parametrize(
    "failure",
    [
        *(httpx.Response(status) for status in (429, 500, 502, 503, 504)),
        httpx.ConnectError("network down"),
        httpx.ReadTimeout("too slow"),
        httpx.RemoteProtocolError("connection cut"),
    ],
    ids=lambda failure: getattr(failure, "status_code", type(failure).__name__),
)
def test_get_retries_temporary_failures(
    mock_http: MockHttp,
    retry_delays: list[float],
    failure: httpx.Response | Exception,
) -> None:
    requests = mock_http(failure, OK)

    assert get_with_retry(URL, timeout=5).content == b"data"

    assert len(requests) == 2
    assert len(retry_delays) == 1


@pytest.mark.parametrize("status_code", [400, 401, 404])
def test_get_does_not_retry_other_statuses(
    mock_http: MockHttp,
    retry_delays: list[float],
    status_code: int,
) -> None:
    requests = mock_http(httpx.Response(status_code), OK)

    with pytest.raises(httpx.HTTPStatusError, match=str(status_code)):
        get_with_retry(URL, timeout=5)

    assert len(requests) == 1
    assert retry_delays == []


@pytest.mark.parametrize(
    ("failure", "error"),
    [
        (httpx.Response(503), httpx.HTTPStatusError),
        (httpx.ConnectError("network down"), httpx.ConnectError),
    ],
)
def test_get_raises_after_last_attempt(
    mock_http: MockHttp,
    retry_delays: list[float],
    failure: httpx.Response | Exception,
    error: type[Exception],
) -> None:
    requests = mock_http(failure)

    with pytest.raises(error):
        get_with_retry(URL, timeout=5)

    assert len(requests) == 5
    assert [int(delay) for delay in retry_delays] == [1, 2, 4, 8]


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [
        pytest.param("30", 30, id="seconds"),
        pytest.param(
            format_datetime(datetime.now(UTC) + timedelta(hours=1), usegmt=True),
            3600,
            id="date",
        ),
        pytest.param("0", 1, id="shorter-than-backoff"),
        pytest.param("soon", 1, id="invalid"),
    ],
)
def test_get_waits_for_retry_after(
    mock_http: MockHttp,
    retry_delays: list[float],
    retry_after: str,
    expected: int,
) -> None:
    mock_http(httpx.Response(429, headers={"Retry-After": retry_after}), OK)

    get_with_retry(URL, timeout=5)

    assert retry_delays == [pytest.approx(expected, abs=60 if expected > 60 else 0.5)]


def test_get_follows_redirects(mock_http: MockHttp) -> None:
    requests = mock_http(httpx.Response(302, headers={"Location": "/new"}), OK)

    assert get_with_retry(URL, timeout=5).content == b"data"

    assert [request.url.path for request in requests] == ["/data", "/new"]


def test_get_sends_params_and_headers(mock_http: MockHttp) -> None:
    requests = mock_http(OK)

    get_with_retry(
        URL, timeout=5, params={"flow": ["1", "2"]}, headers={"X-Token": "secret"}
    )

    assert str(requests[0].url) == f"{URL}?flow=1&flow=2"
    assert requests[0].headers["X-Token"] == "secret"


def test_eurostat_get_uses_its_own_config(
    mock_http: MockHttp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(CONFIG.eurostat, "max_attempts", 2)
    monkeypatch.setattr(CONFIG.eurostat, "retryable_statuses", [503])
    requests = mock_http(httpx.Response(503))

    with pytest.raises(httpx.HTTPStatusError):
        request_get(URL)

    assert len(requests) == 2


def test_eurostat_get_keeps_the_query_of_the_url(mock_http: MockHttp) -> None:
    """The reference files are requested with ?file=... already in the URL."""
    requests = mock_http(OK)

    request_get(CONFIG.eurostat.reference_url + "RELATIONS/CN8-SUPPL_UNIT.txt")

    assert requests[0].url.params["file"].endswith("RELATIONS/CN8-SUPPL_UNIT.txt")
