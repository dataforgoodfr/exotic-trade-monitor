"""Requêtes HTTP avec reprises bornées et respect de Retry-After."""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from random import uniform
from time import sleep

import requests

from ingestion.config import CONFIG, logger


def retry_delay(attempt: int, response: requests.Response | None) -> float:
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


def request_get(url: str, params: dict | None = None) -> requests.Response:
    """GET avec reprise des erreurs transitoires, données et référentiels inclus.

    L'appelant ferme la réponse réussie avec un bloc with.
    """
    for attempt in range(1, CONFIG.eurostat.max_attempts + 1):
        response = None
        try:
            response = requests.get(
                url, params=params, timeout=CONFIG.eurostat.timeout_seconds
            )
            response.raise_for_status()
            return response
        except (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
            requests.HTTPError,
        ) as error:
            delay = retry_delay(attempt, response)
            if response is not None:
                response.close()
            if isinstance(error, requests.HTTPError) and (
                response is None
                or response.status_code not in CONFIG.eurostat.retryable_statuses
            ):
                raise
            if attempt == CONFIG.eurostat.max_attempts:
                raise
            logger.warning(
                "[Ingestion-Eurostat] Eurostat url=%s paramètres=%s : tentative %s/%s échouée (%s), "
                "nouvel essai dans %.1f s",
                url,
                params,
                attempt,
                CONFIG.eurostat.max_attempts,
                error,
                delay,
            )
        sleep(delay)
