"""
Extraction asynchrone brute des évaluations IUCN Red List (API v4) pour le règne Animalia.

Notes techniques :
- Périmètre : Dernières évaluations (latest=true) du règne Animalia (~107 425 évaluations
  sur 1 075 pages de 100), sans filtre métier pour jointure CITES dans dbt.
- Concurrence & Rate Limits : Parallélisation bornée avec lissage adaptatif
  (base_interval pour le burst initial de 100 requêtes, puis bascule automatique vers
  steady_interval ~9,8 req/min) et gestion partagée des HTTP 429.
"""

import asyncio
import datetime
import json
import shutil
import time
from pathlib import Path
from typing import Any

import httpx
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from ingestion import INPUT_SOURCES_DIR
from ingestion.storage import upload_folder, upload_json


# ---------------------------------------------------------
# CONFIGURATION & MODÈLES PYDANTIC
# ---------------------------------------------------------
class Settings(BaseSettings):
    """Configuration centralisée pour l'extraction IUCN."""

    # API
    iucn_api_token: str
    iucn_base_url: str = "https://api.iucnredlist.org/api/v4"
    iucn_kingdom_endpoint: str = "taxa/kingdom/{kingdom}"
    iucn_kingdom: str = "animalia"

    # Extraction
    iucn_latest_only: bool = True
    iucn_max_pages: int | None = None
    batch_size: int = 50
    max_concurrency: int = 2

    # Rate limiting
    base_interval: float = 2.1
    steady_interval: float = 6.1
    max_error_attempts: int = 4
    max_rate_limit_hits: int = 25

    # HTTP
    request_timeout: float = 30.0
    default_retry_delay: int = 60

    # Output
    output_dir: Path = INPUT_SOURCES_DIR / "iucn" / "last_version"
    output_filename: str = "iucn_species.csv"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def output_file(self) -> Path:
        """Retourne le chemin complet du fichier CSV de sortie."""
        return self.output_dir / self.output_filename

    @property
    def kingdom_url(self) -> str:
        """Retourne l'URL complète de l'endpoint kingdom configuré."""
        endpoint = self.iucn_kingdom_endpoint.format(kingdom=self.iucn_kingdom)
        return f"{self.iucn_base_url}/{endpoint}"


class Assessment(BaseModel):
    """Modèle de validation d'une évaluation retournée par l'API IUCN v4."""

    model_config = ConfigDict(extra="ignore")

    sis_taxon_id: int
    taxon_scientific_name: str
    assessment_id: int
    assessment_date: str | None = None
    year_published: str | int | None = None
    latest: bool
    scopes: list[str] = Field(default_factory=list)
    red_list_category_code: str | None = None
    possibly_extinct: bool = False
    possibly_extinct_in_the_wild: bool = False

    @field_validator("scopes", mode="before")
    @classmethod
    def extract_scope_descriptions(_cls, raw_scopes: Any) -> list[str]:
        """Extrait le libellé anglais (ex: 'Global') plutôt que le code numérique."""
        if not raw_scopes:
            return []
        descriptions: list[str] = []
        for scope in raw_scopes:
            if isinstance(scope, dict):
                desc = (scope.get("description") or {}).get("en")
                fallback = scope.get("code")
                label = desc or fallback
                if label is not None:
                    descriptions.append(str(label))
            elif isinstance(scope, str):
                descriptions.append(scope)
        return descriptions

    def to_csv_row(self, page: int) -> dict[str, Any]:
        """Convertit l'évaluation validée en ligne plate pour le CSV brut."""
        return {
            "source_page": page,
            "taxon_sis_id": self.sis_taxon_id,
            "iucn_scientific_name": self.taxon_scientific_name,
            "assessment_id": self.assessment_id,
            "assessment_date": self.assessment_date,
            "assessment_year": self.year_published,
            "assessment_latest": self.latest,
            "assessment_scopes": json.dumps(self.scopes),
            "categorie_uicn": self.red_list_category_code,
            "possibly_extinct": self.possibly_extinct,
            "possibly_extinct_in_the_wild": self.possibly_extinct_in_the_wild,
        }


class RateLimiterState:
    """État partagé entre les coroutines pour le lissage de débit et les 429."""

    def __init__(self, base_interval: float) -> None:
        self.lock = asyncio.Lock()
        self.last_request_ts = 0.0
        self.cooldown_until = 0.0
        self.current_interval = base_interval


# ---------------------------------------------------------
# APPELS API IUCN V4 ASYNCHRONES
# ---------------------------------------------------------
async def get_with_retry(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    rate_state: RateLimiterState,
    settings: Settings,
    url: str,
    params: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, httpx.Headers | None]:
    """Exécute un GET asynchrone avec lissage adaptatif, cooldown 429 et retry."""
    error_attempts = 0
    rate_limit_hits = 0

    while True:
        async with semaphore:
            async with rate_state.lock:
                now = time.perf_counter()
                if rate_state.cooldown_until > now:
                    await asyncio.sleep(rate_state.cooldown_until - now)

                now = time.perf_counter()
                wait_slot = rate_state.current_interval - (
                    now - rate_state.last_request_ts
                )
                if wait_slot > 0:
                    await asyncio.sleep(wait_slot)
                rate_state.last_request_ts = time.perf_counter()

            try:
                response = await client.get(url, params=params)
            except httpx.RequestError:
                error_attempts += 1
                if error_attempts >= settings.max_error_attempts:
                    raise
                await asyncio.sleep(2**error_attempts)
                continue

            if response.status_code == 429:
                rate_limit_hits += 1
                if rate_limit_hits >= settings.max_rate_limit_hits:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After")
                wait = (
                    int(retry_after)
                    if retry_after and retry_after.isdigit()
                    else settings.default_retry_delay
                )
                target = time.perf_counter() + wait
                if rate_state.current_interval < settings.steady_interval:
                    rate_state.current_interval = settings.steady_interval
                    print(
                        f"⚙️ Quota burst épuisé : passage à "
                        f"{settings.steady_interval}s/req."
                    )
                if target > rate_state.cooldown_until:
                    rate_state.cooldown_until = target
                    print(f"⏳ Rate limit atteint (429), pause partagée de {wait}s...")
                continue

        if response.status_code == 200:
            return response.json(), response.headers
        if response.status_code == 404:
            return None, response.headers
        if response.status_code >= 500:
            error_attempts += 1
            if error_attempts < settings.max_error_attempts:
                await asyncio.sleep(2**error_attempts)
                continue
        response.raise_for_status()


