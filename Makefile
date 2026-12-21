.DEFAULT_GOAL := help
.PHONY: help install install-ingestion test ingest ingest-changed dbt-deps dbt-run dbt-test dbt-build dbt-docs dbt-check lint jupyter marimo duckdb-ui download-inputs

SOURCES ?=
PUBLISH ?=

help: ## Show available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies locally
	uv sync

install-ingestion: ## Install only ingestion package dependencies
	uv sync --no-default-groups

test: ## Run Python unit tests
	uv run pytest

ingest: ## Run data ingestion (all sources, or e.g. make ingest SOURCES=cites PUBLISH=1)
	uv run ingest $(if $(filter-out 0 false no,$(PUBLISH)),--publish) $(SOURCES)

ingest-changed: ## Run only local ingestion sources affected by git changes
	uv run ingest --changed

download-inputs: ## Download source data files from Cellar into dbt_ETM/input_sources
	uv run download-inputs

dbt-deps: ## Install dbt packages
	cd dbt_ETM && uv run dbt deps

dbt-run: ## Run dbt models
	cd dbt_ETM && uv run dbt run

dbt-test: ## Run dbt tests
	cd dbt_ETM && uv run dbt test

dbt-build: ## Build and test all dbt models
	cd dbt_ETM && uv run dbt build

dbt-docs: ## Generate dbt documentation
	cd dbt_ETM && uv run dbt docs generate

dbt-check: ## Run manual dbt-checkpoint pre-commit hooks
	uv run pre-commit run --hook-stage manual --all-files

lint: ## Run pre-commit linters on all files
	uv run pre-commit run --all-files

jupyter: ## Launch Jupyter Notebook
	uv run jupyter notebook

marimo: ## Launch Marimo notebook editor
	uv run marimo edit

DUCKDB_CLI_VERSION ?= 1.5.6

duckdb-ui: ## Launch DuckDB UI with local database
	@test -f dbt_ETM/dev.duckdb || { echo 'Base introuvable. Après avoir téléchargé les données sources, lancez « uv run dbt build » depuis dbt_ETM.' >&2; exit 1; }
	uvx --from "duckdb-cli==$(DUCKDB_CLI_VERSION)" duckdb -bail \
		-cmd "ATTACH 'dbt_ETM/dev.duckdb' AS etm (READ_ONLY)" -ui
