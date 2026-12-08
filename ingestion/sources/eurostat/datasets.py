"""Définition des quatre jeux Eurostat et de leurs fichiers de sortie."""

from dataclasses import dataclass

from .constants import INDICATORS, MEASURE_COLUMNS, PRODUCTS


@dataclass(frozen=True)
class Dataset:
    code: str
    products: tuple[str, ...]
    measures: dict[str, str]
    filename: str
    supplementary_units: bool = False
    bulk_directory: str = ""
    bulk_prefix: str = ""


# Unités : ext_go_detail_sims.htm, §4 ; codes CXT_INDICATORS de chaque DSD.
# Les valeurs détaillées sont en euros, sans facteur 1 000.
# Les masses restent dans l'unité de l'indicateur, sans conversion implicite.
CN8 = Dataset(
    "DS-045409",
    tuple(PRODUCTS),
    dict(zip(INDICATORS, MEASURE_COLUMNS, strict=True)),
    "commerce_eurostat_mensuel.csv",
    supplementary_units=True,
)
HS6 = Dataset(
    "DS-059341",
    tuple(dict.fromkeys(product[:6] for product in PRODUCTS)),
    {"VALUE_EUR": "valeur_en_euros", "QUANTITY_KG": "quantite_en_kg"},
    "commerce_eurostat_hs6_mensuel.csv",
)
# Les API de ces jeux renvoient 404 ; les archives officielles restent publiées.
BULK_MEASURES = {
    "VALUE_EUR": "valeur_en_euros",
    "QUANTITY_KG": "quantite_en_kg",
    "QUANTITY_SUPPL_UNIT": "quantite_complementaire",
}
ENL = Dataset(
    "DS-059342",
    tuple(PRODUCTS),
    BULK_MEASURES,
    "commerce_eurostat_enlargement_nc8.csv",
    bulk_directory="ENL_TRADE_SINCE2002",
    bulk_prefix="full_enl",
)
NI = Dataset(
    "DS-059351",
    tuple(PRODUCTS),
    BULK_MEASURES,
    "commerce_eurostat_irlande_nord_nc8.csv",
    bulk_directory="XI_TRADE_SINCE_2021",
    bulk_prefix="full_xi_v2_",
)
DATASETS = (CN8, ENL, NI, HS6)
