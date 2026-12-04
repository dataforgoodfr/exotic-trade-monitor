"""Collecte des données de commerce international via l'API Eurostat Comext.

Références officielles :
- Guide API Comext : accès, jeux disponibles et contraintes d'extraction.
  https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database
- Métadonnées du commerce international : dimensions, valeurs et quantités (§3.4).
  https://ec.europa.eu/eurostat/cache/metadata/en/ext_go_agg_esms.htm
- Manuel Comext : interprétation des données et unités complémentaires.
  https://ec.europa.eu/eurostat/documents/3859598/23178546/KS-01-26-012-EN-N.pdf/a502437f-c3d2-b1c8-df8b-95ed12e992a0
"""

import csv
import json
import logging
import os
import re
import shutil
import xml.etree.ElementTree as ET  # nosec B405 - métadonnées Eurostat via HTTPS
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from io import BytesIO
from pathlib import Path
from random import uniform
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import perf_counter, sleep

import pandas as pd
import py7zr
import requests
from pyjstat import pyjstat

from ingestion import INPUT_SOURCES_DIR


# N dernières années + année en cours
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

API_ROOT = "https://ec.europa.eu/eurostat/api/comext/dissemination"
OUTPUT_DIR = INPUT_SOURCES_DIR / "eurostat" / "last_version"
ARCHIVE_DIR = INPUT_SOURCES_DIR / "eurostat" / "archive"
MAX_ATTEMPTS = 5
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
logger = logging.getLogger(__name__)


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
FILES_URL = "https://ec.europa.eu/eurostat/api/dissemination/files"
BULK_ROOT = "comext/COMEXT_OTHER_DATA/NON_EU_DATASETS/"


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


# ---------------------------------------------------------
# RÉCUPÉRATION DES DONNÉES
# ---------------------------------------------------------
def fetch_comext_data(
    product: str | list[str],
    flow: str | list[str],
    years: list[str],
    reporter: str,
    freq: str,
    indicator: str | list[str],
    *,
    metrics: dict[str, int] | None = None,
    dataset: Dataset = CN8,
) -> dict:
    params = {
        "format": "JSON",
        "lang": "FR",
        "freq": freq,
        "reporter": reporter,
        "time": years,
        "flow": flow,  # Une liste devient flow=1&flow=2 dans l'URL
        "product": product,  # Même principe pour plusieurs codes NC8
        "indicators": indicator,
    }
    url = f"{API_ROOT}/statistics/1.0/data/{dataset.code}"
    with request_get(url, params) as response:
        data = response.json()
        if metrics is not None:
            metrics["response_bytes"] = len(response.content)
        return data


def request_get(url: str, params: dict | None = None) -> requests.Response:
    """GET avec reprise des erreurs transitoires, données et référentiels inclus.

    L'appelant ferme la réponse réussie avec un bloc with.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = None
        try:
            response = requests.get(url, params=params, timeout=60)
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
                response is None or response.status_code not in RETRYABLE_STATUSES
            ):
                raise
            if attempt == MAX_ATTEMPTS:
                raise
            logger.warning(
                "Eurostat url=%s paramètres=%s : tentative %s/%s échouée (%s), "
                "nouvel essai dans %.1f s",
                url,
                params,
                attempt,
                MAX_ATTEMPTS,
                error,
                delay,
            )
        sleep(delay)


def available_reporters(dataset: Dataset) -> list[str]:
    """Découvre les pays/territoires déclarants, sans agrégats UE/zone euro."""
    url = f"{API_ROOT}/sdmx/2.1/contentconstraint/ESTAT/{dataset.code}"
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


def export_atomic(df: pd.DataFrame, filename: str = CN8.filename) -> Path:
    """Archive par copie puis remplace le CSV sans exposer d'écriture partielle.

    Le temporaire reste sur le même système de fichiers que la destination.
    Une erreur d'écriture, d'archivage ou de remplacement préserve l'ancien CSV.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_file = OUTPUT_DIR / filename
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            suffix=".tmp",
            prefix=".eurostat-",
            dir=OUTPUT_DIR.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            df.to_csv(temporary, index=False, sep=",")
            temporary.flush()
            os.fsync(temporary.fileno())
        if output_file.exists():
            ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            previous_version = ARCHIVE_DIR / f"archive_{stamp}"
            previous_version.mkdir()
            shutil.copy2(output_file, previous_version / filename)
        os.replace(temporary_path, output_file)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    return output_file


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
        with request_get(REFERENCE_URL + path) as response:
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


