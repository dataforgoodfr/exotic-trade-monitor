"""
Configuration mutualisée des scripts load_source.

Deux natures de config, toutes deux validées par pydantic au lancement :
- load_source/config.yaml (commité) : URLs, chemins et tuning des sources,
  chargé et validé par load_config().
- .env (ignoré par git, documenté par .env.template) : secrets et variables
  d'extraction, chargés par des classes BaseSettings (une par source).

Une valeur manquante ou mal typée lève une erreur claire avant tout
téléchargement.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_FILE = Path(__file__).parent / "config.yaml"


# ---------------------------------------------------------
# CONTENU TYPÉ DE config.yaml
# ---------------------------------------------------------
class Paths(BaseModel):
    input_sources: Path


class IucnConfig(BaseModel):
    """Tuning de l'extraction IUCN (aucun secret ici, voir IucnSettings)."""

    base_url: str
    output_file: str
    max_concurrency: int
    min_interval: float
    batch_size: int


class CitesConfig(BaseModel):
    url_archive: str


class EurostatConfig(BaseModel):
    base_url: str
    reporter: str
    products: list[str]
    flows: list[str]
    freq: str
    time: list[str]
    indicator: str


class LoadConfig(BaseModel):
    """Contenu validé de load_source/config.yaml."""

    paths: Paths
    iucn: IucnConfig
    cites: CitesConfig
    eurostat: EurostatConfig


def load_config() -> LoadConfig:
    """Charge et valide config.yaml (erreur explicite si valeur mal typée)."""
    data = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    return LoadConfig.model_validate(data)


def source_dir(cfg: LoadConfig, source: str) -> Path:
    """Dossier des données courantes d'une source (convention last_version)."""
    return cfg.paths.input_sources / source / "last_version"


# ---------------------------------------------------------
# VARIABLES D'ENV (.env / environnement, préfixe IUCN_)
# ---------------------------------------------------------
class IucnSettings(BaseSettings):
    """Variables d'extraction IUCN, lues depuis l'environnement puis .env.

    IUCN_API_TOKEN : requis (secret, jamais loggé).
    IUCN_MAX_SPECIES : facultatif, limite le run aux N premiers taxons
    (tests) ; absent = extraction complète.
    """

    model_config = SettingsConfigDict(
        env_prefix="IUCN_", env_file=".env", extra="ignore"
    )

    api_token: SecretStr = Field(min_length=1)
    max_species: int | None = None
