"""Paramètres de collecte, périodes et référentiel des adhésions à l’UE."""

from datetime import datetime

from ingestion.config import CONFIG


def compute_years(nb_years: int) -> list[str]:
    """Retourne la liste des années de l'année en cours à l'année en cours - nb_years + 1."""
    current = datetime.now().year
    return [str(y) for y in range(current - nb_years + 1, current + 1)]


def compute_months(start_year: int) -> list[str]:
    """Retourne la liste des mois de l'année de départ jusqu'à l'année en cours."""
    current = datetime.now()
    return [
        f"{year}-{month:02d}"
        for year in range(start_year, current.year + 1)  # Année de départ incluse
        # Années passées complètes ; année actuelle limitée au mois en cours.
        for month in range(1, (current.month if year == current.year else 12) + 1)
    ]


# ---------------------------------------------------------
# PARAMÈTRES
# ---------------------------------------------------------
# Bornes mensuelles inclusives ; None = aucune sortie enregistrée.
# Source : https://www.consilium.europa.eu/en/policies/how-enlargement-works/timeline-accession-eu-member-states/
EU_MEMBERSHIP = {
    "AT": ("1995-01", None),  # Autriche
    "BE": ("1958-01", None),  # Belgique
    "BG": ("2007-01", None),  # Bulgarie
    "HR": ("2013-07", None),  # Croatie
    "CY": ("2004-05", None),  # Chypre
    "CZ": ("2004-05", None),  # Tchéquie
    "DK": ("1973-01", None),  # Danemark
    "EE": ("2004-05", None),  # Estonie
    "FI": ("1995-01", None),  # Finlande
    "FR": ("1958-01", None),  # France
    "DE": ("1958-01", None),  # Allemagne
    "GR": ("1981-01", None),  # Grèce
    "HU": ("2004-05", None),  # Hongrie
    "IE": ("1973-01", None),  # Irlande
    "IT": ("1958-01", None),  # Italie
    "LV": ("2004-05", None),  # Lettonie
    "LT": ("2004-05", None),  # Lituanie
    "LU": ("1958-01", None),  # Luxembourg
    "MT": ("2004-05", None),  # Malte
    "NL": ("1958-01", None),  # Pays-Bas
    "PL": ("2004-05", None),  # Pologne
    "PT": ("1986-01", None),  # Portugal
    "RO": ("2007-01", None),  # Roumanie
    "SK": ("2004-05", None),  # Slovaquie
    "SI": ("2004-05", None),  # Slovénie
    "ES": ("1986-01", None),  # Espagne
    "SE": ("1995-01", None),  # Suède
    "GB": ("1973-01", "2020-01"),  # Royaume-Uni
}
PRODUCTS = [
    "01061100",  # Primates
    "01061200",  # Cétacés, siréniens et pinnipèdes
    "01062000",  # Reptiles
    "01063100",  # Oiseaux de proie
    "01063200",  # Psittaciformes : perroquets, perruches…
    "01063980",  # Autres oiseaux
    "01064900",  # Insectes hors abeilles
    "03011100",  # Poissons d’ornement d’eau douce
    "03011900",  # Autres poissons d’ornement
]
REFERENCE_URL = (
    "https://ec.europa.eu/eurostat/api/dissemination/files?file="
    "comext/COMEXT_METADATA/CLASSIFICATIONS_AND_RELATIONS/"
)
FLOWS = ["1", "2"]  # 1 = Import, 2 = Export
FREQ = "M"  # "A" = annuel, "M" = mensuel
# De START_YEAR jusqu'à l'année en cours (décision PO : analyse des données depuis 2013)
START_YEAR = 2013

if FREQ == "A":
    TIME = compute_years(datetime.now().year - START_YEAR + 1)
elif FREQ == "M":
    TIME = compute_months(START_YEAR)  # De janvier START_YEAR au mois en cours

INDICATORS = ["VALUE_IN_EUROS", "QUANTITY_IN_100KG", "SUPPLEMENTARY_QUANTITY"]
# Alias conservés pour dbt ; tout nouvel indicateur utilise son code en minuscules.
INDICATOR_COLUMN_NAMES = {
    "VALUE_IN_EUROS": "valeur_en_euros",
    "QUANTITY_IN_100KG": "quantite_par_100kg",
    "SUPPLEMENTARY_QUANTITY": "quantite_complementaire",
}
MEASURE_COLUMNS = [
    INDICATOR_COLUMN_NAMES.get(indicator, indicator.lower()) for indicator in INDICATORS
]

OUTPUT_DIR = CONFIG.eurostat_output_dir
ARCHIVE_DIR = OUTPUT_DIR.parent / "archive"
API_ROOT = "https://ec.europa.eu/eurostat/api/comext/dissemination"
MAX_ATTEMPTS = 5
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}

FILES_URL = "https://ec.europa.eu/eurostat/api/dissemination/files"
BULK_ROOT = "comext/COMEXT_OTHER_DATA/NON_EU_DATASETS/"
