"""Définition des quatre jeux Eurostat et de leurs fichiers de sortie."""

from dataclasses import dataclass

from ingestion.config import CONFIG

from .constants import PRODUCTS


@dataclass(frozen=True)
class Dataset:
    code: str
    products: tuple[str, ...]
    measures: dict[str, str]
    filename: str
    supplementary_units: bool = False
    bulk_directory: str = ""
    bulk_prefix: str = ""


# Les préfixes HS6 sont déduits des produits NC8 configurés, sans doublons.
DATASETS_BY_NAME = {
    name: Dataset(
        code=config.code,
        products=tuple(
            dict.fromkeys(product[: config.product_digits] for product in PRODUCTS)
        ),
        measures=config.measures,
        filename=config.filename,
        supplementary_units=config.supplementary_units,
        bulk_directory=config.bulk_directory,
        bulk_prefix=config.bulk_prefix,
    )
    for name, config in CONFIG.eurostat.datasets.items()
}
CN8 = DATASETS_BY_NAME["cn8"]
DATASETS = tuple(DATASETS_BY_NAME.values())
