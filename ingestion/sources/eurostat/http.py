"""Appels HTTP Eurostat, avec les paramètres de reprise de config.yaml."""

from typing import Any

import httpx

from ingestion.config import CONFIG
from ingestion.http_client import get_with_retry


def request_get(url: str, params: dict[str, Any] | None = None) -> httpx.Response:
    """GET Eurostat avec reprise, données et référentiels inclus."""
    return get_with_retry(
        url,
        params=params,
        timeout=CONFIG.eurostat.timeout_seconds,
        max_attempts=CONFIG.eurostat.max_attempts,
        retryable_statuses=CONFIG.eurostat.retryable_statuses,
    )
