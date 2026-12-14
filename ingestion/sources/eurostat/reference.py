"""Produits, pays déclarants, adhésions à l’UE et unités officielles."""

import csv
import xml.etree.ElementTree as ET  # nosec B405 - métadonnées Eurostat via HTTPS
from datetime import datetime

from ingestion.config import CONFIG, EurostatDatasetConfig
from ingestion.sources.eurostat.constants import EU_MEMBERSHIP
from ingestion.sources.eurostat.http import request_get


def products_for(products: list[str], product_digits: int) -> list[str]:
    """Déduit les préfixes produits, sans doublons et dans l’ordre d’origine."""
    return list(dict.fromkeys(product[:product_digits] for product in products))


def pays_dans_ue(reporter: str, period: str) -> bool | None:
    """Retourne True si le pays était membre de l'UE à la période donnée, False sinon."""
    if reporter not in EU_MEMBERSHIP:
        return False
    start, end = EU_MEMBERSHIP[reporter]
    first_month = f"{period}-01" if len(period) == 4 else period
    last_month = f"{period}-12" if len(period) == 4 else period
    member_at_start = start <= first_month and (end is None or first_month <= end)
    member_at_end = start <= last_month and (end is None or last_month <= end)
    # Une année d'adhésion/sortie partielle n'a pas de booléen unique.
    return member_at_start if member_at_start == member_at_end else None


def available_reporters(dataset: EurostatDatasetConfig) -> list[str]:
    """Découvre les pays/territoires déclarants, sans agrégats UE/zone euro."""
    url = f"{CONFIG.eurostat.api_root}/sdmx/2.1/contentconstraint/ESTAT/{dataset.code}"
    with request_get(url) as response:
        # Source HTTPS fixe ; ElementTree ne résout pas les entités externes.
        root = ET.fromstring(response.content)  # nosec B314
    keys = root.findall(".//{*}KeyValue[@id='reporter']")
    codes = {value.text for key in keys for value in key.findall("{*}Value")}
    countries = sorted(
        code for code in codes if code and len(code) == 2 and code not in {"EU", "EA"}
    )
    if not countries:
        raise ValueError(f"Aucun pays déclarant dans les métadonnées {dataset.code}.")
    return countries


def load_supplementary_units(
    products: list[str], periods: list[str]
) -> dict[tuple[str, str], str | None]:
    """Charge les unités officielles une fois par collecte, sans fichier intermédiaire.

    NO_SU = code NC8 valide sans unité ; None = code inconnu à cette date.
    Les bornes sont inclusives ; la période est datée à son premier jour.
    """
    references = []
    for path in ["CLASSIFICATIONS/ENGLISH/CN.txt", "RELATIONS/CN8-SUPPL_UNIT.txt"]:
        rows = {}
        with request_get(CONFIG.eurostat.reference_url + path) as response:
            # Les fichiers officiels sont tabulés, sans en-tête, encodés en Latin-1.
            records = list(
                csv.reader(
                    response.content.decode("latin1").splitlines(), delimiter="\t"
                )
            )
        if not records or any(len(row) != 4 for row in records):
            raise ValueError(f"Référentiel Eurostat vide ou invalide : {path}")
        for row in records:
            if row[0] in products:
                rows.setdefault(row[0], []).append(row)
        references.append(rows)
    cn, units = references

    def active(start: str, end: str, date: datetime) -> bool:
        return (
            datetime.strptime(start, "%d/%m/%Y")
            <= date
            <= datetime.strptime(end, "%d/%m/%Y")
        )

    result = {}
    for product in products:
        for period in periods:
            date = datetime.strptime(
                period + ("-01-01" if len(period) == 4 else "-01"), "%Y-%m-%d"
            )
            known = any(active(row[1], row[2], date) for row in cn.get(product, []))
            matches = {
                row[1] for row in units.get(product, []) if active(row[2], row[3], date)
            }
            if len(matches) > 1 or (matches and not known):
                raise ValueError(
                    f"Référentiels Eurostat incohérents : {product}/{period}"
                )
            unit = next(iter(matches), "NO_SU") if known else None
            # Alias historique conservé ; les autres codes d'unité restent officiels.
            result[product, period] = "p/st" if unit == "PST" else unit
    return result
