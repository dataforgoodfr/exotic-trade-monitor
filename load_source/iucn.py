"""
Extraction asynchrone brute des évaluations IUCN Red List (API v4) pour le règne Animalia.

Notes techniques :
- Périmètre : Dernières évaluations (latest=true) du règne Animalia (~107 425 évaluations
  sur 1 075 pages de 100), sans filtre métier pour jointure CITES dans dbt.
- Concurrence & Rate Limits : Parallélisation bornée (MAX_CONCURRENCY = 2) avec lissage
  adaptatif (BASE_INTERVAL = 2.1s pour le burst initial de 100 requêtes, puis bascule
  automatique à STEADY_INTERVAL = 6.1s / ~9,8 req/min) et gestion des HTTP 429.
"""

import asyncio
import json
import os
import shutil
import time
from pathlib import Path

import httpx
import pandas as pd

# ---------------------------------------------------------
# PARAMÈTRES
# ---------------------------------------------------------
API_TOKEN = os.getenv("IUCN_API_TOKEN")
BASE_URL = "https://api.iucnredlist.org/api/v4"

OUTPUT_DIR = Path("dbt_ETM/input_sources/iucn/last_version")
OUTPUT_FILE = OUTPUT_DIR / "iucn_species.csv"

# None par défaut pour la prod (IUCN_MAX_PAGES=5 pour les tests)
_env_max = os.getenv("IUCN_MAX_PAGES")
MAX_PAGES: int | None = int(_env_max) if _env_max else None

MAX_CONCURRENCY = 2     # 2 requêtes simultanées max (absorbe la latence serveur ~1,85s)
BASE_INTERVAL = 2.1     # ~28,5 req/min pour consommer rapidement le burst initial
STEADY_INTERVAL = 6.1   # ~9,8 req/min en régime établi (sous le plafond de 10 req/min)
BATCH_SIZE = 50         # Sauvegarde incrémentale toutes les 50 pages (5 000 lignes)

_rate_lock = asyncio.Lock()
_last_request_ts = 0.0
_cooldown_until = 0.0
_current_interval = BASE_INTERVAL


# ---------------------------------------------------------
# APPELS API IUCN V4 ASYNCHRONES
# ---------------------------------------------------------
async def get_with_retry(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    url: str,
    params: dict | None = None,
) -> tuple[dict | None, httpx.Headers | None]:
    """Exécute un GET asynchrone avec lissage adaptatif, cooldown 429 et retry."""
    global _last_request_ts, _cooldown_until, _current_interval
    max_error_attempts = 4
    max_rate_limit_hits = 25
    error_attempts = 0
    rate_limit_hits = 0

    while True:
        async with semaphore:
            async with _rate_lock:
                now = time.perf_counter()
                if _cooldown_until > now:
                    await asyncio.sleep(_cooldown_until - now)

                now = time.perf_counter()
                wait_slot = _current_interval - (now - _last_request_ts)
                if wait_slot > 0:
                    await asyncio.sleep(wait_slot)
                _last_request_ts = time.perf_counter()

            try:
                response = await client.get(url, params=params)
            except httpx.RequestError:
                error_attempts += 1
                if error_attempts >= max_error_attempts:
                    raise
                await asyncio.sleep(2**error_attempts)
                continue

            if response.status_code == 429:
                rate_limit_hits += 1
                if rate_limit_hits >= max_rate_limit_hits:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After")
                wait = int(retry_after) if retry_after and retry_after.isdigit() else 60
                target = time.perf_counter() + wait
                if _current_interval < STEADY_INTERVAL:
                    _current_interval = STEADY_INTERVAL
                    print(
                        f"⚙️ Quota burst épuisé : passage à {STEADY_INTERVAL}s/req."
                    )
                if target > _cooldown_until:
                    _cooldown_until = target
                    print(f"⏳ Rate limit atteint (429), pause partagée de {wait}s...")
                continue

        if response.status_code == 200:
            return response.json(), response.headers
        if response.status_code == 404:
            return None, response.headers
        if response.status_code >= 500:
            error_attempts += 1
            if error_attempts < max_error_attempts:
                await asyncio.sleep(2**error_attempts)
                continue
        response.raise_for_status()


