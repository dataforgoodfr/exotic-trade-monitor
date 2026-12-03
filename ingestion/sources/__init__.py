from collections.abc import Callable

from ingestion.sources import (
    cites,
    cites_with_storage,
    eurostat,
    eurostat_with_storage,
    iucn,
    species_plus,
)

DEFAULT_SOURCES: dict[str, Callable[[], None]] = {
    "cites": cites.run,
    "eurostat": eurostat.run,
    "species_plus": species_plus.run,
    "iucn": iucn.run,
}

SOURCES: dict[str, Callable[[], None]] = {
    **DEFAULT_SOURCES,
    "cites_with_storage": cites_with_storage.run,
    "eurostat_with_storage": eurostat_with_storage.run,
}