def parse_assessments(data: dict[str, Any] | None, page: int) -> list[dict[str, Any]]:
    """Valide les évaluations via Pydantic et les convertit en lignes CSV."""
    if not data:
        return []

    assessments = [
        Assessment.model_validate(item) for item in (data.get("assessments") or [])
    ]
    return [assessment.to_csv_row(page) for assessment in assessments]


async def fetch_kingdom_page(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    rate_state: RateLimiterState,
    settings: Settings,
    page: int,
) -> tuple[list[dict[str, Any]], httpx.Headers | None]:
    """Récupère et parse une page d'évaluations pour le règne configuré."""
    params: dict[str, Any] = {"page": page}
    if settings.iucn_latest_only:
        params["latest"] = "true"

    data, headers = await get_with_retry(
        client,
        semaphore,
        rate_state,
        settings,
        settings.kingdom_url,
        params=params,
    )
    return parse_assessments(data, page), headers


# ---------------------------------------------------------
# SAUVEGARDE ET ORCHESTRATION
# ---------------------------------------------------------
def save_dataframe(df: pd.DataFrame, target_file: Path) -> None:
    """Écrit le CSV de manière atomique via un fichier temporaire."""
    target_file.parent.mkdir(parents=True, exist_ok=True)
    temp_file = target_file.with_suffix(".tmp.csv")
    df.to_csv(temp_file, index=False, sep=",", encoding="utf-8-sig")
    shutil.move(temp_file, target_file)


def publish_to_storage(output_dir: Path) -> None:
    """Publie le dossier local IUCN et ses métadonnées sur Cellar S3."""
    load_date = datetime.date.today().isoformat()
    upload_folder(output_dir, "iucn/last_version")
    upload_json({"load_date": load_date}, "iucn/metadata.json")


async def run_extraction() -> None:
    settings = Settings()  # type: ignore[call-arg]
    output_file = settings.output_file

    existing_results: list[dict[str, Any]] = []
    processed_pages: set[int] = set()
    if output_file.exists() and output_file.stat().st_size > 0:
        existing_df = pd.read_csv(output_file)
        if "source_page" in existing_df.columns:
            existing_results = existing_df.to_dict(orient="records")
            processed_pages = set(
                existing_df["source_page"].dropna().astype(int).unique()
            )
            print(
                f"♻️ Reprise détectée : {len(processed_pages)} pages déjà traitées ignorées."
            )

    semaphore = asyncio.Semaphore(settings.max_concurrency)
    rate_state = RateLimiterState(base_interval=settings.base_interval)
    headers = {
        "Authorization": f"Bearer {settings.iucn_api_token}",
        "Accept": "application/json",
    }
    results = list(existing_results)
    start_time = time.perf_counter()

    async with httpx.AsyncClient(
        headers=headers, timeout=settings.request_timeout
    ) as client:
        page1_rows, resp_headers = await fetch_kingdom_page(
            client, semaphore, rate_state, settings, 1
        )
        total_pages = int((resp_headers or {}).get("total-pages", 1))
        if settings.iucn_max_pages is not None:
            total_pages = min(total_pages, settings.iucn_max_pages)

        if 1 not in processed_pages:
            results.extend(page1_rows)
            processed_pages.add(1)
            save_dataframe(pd.DataFrame(results), output_file)

        pending_pages = [
            p for p in range(2, total_pages + 1) if p not in processed_pages
        ]
        total_pending = len(pending_pages)
        print(
            f"📋 {total_pending} pages restantes sur {total_pages} "
            f"(concurrence max : {settings.max_concurrency})."
        )

        if total_pending == 0:
            print("✅ Rien à mettre à jour.")
            publish_to_storage(settings.output_dir)
            return

        processed_count = 0
        for batch_start in range(0, total_pending, settings.batch_size):
            batch_pages = pending_pages[batch_start : batch_start + settings.batch_size]
            batch_outputs = await asyncio.gather(
                *(
                    fetch_kingdom_page(
                        client, semaphore, rate_state, settings, page_num
                    )
                    for page_num in batch_pages
                )
            )
            for rows, _ in batch_outputs:
                results.extend(rows)

            processed_count += len(batch_pages)
            elapsed = time.perf_counter() - start_time
            rate = processed_count / elapsed if elapsed > 0 else 0

            save_dataframe(pd.DataFrame(results), output_file)
            print(
                f"💾 {processed_count}/{total_pending} pages traitées "
                f"({elapsed:.1f}s écoulées, {rate:.2f} pages/s)."
            )

    total_time = time.perf_counter() - start_time
    file_size_kb = output_file.stat().st_size / 1024
    print(
        f"✅ Extraction terminée en {total_time:.1f}s : {output_file} "
        f"({len(results)} lignes, {file_size_kb:.1f} Ko)."
    )
    publish_to_storage(settings.output_dir)


def run() -> None:
    """Point d'entrée synchrone appelé par le CLI d'ingestion."""
    asyncio.run(run_extraction())


if __name__ == "__main__":
    run()