def parse_jsonstat(
    data: dict,
    supplementary_units: dict[tuple[str, str], str | None],
    dataset: Dataset = CN8,
) -> pd.DataFrame:
    """Retourne une ligne par pays, partenaire, période, produit et flux."""
    # Évite l'erreur pyjstat lorsque la réponse ne contient aucune observation.
    if not data.get("value") or 0 in data.get("size", []):
        return pd.DataFrame()
    json_dataset = pyjstat.Dataset.read(json.dumps(data))
    df = (
        json_dataset.write("dataframe").dropna(subset=["value"]).copy()
    )  # Garde les zéros
    if not df.empty:
        # Codes réels par ligne, même avec plusieurs produits et flux.
        codes = json_dataset.write("dataframe", naming="id").loc[df.index].copy()
        df["product_query"] = codes.loc[df.index, "product"]
        df["flow_query"] = codes.loc[df.index, "flow"]
        # Référentiel produit : l'unité reste connue même si la quantité est absente.
        if dataset.supplementary_units:
            df["unite_complementaire"] = pd.array(
                [
                    supplementary_units.get((product, period))
                    for product, period in zip(
                        codes["product"], codes["time"], strict=True
                    )
                ],
                dtype="string",
            )
        # Appartenance du pays déclarant à la période de chaque observation.
        df["pays_dans_ue"] = pd.array(
            [
                pays_dans_ue(reporter, period)
                for reporter, period in zip(
                    codes.loc[df.index, "reporter"],
                    codes.loc[df.index, "time"],
                    strict=True,
                )
            ],
            dtype="boolean",  # Années partielles conservées comme valeurs manquantes
        )
        # Le pivot sur les codes évite de confondre des libellés identiques.
        dimensions = [name for name in data["id"] if name != "indicators"]
        if not codes["indicators"].isin(dataset.measures).all():
            raise ValueError("Indicateur Eurostat inattendu dans la réponse.")
        # pivot() échoue sur les doublons : aucune somme implicite.
        measures = codes.pivot(index=dimensions, columns="indicators", values="value")
        # Seuls les indicateurs configurés sont exportés, même sans valeur reçue.
        measures = measures.reindex(columns=list(dataset.measures))
        measures.columns = list(dataset.measures.values())
        # Masse conservée dans l'unité API propre au jeu.
        labels = df.drop(columns=["INDICATORS", "value"])
        labels.index = pd.MultiIndex.from_frame(codes[dimensions])
        labels = labels.loc[~labels.index.duplicated()]
        # Une mesure absente reste nulle ; les autres mesures restent disponibles.
        df = labels.join(measures, validate="one_to_one").reset_index(drop=True)
        df["api_updated"] = data.get("updated")
    return df


# ---------------------------------------------------------
# PROGRAMME PRINCIPAL
# ---------------------------------------------------------
def read_bulk_nc8(content: bytes, dataset: Dataset) -> pd.DataFrame:
    """Ne conserve que les vrais codes NC8 ciblés, jamais les codes HS6 suffixés XX."""
    with TemporaryDirectory() as directory:
        with py7zr.SevenZipFile(BytesIO(content)) as archive:
            names = archive.getnames()
            if len(names) != 1 or Path(names[0]).name != names[0]:
                raise ValueError(
                    "Archive Eurostat inattendue : un seul fichier est attendu."
                )
            archive.extractall(path=directory)
        chunks = []
        for chunk in pd.read_csv(
            Path(directory) / names[0], dtype=str, chunksize=100_000
        ):
            chunk = chunk.loc[
                chunk["PRODUCT_NC"].isin(dataset.products) & chunk["FLOW"].isin(FLOWS)
            ].copy()
            chunks.append(chunk)
    df = pd.concat(chunks, ignore_index=True)
    columns = {
        "REPORTER": "reporter_code",
        "PARTNER": "partner_code",
        "PRODUCT_NC": "product_code",
        "FLOW": "flow_code",
        "PERIOD": "time_period",
        "TRADE_TYPE": "trade_type",
        "STAT_PROCEDURE": "stat_procedure",
        "SUPPL_UNIT": "unite_complementaire",
        **dataset.measures,
    }
    df = df[list(columns)].rename(columns=columns)
    df["time_period"] = df["time_period"].str[:4] + "-" + df["time_period"].str[4:]
    df["unite_complementaire"] = df["unite_complementaire"].replace("PST", "p/st")
    for column in dataset.measures.values():
        df[column] = pd.to_numeric(df[column], errors="raise")
    # NO_SU : aucun comptage d'individus, même si le fichier contient un zéro.
    df.loc[df["unite_complementaire"].eq("NO_SU"), "quantite_complementaire"] = pd.NA
    return df.dropna(subset=list(dataset.measures.values()), how="all")


