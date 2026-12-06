from collections.abc import Callable

from ingestion.sources import cites, cites_with_storage, eurostat, iucn, species_plus

DEFAULT_SOURCES: dict[str, Callable[[], None]] = {
    "cites": cites.run,
    "eurostat": eurostat.run,
    "species_plus": species_plus.run,
}

SOURCES: dict[str, Callable[[], None]] = {
    **DEFAULT_SOURCES,
    "iucn": iucn.run,
    "cites_with_storage": cites_with_storage.run,
}
