"""
Configuration mutualisée des scripts load_source.

Deux natures de config, toutes deux validées par pydantic :
- load_source/config.yaml: URLs, chemins des sources,
  chargé et validé par load_config(), exposé via l'instance partagée `CONFIG`.
- .env (ignoré par git, documenté par .env.template) : secrets et variables
  d'extraction
"""

import logging
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

CONFIG_FILE = Path(__file__).parent / "config.yaml"


logger = logging.getLogger("loader")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
    )
    logger.addHandler(_handler)


# ---------------------------------------------------------
# CONTENU TYPÉ DE config.yaml
# ---------------------------------------------------------


class IucnConfig(BaseModel):
    base_url: str
    output_file: str
    output_dir: Path
    max_concurrency: int
    min_interval: float
    batch_size: int


class CitesConfig(BaseModel):
    url_archive: str
    output_dir: Path


class EurostatConfig(BaseModel):
    base_url: str
    reporter: str
    products: list[str]
    flows: list[str]
    freq: str
    time: list[str]
    indicator: str
    output_dir: Path


class LoadConfig(BaseModel):
    """Contenu validé de load_source/config.yaml."""

    input_sources: Path
    iucn: IucnConfig
    cites: CitesConfig
    eurostat: EurostatConfig


def load_config() -> LoadConfig:
    """Charge et valide config.yaml (erreur explicite si valeur mal typée)."""
    data = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    return LoadConfig.model_validate(data)


# ---------------------------------------------------------
# VARIABLES D'ENV (.env / environnement, noms explicites par champ)
# ---------------------------------------------------------
class Settings(BaseSettings):
    """Variables du fichier .env, lues depuis l'environnement puis .env.

    Une classe générique pour toutes les sources ; chaque champ porte le
    nom de sa variable d'env via validation_alias.
    """

    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", populate_by_name=True
    )

    iucn_api_token: SecretStr = Field(min_length=1, validation_alias="IUCN_API_TOKEN")


CONFIG: LoadConfig = load_config()
SETTINGS: Settings = Settings()
