from collections.abc import Callable
from pathlib import Path

from ingestion.sources import (
    cites,
    eurostat,
    iucn,
    species_plus,
)

SOURCES: dict[str, Callable[[], Path | None]] = {
    "cites": cites.run,
    "eurostat": eurostat.run,
    "species_plus": species_plus.run,
    "iucn": iucn.run,
}
