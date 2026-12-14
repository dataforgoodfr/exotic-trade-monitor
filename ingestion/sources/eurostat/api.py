"""Collecte Comext et conversion JSON-stat en tableaux de mesures."""

import json

import pandas as pd
from pyjstat import pyjstat

from ingestion.config import CONFIG, EurostatDatasetConfig
from ingestion.sources.eurostat.http import request_get
from ingestion.sources.eurostat.reference import pays_dans_ue


def fetch_comext_data(
    product: str | list[str],
    flow: str | list[str],
    years: list[str],
    reporter: str,
    freq: str,
    indicator: str | list[str],
    *,
    metrics: dict[str, int] | None = None,
    dataset: EurostatDatasetConfig | None = None,
) -> dict:
    if dataset is None:
        dataset = CONFIG.eurostat.datasets["cn8"]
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
    url = f"{CONFIG.eurostat.api_root}/statistics/1.0/data/{dataset.code}"
    with request_get(url, params) as response:
        data = response.json()
        if metrics is not None:
            metrics["response_bytes"] = len(response.content)
        return data


def parse_jsonstat(
    data: dict,
    supplementary_units: dict[tuple[str, str], str | None],
    dataset: EurostatDatasetConfig | None = None,
) -> pd.DataFrame:
    """Retourne une ligne par pays, partenaire, période, produit et flux."""
    if dataset is None:
        dataset = CONFIG.eurostat.datasets["cn8"]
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
