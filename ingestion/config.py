"""
Configuration mutualisée des scripts load_source.

Deux natures de config, toutes deux validées par pydantic :
- ingestion/config.yaml: URLs, chemins des sources,
  chargé et validé par load_config(), exposé via l'instance partagée `CONFIG`.
- .env (ignoré par git, documenté par .env.template) : secrets et variables
  d'extraction, exposés via l'instance partagée `SETTINGS` (classe Settings).
"""

import logging
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from ingestion import REPO_ROOT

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
    kingdom_endpoint: str
    kingdom: str
    latest_only: bool
    output_file: str
    output_dir: Path
    batch_size: int
    max_concurrency: int
    base_interval: float
    steady_interval: float
    max_error_attempts: int
    max_rate_limit_hits: int
    request_timeout: float
    default_retry_delay: int

    @property
    def kingdom_url(self) -> str:
        endpoint = self.kingdom_endpoint.format(kingdom=self.kingdom)
        return f"{self.base_url}/{endpoint}"


class CitesConfig(BaseModel):
    url_archive: str
    output_dir: Path


class EurostatDatasetConfig(BaseModel):
    """Paramètres d’un jeu Eurostat et correspondance des mesures CSV."""

    code: str
    product_digits: int
    measures: dict[str, str]
    filename: str
    supplementary_units: bool = False
    bulk_directory: str = ""
    bulk_prefix: str = ""


class EurostatConfig(BaseModel):
    """Paramètres de collecte Eurostat chargés depuis config.yaml."""

    # TODO: valider les codes NC8, les flux et les bornes.
    # TODO: vérifier la compatibilité de la fréquence avec les archives mensuelles.
    api_root: str
    files_url: str
    reference_url: str
    bulk_root: str
    products: list[str]
    flows: list[str]
    freq: str
    start_year: int
    output_dir: Path
    timeout_seconds: float
    max_attempts: int
    retryable_statuses: list[int]
    datasets: dict[str, EurostatDatasetConfig] = Field(min_length=1)

    @field_validator("datasets", mode="after")
    @classmethod
    def _validate_dataset_filenames(
        _cls, value: dict[str, EurostatDatasetConfig]
    ) -> dict[str, EurostatDatasetConfig]:
        """Empêche un jeu de remplacer le fichier d’un autre jeu."""
        filenames = [dataset.filename for dataset in value.values()]
        if len(filenames) != len(set(filenames)):
            raise ValueError("Chaque jeu Eurostat doit avoir un filename distinct.")
        return value


class SpeciesPlusConfig(BaseModel):
    base_url: str
    download_endpoint: str
    timeout_seconds: float
    reporter: str
    output_dir: Path


class CellarConfig(BaseModel):
    """Stockage S3 Clever Cloud (les clés restent dans .env)."""

    endpoint_url: str
    region: str
    bucket: str
    archive_max_versions: int


class LoadConfig(BaseModel):
    """Contenu validé de ingestion/config.yaml."""

    input_sources: Path
    cellar: CellarConfig
    iucn: IucnConfig
    cites: CitesConfig
    eurostat: EurostatConfig
    species_plus: SpeciesPlusConfig

    @field_validator("input_sources", mode="after")
    @classmethod
    def _resolve_input_sources(_cls, value: Path) -> Path:
        """Ancre le chemin relatif sur la racine du dépôt, pas sur le CWD.

        config.yaml reste portable (chemin relatif), mais les écritures des
        scripts d'ingestion ne dépendent plus du répertoire de lancement.
        Un chemin absolu (CI, conteneur) est conservé tel quel.
        """
        return value if value.is_absolute() else (REPO_ROOT / value).resolve()

    # Chemins de sortie absolus, dérivés de input_sources + output_dir.
    @property
    def iucn_output_dir(self) -> Path:
        return self.input_sources / self.iucn.output_dir

    @property
    def cites_output_dir(self) -> Path:
        return self.input_sources / self.cites.output_dir

    @property
    def eurostat_output_dir(self) -> Path:
        return self.input_sources / self.eurostat.output_dir

    @property
    def species_plus_output_dir(self) -> Path:
        return self.input_sources / self.species_plus.output_dir

    @property
    def species_plus_download_latest_url(self) -> str:
        return self.species_plus.base_url + self.species_plus.download_endpoint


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
        # Ancre le .env sur la racine du dépôt (pydantic-settings le résoudrait
        # sinon relativement au CWD).
        env_file=REPO_ROOT / ".env",
        extra="ignore",
        populate_by_name=True,
        env_ignore_empty=True,  # une variable vide (ex : .env.template copié) = absente
    )

    iucn_api_token: SecretStr | None = Field(
        default=None, validation_alias="IUCN_API_TOKEN"
    )
    iucn_max_pages: int | None = Field(default=None, validation_alias="IUCN_MAX_PAGES")
    clever_key_id: SecretStr | None = Field(
        default=None, validation_alias="CLEVER_KEY_ID"
    )
    clever_key_secret: SecretStr | None = Field(
        default=None, validation_alias="CLEVER_KEY_SECRET"
    )
    cellar_host: str | None = Field(default=None, validation_alias="CELLAR_HOST")
    cellar_region: str | None = Field(default=None, validation_alias="CELLAR_REGION")
    cellar_bucket: str | None = Field(default=None, validation_alias="CELLAR_BUCKET")
    speciesplus_token: SecretStr | None = Field(
        default=None, validation_alias="SPECIESPLUS_TOKEN"
    )


CONFIG: LoadConfig = load_config()
SETTINGS: Settings = Settings()
CELLAR_CONFIG = CellarConfig(
    endpoint_url=(
        f"https://{SETTINGS.cellar_host}"
        if SETTINGS.cellar_host
        else CONFIG.cellar.endpoint_url
    ),
    region=SETTINGS.cellar_region or CONFIG.cellar.region,
    bucket=SETTINGS.cellar_bucket or CONFIG.cellar.bucket,
    archive_max_versions=CONFIG.cellar.archive_max_versions,
)