def run_bulk_dataset(dataset: Dataset) -> None:
    directory = BULK_ROOT + dataset.bulk_directory
    with request_get(FILES_URL, {"dir": directory}) as response:
        months = sorted(
            set(
                re.findall(
                    re.escape(dataset.bulk_prefix) + r"(\d{6})\.7z", response.text
                )
            )
        )
    periods = {period.replace("-", "") for period in TIME}
    months = [month for month in months if month in periods]
    if not months:
        raise RuntimeError(f"Aucune archive mensuelle disponible pour {dataset.code}.")
    frames = []
    extracted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for month in months:
        filename = f"{directory}/{dataset.bulk_prefix}{month}.7z"
        with request_get(FILES_URL, {"file": filename}) as response:
            df = read_bulk_nc8(response.content, dataset)
        print(f"{dataset.code} {month} : {len(df)} lignes NC8", flush=True)
        frames.append(df)
    final = pd.concat(frames, ignore_index=True)
    if final.empty:
        raise RuntimeError(f"Aucune donnée NC8 récupérée pour {dataset.code}.")
    final["extracted_at"] = extracted_at
    export_atomic(final, dataset.filename)
    print(f"{dataset.code} : {len(final)} lignes exportées dans {dataset.filename}")


def run_dataset(dataset: Dataset) -> None:
    if dataset.bulk_directory:
        run_bulk_dataset(dataset)
        return
    run_started_at = perf_counter()  # Durée totale, archivage et export inclus
    # Utilisé pour ajouter la date d'extraction dans le jeu de données
    extracted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    reporters = available_reporters(dataset)
    products = list(dataset.products)
    indicators = list(dataset.measures)
    measure_columns = list(dataset.measures.values())
    supplementary_units = (
        load_supplementary_units(products, TIME) if dataset.supplementary_units else {}
    )
    print(f"Jeu {dataset.code} : {len(reporters)} déclarants : {', '.join(reporters)}")

    # Un lot par pays/année ; produits et flux restent regroupés.
    periods_by_year: dict[str, list[str]] = {}
    for period in TIME:
        periods_by_year.setdefault(period[:4], []).append(period)

    all_data = []
    batch_count = 0
    empty_batches = 0
    response_bytes = 0
    for reporter in reporters:
        for year, periods in periods_by_year.items():
            print(
                f"Récupération {dataset.code} : pays={reporter}, année={year}, périodes={len(periods)}..."
            )
            started_at = perf_counter()  # Durée du lot : requête et conversion
            metrics: dict[str, int] = {}
            # Toute erreur interrompt la collecte avant l'archivage et l'export.
            raw = fetch_comext_data(
                products,
                FLOWS,
                periods,
                reporter,
                FREQ,
                indicators,
                metrics=metrics,
                dataset=dataset,
            )
            df = parse_jsonstat(raw, supplementary_units, dataset)
            batch_count += 1
            response_bytes += metrics["response_bytes"]
            print(
                f"Lot {reporter}/{year} : {perf_counter() - started_at:.2f} s | "
                f"JSON décompressé={metrics['response_bytes'] / 1024:.1f} Kio | "
                f"{len(df)} lignes après pivot | "
                f"{int(df[measure_columns].count().sum()) if not df.empty else 0} mesures renseignées"
            )
            if df.empty:
                empty_batches += 1
                print(f"Aucune valeur renseignée : pays={reporter}, année={year}.")
                continue
            df["reporter_query"] = reporter  # Code pays conservé avec le libellé
            all_data.append(df)

    # ---------------------------------------------------------
    # CONSOLIDATION ET EXPORT
    # ---------------------------------------------------------

    if all_data:
        final_df = pd.concat(all_data, ignore_index=True)
        # Ajouter une colonne avec la date d'extraction dans le jeu de données (heure locale pas de l'API)
        final_df["extracted_at"] = extracted_at

        output_file = export_atomic(final_df, dataset.filename)
        print(f"✅ Export terminé : {output_file.name}")
        # Résumé affiché uniquement après une écriture réussie.
        print(f"  Fichier : {output_file}")
        print(f"  Taille CSV : {output_file.stat().st_size / 1024:.1f} Kio")
        print(f"  Durée totale : {perf_counter() - run_started_at:.2f} s")
        print(f"  Lignes exportées : {len(final_df)}")
        print(f"  Lots traités : {batch_count}, dont {empty_batches} vides")
        print(f"  JSON décompressé reçu au total : {response_bytes / 1024:.1f} Kio")
        print(
            f"  Périmètre demandé : {len(reporters)} pays, {len(products)} produits, "
            f"{len(FLOWS)} flux ; périodes {min(TIME)} à {max(TIME)}"
        )
    else:
        raise RuntimeError(f"Aucune donnée récupérée pour {dataset.code}.")


def run() -> None:
    """Extrait tous les pays de chaque jeu dans son CSV, atomique par fichier.

    Le HS6 commun permet les comparaisons ; le NC8 disponible apporte le détail.
    Les jeux se recouvrent et ne sont pas additionnables.
    Une erreur interrompt le programme et empêche la publication Cellar.
    """
    for dataset in DATASETS:
        run_dataset(dataset)


if __name__ == "__main__":
    run()
