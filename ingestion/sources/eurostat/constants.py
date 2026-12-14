"""Calcul des périodes et référentiel des adhésions à l’UE."""

from datetime import datetime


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


def compute_periods(freq: str, start_year: int) -> list[str]:
    """Calcule les périodes demandées jusqu’à l’année ou au mois courant."""
    if freq == "A":
        return compute_years(datetime.now().year - start_year + 1)
    if freq == "M":
        return compute_months(start_year)
    raise ValueError(f"Fréquence Eurostat non prise en charge : {freq}")
