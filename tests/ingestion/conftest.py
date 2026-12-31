from collections.abc import Callable

import httpx
import pytest

from ingestion import http_client

MockHttp = Callable[..., list[httpx.Request]]


@pytest.fixture
def retry_delays(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record the delays between two attempts instead of waiting."""
    delays: list[float] = []
    monkeypatch.setattr(http_client, "sleep", delays.append)
    return delays


@pytest.fixture
def mock_http(monkeypatch: pytest.MonkeyPatch, retry_delays: list[float]) -> MockHttp:
    """Answer the HTTP requests with the given results, without any network call.

    Each request gets the next result, then the last one is repeated.
    Returns the list of the requests sent.
    """

    def _mock(*results: httpx.Response | Exception) -> list[httpx.Request]:
        requests: list[httpx.Request] = []

        def _handle(_self: httpx.HTTPTransport, request: httpx.Request):
            result = results[min(len(requests), len(results) - 1)]
            requests.append(request)
            if isinstance(result, Exception):
                raise result
            return httpx.Response(
                result.status_code, headers=result.headers, content=result.content
            )

        monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _handle)
        return requests

    return _mock
