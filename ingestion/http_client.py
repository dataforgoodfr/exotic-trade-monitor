"""Appels HTTP communs aux sources, avec reprises bornées et respect de Retry-After."""

from collections.abc import Collection
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from random import uniform
from time import sleep
from typing import Any

import httpx

from ingestion.config import logger

MAX_ATTEMPTS = 5
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})


def retry_delay(attempt: int, response: httpx.Response | None) -> float:
    """Backoff exponentiel avec jitter ; Retry-After respecté si valide."""
    # Jitter de temporisation uniquement, sans usage cryptographique.
    delay = 2 ** (attempt - 1) + uniform(0, 0.5)  # nosec B311
    if response is not None and (header := response.headers.get("Retry-After")):
        try:
            retry_after = float(header)
        except ValueError:
            try:
                retry_after = (
                    parsedate_to_datetime(header) - datetime.now(UTC)
                ).total_seconds()
            except (TypeError, ValueError, OverflowError):
                return delay
        delay = max(delay, retry_after)
    return delay


def get_with_retry(
    url: str,
    *,
    timeout: float,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    max_attempts: int = MAX_ATTEMPTS,
    retryable_statuses: Collection[int] = RETRYABLE_STATUSES,
) -> httpx.Response:
    """GET avec reprise des erreurs réseau et des statuts HTTP transitoires.

    Lève httpx.HTTPStatusError ou httpx.TransportError après le dernier essai,
    et tout de suite pour un statut qui n'est pas à retenter (401, 404...).
    """
    for attempt in range(1, max_attempts + 1):
        response = None
        try:
            # httpx ne suit pas les redirections par défaut, Eurostat en utilise.
            response = httpx.get(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
                follow_redirects=True,
            )
            response.raise_for_status()
            return response
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if response is not None and response.status_code not in retryable_statuses:
                raise
            if attempt == max_attempts:
                raise
            delay = retry_delay(attempt, response)
            logger.warning(
                "[Ingestion] GET %s paramètres=%s : tentative %s/%s échouée (%r), "
                "nouvel essai dans %.1f s",
                url,
                params,
                attempt,
                max_attempts,
                error,
                delay,
            )
        sleep(delay)
    raise ValueError("max_attempts doit être supérieur ou égal à 1.")
