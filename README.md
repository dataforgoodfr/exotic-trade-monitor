# DataForGood Saison 15 - Exotic Trade Monitor

## Sommaire

- [Le dépôt](#le-dépôt)
- [Mise en place](#mise-en-place)
  - [Installation](#installation)
  - [Commandes courantes (Makefile)](#commandes-courantes-makefile)
  - [Lancer les precommit-hook localement](#lancer-les-precommit-hook-localement)
- [Ingestion des données](#ingestion-des-données)
  - [Charger les données en local](#charger-les-données-en-local)
  - [Ajouter une nouvelle source](#ajouter-une-nouvelle-source)
- [Publications et GitHub Actions](#publications-et-github-actions)
  - [Configuration S3 Cellar](#configuration-s3-cellar)
  - [Sources publiées](#sources-publiées)
  - [Workflows GitHub Actions](#workflows-github-actions)
  - [Déclenchement sélectif (`--changed`, `--dry-run`)](#déclenchement-sélectif---changed---dry-run)
- [Transformation des données](#transformation-des-données)
  - [Utilisation de dbt](#utilisation-de-dbt)
  - [Tests dbt et CI local](#tests-dbt-et-ci-local)
- [Analyse de données](#analyse-de-données)
  - [Avec DuckDB UI (SQL dans le navigateur)](#avec-duckdb-ui-sql-dans-le-navigateur)
  - [Avec Jupyter](#avec-jupyter)

## Le dépôt

| Dossier      | Rôle                                                                   |
| ------------ | ---------------------------------------------------------------------- |
| `dbt_ETM/`   | Les fichiers et configuration dbt                                      |
| `notebooks/` | Les analyses de données                                                |
| `ingestion/` | Package Python pour charger les données depuis les différentes sources |

## Mise en place

### Installation

Ce projet utilise [uv](https://docs.astral.sh/uv/) pour la gestion des dépendances Python (avec un unique `pyproject.toml` à la racine et des `dependency-groups`). Il est préréquis pour l'installation de ce projet.

Une fois installé, il suffit de lancer la commande suivante pour installer la version de Python adéquate, créer un environnement virtuel et installer l'ensemble des dépendances du projet :

```bash
uv sync
# ou via Makefile :
make install
```

Il est également possible d'installer uniquement certains sous-ensembles de dépendances :

```bash
# Uniquement le package d'ingestion (ou `make install-ingestion`)
uv sync --no-default-groups

# Uniquement dbt (sans les notebooks)
uv sync --only-group dbt

# Uniquement les notebooks
uv sync --only-group notebooks
```

A l'usage, si vous utilisez VSCode, l'environnement virtuel sera automatiquement activé lorsque vous ouvrirez le projet. Sinon, il suffit de l'activer manuellement avec la commande suivante :

```bash
source .venv/bin/activate
```

Ou alors, utilisez la commande `uv run ...` (au lieu de `python ...`) pour lancer un script ou une commande Python. Par exemple :

```bash
uv run ingest
# ou via Makefile :
make ingest
```

### Commandes courantes (Makefile)

Un `Makefile` à la racine regroupe des raccourcis pour les tâches courantes (`make install`, `make ingest`, `make dbt-run`, `make dbt-build`, `make lint`, etc.). Lancez `make` ou `make help` pour afficher la liste complète des cibles disponibles.

### Lancer les precommit-hook localement

[Installer les precommit](https://pre-commit.com/)

Assurez-vous que le code satisfait tous les pre-commit avant de créer votre pull request :

```bash
uv run pre-commit run --all-files
# ou via Makefile :
make lint
```

Ou si vous voulez tester que les fichiers qui ont été modifiés sur votre branche par rapport à main

```bash
uv run pre-commit run --from-ref origin/main --to-ref HEAD
```

## Ingestion des données

Le dossier dbt_ETM/input_sources contient les fichiers de données brutes téléchargées d'internet
On a un dossier par source.

Et dans chaque dossier :

- un dossier last_version avec les données les plus à jours
- et un dossier archive avec les données précédement chargées (à voir combien de version on souhaite conserver)

### Charger les données en local

Pour charger toutes les sources locales, exécutez la commande suivante dans votre terminal :

```bash
uv run ingest
# ou via Makefile :
make ingest
```

Les paramètres des sources (URLs, tuning) sont centralisés dans `ingestion/config.yaml`.
Les secrets et variables d'extraction (ex : `IUCN_API_TOKEN`) se mettent dans un fichier `.env` à la racine, en copiant `.env.template`.
Le script IUCN le lit automatiquement.

Vous pouvez aussi ne charger qu'une ou plusieurs sources spécifiques :

```bash
uv run ingest eurostat
uv run ingest species_plus
# ou via Makefile :
make ingest SOURCES=eurostat
```

`uv run ingest eurostat` écrit les CSV localement.

Pour Eurostat, voir la [documentation de la collecte](ingestion/sources/eurostat/README.md) : jeux disponibles, paramètres, unités et fichiers produits.

### Ajouter une nouvelle source

Pour ajouter une nouvelle source de données (aucune modification des workflows GitHub Actions n'est nécessaire) :

1. **Créer le module** `ingestion/sources/<ma_source>.py` avec une fonction `run() -> None` qui écrit les fichiers téléchargés dans `INPUT_SOURCES_DIR / "<ma_source>" / "last_version"` (importé depuis `ingestion`) :

   ```python
   from ingestion import INPUT_SOURCES_DIR

   OUTPUT_DIR = INPUT_SOURCES_DIR / "<ma_source>" / "last_version"


   def run() -> None:
       OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
       # Téléchargement et export des données dans OUTPUT_DIR
   ```

2. **Enregistrer la source** dans `ingestion/sources/__init__.py` :
   - Ajoutez-la à `DEFAULT_SOURCES` pour une source locale exécutée par `uv run ingest`.
   - Ajoutez-la à `PUBLISHED_SOURCES` si elle publie sur Cellar et doit être déclenchée par la CI (`--published-only`).
   - `SOURCES` combine automatiquement `DEFAULT_SOURCES` et `PUBLISHED_SOURCES` :

   ```python
   from ingestion.sources import cites_with_storage, eurostat, <ma_source>

   DEFAULT_SOURCES: dict[str, Callable[[], None]] = {
       "eurostat": eurostat.run,
       "<ma_source>": <ma_source>.run,
   }

   PUBLISHED_SOURCES: dict[str, Callable[[], None]] = {
       "cites_with_storage": cites_with_storage.run,
   }

   SOURCES: dict[str, Callable[[], None]] = {
       **DEFAULT_SOURCES,
       **PUBLISHED_SOURCES,
   }
   ```

   Elle sera automatiquement prise en compte par `uv run ingest`, `make ingest` et le pipeline CI (si enregistrée dans `PUBLISHED_SOURCES`).

3. **Ajouter d'éventuelles dépendances Python** (`pyproject.toml`) :

   ```bash
   uv add <paquet>
   ```

4. **Tester localement** :

   ```bash
   uv run ingest <ma_source>
   # ou :
   make ingest SOURCES=<ma_source>
   ```

## Publications et GitHub Actions

L'ingestion publie CITES, Eurostat et IUCN sur Cellar. dbt lit CITES, Eurostat et IUCN
depuis ce stockage ; Species+ reste lu depuis ses CSV locaux.

### Configuration S3 Cellar

1. Copiez `.env.template` vers `.env` à la racine du projet.
2. Ajoutez-y les clés du stockage visé : `CLEVER_KEY_ID` et `CLEVER_KEY_SECRET` (les clés du projet sont disponibles sur le **VaultWarden** via l'[Atoll D4G](https://home.dataforgood.fr/)).
3. Pour un autre environnement, adaptez les paramètres suivants :

   | Variable        | Valeur par défaut                     | Utilisation                                                                   |
   | --------------- | ------------------------------------- | ----------------------------------------------------------------------------- |
   | `CELLAR_HOST`   | `cellar-c2.services.clever-cloud.com` | Nom d'hôte sans `https://` ni chemin                                          |
   | `CELLAR_REGION` | `par`                                 | Région S3                                                                     |
   | `CELLAR_BUCKET` | `extract`                             | Bucket des sources, utilisé en écriture par l'ingestion et en lecture par dbt |

   Par exemple, pour le stockage de test : `CELLAR_BUCKET=etm-test`, avec les clés de ce stockage.

Les variables de l'environnement ont priorité sur `.env`. Sans surcharge, l'ingestion
conserve les valeurs de `ingestion/config.yaml` et dbt utilise les valeurs par défaut
ci-dessus. Ces trois paramètres peuvent être omis ou laissés vides. Les clés restent obligatoires.

**TODO :** Quand la staging sera prête, revoir les valeurs Cellar par défaut,
actuellement celles de la production, et définir explicitement les destinations
de chaque environnement.

En CI, les variables peuvent être injectées directement, sans fichier `.env`.
Le bucket de publication de la base DuckDB (`duckdb` dans la CI actuelle) est distinct
du bucket des sources ; `CELLAR_BUCKET` ne modifie pas cette destination.

⚠️ **Sécurité :** Ne jamais ajouter le fichier `.env` au suivi Git.

Pour bien recharger les (nouvelles) variables du `.env`, lancer les commandes suivantes depuis la racine du dépôt :

```bash
set -a
source .env
set +a
```

### Sources publiées

Les sources de `PUBLISHED_SOURCES` collectent les données puis les publient sur Cellar :

| Source   | Commande                              | Fichiers publiés                                     |
| -------- | ------------------------------------- | ---------------------------------------------------- |
| CITES    | `uv run ingest cites_with_storage`    | `cites/last_version/` et `cites/metadata.json`       |
| Eurostat | `uv run ingest eurostat_with_storage` | `eurostat/last_version/` et `eurostat/metadata.json` |
| IUCN     | `uv run ingest iucn`                  | `iucn/last_version/` et `iucn/metadata.json`         |

Une erreur de collecte empêche la publication ; une erreur d'envoi des fichiers
arrête la commande avant la mise à jour des métadonnées.

### Workflows GitHub Actions

| Workflow                                    | Déclencheurs                                                           | Rôle                                                                     |
| ------------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| `extract_pipeline` (`pipeline_extract.yml`) | PR et push sur `main` modifiant `ingestion/**`, ou `workflow_dispatch` | Lance `pytest`, puis publie les sources impactées sur Cellar             |
| `dbt_pipeline` (`pipeline_dbt.yaml`)        | PR et push sur `main` modifiant `dbt_ETM/**`                           | SQLFluff, `dbt run`/`test`/`docs`, puis envoi de `dev.duckdb` sur Cellar |
| `pre-commit` (`pre-commit.yaml`)            | Toute PR, et push sur `main`                                           | Vérifie les pre-commit hooks                                             |

**`extract_pipeline`** exécute les publications CITES, Eurostat puis IUCN :

| Événement                 | Tests (`pytest`) | Exécution de `ingest`                                                             | Secrets requis                                         |
| ------------------------- | ---------------- | --------------------------------------------------------------------------------- | ------------------------------------------------------ |
| `pull_request` sur `main` | Oui              | `--published-only --changed --dry-run` (vérification uniquement, aucun appel API) | Aucun                                                  |
| `push` sur `main`         | Oui              | `--published-only --changed` (uniquement les sources publiées impactées)          | `CELLAR_KEY_ID`, `CELLAR_KEY_SECRET`, `IUCN_API_TOKEN` |
| `workflow_dispatch`       | Oui              | Rafraîchissement complet de toutes les sources de `PUBLISHED_SOURCES`             | `CELLAR_KEY_ID`, `CELLAR_KEY_SECRET`, `IUCN_API_TOKEN` |

Un `push` sur `main` ne relance que les sources dont le code a changé. Pour rafraîchir
les données sans modification de code, lancez le workflow manuellement depuis l'onglet **Actions**
(`workflow_dispatch`). En local, `uv run ingest --published-only` rejoue toutes les sources publiées.

**`dbt_pipeline`** charge les entrées Species+ avant d'exécuter dbt, puis publie la base
`dev.duckdb` dans le bucket `duckdb` (distinct du bucket des sources).

### Déclenchement sélectif (`--changed`, `--dry-run`)

L'option `--changed` détecte automatiquement la base Git (`origin/HEAD` ou `origin/main` en local, événement GitHub en CI) et ne sélectionne que les sources dont le graphe d'imports statiques dans `ingestion/` est impacté :

```bash
# Exécuter uniquement les sources locales impactées par vos changements Git
uv run ingest --changed
# ou via Makefile :
make ingest-changed

# Simuler la sélection CI (sources publiées uniquement, sans exécuter les pipelines)
uv run ingest --published-only --changed --dry-run

# Lancer les tests unitaires Python
make test
```

> **Limite de l'analyse statique :** les modifications de fichiers non-Python (ex. `ingestion/config.yaml`, `pyproject.toml`, `uv.lock`) ne sont pas dans le graphe d'imports AST. Pour relancer toutes les sources publiées après ce type de changement, déclenchez le workflow manuellement via `workflow_dispatch`.

## Transformation des données

### Référentiel géographique

Les deux fichiers CSV du référentiel sont conservés dans le stockage Cellar,
bucket `extract`, dossier `depot_manuel/ref_country` :

- `referentiel_pays_europe.csv` : les 48 pays et leurs codes principaux ;
- `correspondances_codes_geo.csv` : les alias, territoires, valeurs inconnues et agrégats.

Pour ajouter ou corriger un pays, modifier `referentiel_pays_europe.csv`. Pour
ajouter un code propre à une source, modifier `correspondances_codes_geo.csv` en
indiquant la source, le code ou libellé d'origine, le code de référence éventuel
et le statut européen. Garder les deux noms de fichiers et leurs en-têtes.

Pour les modifier depuis un poste configuré avec les identifiants Cellar dans
`.env`, télécharger les fichiers, les éditer localement, puis les renvoyer au
même emplacement :

```bash
set -a
source .env
set +a
export AWS_ACCESS_KEY_ID="$CLEVER_KEY_ID"
export AWS_SECRET_ACCESS_KEY="$CLEVER_KEY_SECRET"
export AWS_DEFAULT_REGION=par

mkdir -p dbt_ETM/input_sources/depot_manuel/ref_country
aws s3 cp s3://extract/depot_manuel/ref_country/referentiel_pays_europe.csv \
  dbt_ETM/input_sources/depot_manuel/ref_country/referentiel_pays_europe.csv \
  --endpoint-url https://cellar-c2.services.clever-cloud.com
aws s3 cp s3://extract/depot_manuel/ref_country/correspondances_codes_geo.csv \
  dbt_ETM/input_sources/depot_manuel/ref_country/correspondances_codes_geo.csv \
  --endpoint-url https://cellar-c2.services.clever-cloud.com

# Après avoir modifié le ou les fichiers :
aws s3 cp dbt_ETM/input_sources/depot_manuel/ref_country/referentiel_pays_europe.csv \
  s3://extract/depot_manuel/ref_country/referentiel_pays_europe.csv \
  --endpoint-url https://cellar-c2.services.clever-cloud.com
aws s3 cp dbt_ETM/input_sources/depot_manuel/ref_country/correspondances_codes_geo.csv \
  s3://extract/depot_manuel/ref_country/correspondances_codes_geo.csv \
  --endpoint-url https://cellar-c2.services.clever-cloud.com
```

Les modèles `raw_referentiel_pays_europe` et `raw_correspondances_codes_geo`
lisent et testent ces fichiers. `int_pays_codes` rassemble leurs correspondances.
Les modèles `int_cites_echanges` et `int_eurostat_echanges_*_pays` exposent les
codes canoniques et le statut européen pour les analystes, sans modifier les
données brutes. Les tests dbt vérifient le nombre de pays et la couverture des
codes CITES et Eurostat observés. Pour reconstruire la base :

```bash
cd dbt_ETM
uv run dbt build
```

Pour travailler avec une copie locale des CSV, les placer dans
`dbt_ETM/input_sources/depot_manuel/ref_country/`, puis lancer dbt avec
`--vars '{"ref_country_input_path":"input_sources/depot_manuel/ref_country"}'`.

### Utilisation de dbt

Il faut toujours être dans le dossier `dbt_ETM` pour lancer les commandes `dbt` directement (ou utiliser `make dbt-*` depuis la racine).

Pour executer tous les modèles dbt:

```bash
uv run dbt run
# ou depuis la racine via Makefile :
make dbt-run
```

Pour executer un model dbt précis:

```bash
uv run dbt run -s mon_model
```

### Tests dbt et CI local

Avant de pousser vos modifications, vous pouvez simuler les étapes de la CI en local.

En pré requis:

1. Avoir commité les modifiations sur git (pas forcement push)
2. Etre dans le dossier dbt_ETM
3. Avoir fait la commande `uv run dbt build` en local (ou `make dbt-build`)
4. Avoir fait la commande `uv run dbt docs generate` en local (ou `make dbt-docs`)

```bash
uv run pre-commit run --hook-stage manual  --all-files
# ou via Makefile :
make dbt-check
```

## Analyse de données

### Avec DuckDB UI (SQL dans le navigateur)

DuckDB UI permet d'explorer les tables et d'exécuter des requêtes SQL sur la base
locale produite par dbt. Le Makefile lance la CLI DuckDB via `uvx`, dans un
environnement séparé de celui utilisé par dbt et les notebooks.

Prérequis : avoir `make` et `uv`, avoir téléchargé les données sources
(cf. « Ingestion des données »), puis avoir exécuté `uv run dbt deps` et
`uv run dbt build` depuis `dbt_ETM`.

Depuis la racine du dépôt :

```bash
make duckdb-ui
```

Le navigateur s'ouvre sur <http://localhost:4213>. Gardez le terminal ouvert
pendant l'analyse. Tapez `.exit` dans la CLI pour arrêter le serveur.

La base `dbt_ETM/dev.duckdb` est attachée sous le nom `etm`, en **lecture seule**.
Dans un notebook SQL de l'interface, essayez :

```sql
SELECT * FROM etm.main_raw.raw_cites LIMIT 100;
```

La CLI et l'extension `ui` sont téléchargées au premier lancement. L'interface
charge aussi ses fichiers depuis `ui.duckdb.org` : prévoyez un accès Internet. Les requêtes
s'exécutent localement. Voir la [documentation DuckDB UI](https://duckdb.org/docs/stable/core_extensions/ui).

Fermez DuckDB UI avant de relancer dbt : la connexion de lecture peut empêcher
l'ouverture de la base en écriture. En cas de verrouillage au lancement, fermez
les autres connexions à la base (notebook, extension VS Code ou dbt).

### Avec Jupyter

Les analyses se font via Jupyter Notebook dans le dossier notebooks :

```bash
uv run jupyter notebook
# ou via Makefile :
make jupyter
```

**Attention, en pré requis pour lire les données dans la base de données** :

1. Avoir téléchargé en local les fichiers à ingérer (cf partie "Ingestion des données")
2. Avoir fait la commande `uv run dbt run` en local dans le dossier dbt_ETM (ou `make dbt-run`)

Ou avec les notebooks marino

voir documentation :

- <https://duckdb.org/docs/2.0/guides/python/marimo>
- <https://docs.marimo.io/>

Pour le tutorial marino:

```bash
uv run marimo tutorial intro
```

Pour créer un nouveau notebook

```bash
uv run marimo edit
# ou via Makefile :
make marimo
```

Pour éditer un notebook

```bash
uv run marimo edit exemple_duckdb.py
```