def parse_assessments(data: dict | None, page: int) -> list[dict]:
    """Transforme la réponse JSON d'une page en lignes plates pour le CSV brut."""
    if not data:
        return []

    rows = []
    for a in data.get("assessments") or []:
        scopes = [s.get("code") for s in (a.get("scopes") or [])]
        rows.append(
            {
                "source_page": page,
                "taxon_sis_id": a.get("sis_taxon_id"),
                "iucn_scientific_name": a.get("taxon_scientific_name"),
                "assessment_id": a.get("assessment_id"),
                "assessment_date": a.get("assessment_date"),
                "assessment_year": a.get("year_published"),
                "assessment_latest": a.get("latest"),
                "assessment_scopes": json.dumps(scopes),
                "categorie_uicn": a.get("red_list_category_code"),
                "possibly_extinct": a.get("possibly_extinct"),
                "possibly_extinct_in_the_wild": a.get("possibly_extinct_in_the_wild"),
            }
        )
    return rows


async def fetch_kingdom_page(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    page: int,
) -> tuple[list[dict], httpx.Headers | None]:
    """Récupère et parse une page d'évaluations pour le règne Animalia."""
    data, headers = await get_with_retry(
        client,
        semaphore,
        f"{BASE_URL}/taxa/kingdom/animalia",
        params={"page": page, "latest": "true"},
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


async def run_extraction() -> None:
    if not API_TOKEN:
        raise ValueError("Variable IUCN_API_TOKEN manquante. Utilise --env-file .env")

    existing_results = []
    processed_pages: set[int] = set()
    if OUTPUT_FILE.exists() and OUTPUT_FILE.stat().st_size > 0:
        existing_df = pd.read_csv(OUTPUT_FILE)
        if "source_page" in existing_df.columns:
            existing_results = existing_df.to_dict(orient="records")
            processed_pages = set(existing_df["source_page"].dropna().astype(int).unique())
            print(
                f"♻️ Reprise détectée : {len(processed_pages)} pages déjà traitées ignorées."
            )

    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    headers = {"Authorization": f"Bearer {API_TOKEN}", "Accept": "application/json"}
    results = list(existing_results)
    start_time = time.perf_counter()

    async with httpx.AsyncClient(headers=headers, timeout=30.0) as client:
        # 1. Requête page 1 pour découvrir total-pages
        page1_rows, resp_headers = await fetch_kingdom_page(client, semaphore, 1)
        total_pages = int((resp_headers or {}).get("total-pages", 1))
        if MAX_PAGES is not None:
            total_pages = min(total_pages, MAX_PAGES)

        if 1 not in processed_pages:
            results.extend(page1_rows)
            processed_pages.add(1)
            save_dataframe(pd.DataFrame(results), OUTPUT_FILE)

        pending_pages = [p for p in range(2, total_pages + 1) if p not in processed_pages]
        total_pending = len(pending_pages)
        print(
            f"📋 {total_pending} pages restantes sur {total_pages} "
            f"(concurrence max : {MAX_CONCURRENCY})."
        )

        if total_pending == 0:
            print("✅ Rien à mettre à jour.")
            return

        processed_count = 0
        for i in range(0, total_pending, BATCH_SIZE):
            batch_pages = pending_pages[i : i + BATCH_SIZE]
            batch_outputs = await asyncio.gather(
                *(fetch_kingdom_page(client, semaphore, p) for p in batch_pages)
            )
            for rows, _ in batch_outputs:
                results.extend(rows)

            processed_count += len(batch_pages)
            elapsed = time.perf_counter() - start_time
            rate = processed_count / elapsed if elapsed > 0 else 0

            save_dataframe(pd.DataFrame(results), OUTPUT_FILE)
            print(
                f"💾 {processed_count}/{total_pending} pages traitées "
                f"({elapsed:.1f}s écoulées, {rate:.2f} pages/s)."
            )

    total_time = time.perf_counter() - start_time
    file_size_kb = OUTPUT_FILE.stat().st_size / 1024
    print(
        f"✅ Extraction terminée en {total_time:.1f}s : {OUTPUT_FILE} "
        f"({len(results)} lignes, {file_size_kb:.1f} Ko)."
    )


if __name__ == "__main__":
    asyncio.run(run_extraction())