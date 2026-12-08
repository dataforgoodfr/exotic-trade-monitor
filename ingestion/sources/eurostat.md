# Eurostat : données collectées et utilisation

Le module `ingestion.sources.eurostat` collecte des données de commerce d’animaux vivants :
valeur des échanges, masse et, lorsque disponible, nombre d’individus.
Il couvre les importations et les exportations depuis janvier 2013.
Les derniers mois disponibles varient selon les pays.

## Choisir les bonnes données

**Pour comparer les valeurs et les masses entre pays**, utiliser le jeu commun
HS6 (`DS-059341`). Les produits y sont classés selon une nomenclature
internationale à six chiffres. Comparer les mêmes produits, périodes,
partenaires et flux : une importation ne s’interprète pas comme une exportation.
Cette base commune ne supprime pas toutes les différences de méthodes nationales.

**Pour étudier un produit plus précisément**, utiliser les données NC8 disponibles.
La NC8 ajoute deux chiffres au classement HS6. Par exemple, `010639` désigne
une catégorie plus large que le seul produit NC8 `01063980`.
Additionner uniquement les produits NC8 sélectionnés ne reconstitue donc pas
toujours la totalité de la catégorie HS6 correspondante.

**Pour compter des animaux**, une masse ou une valeur en euros ne suffit pas.
Il faut une quantité complémentaire exprimée en individus, avec l’unité `p/st`.
Cette mesure n’est disponible que pour certains produits et pays.

Les jeux se recouvrent : **ne pas additionner leurs résultats**.
Un même échange peut être présent dans plusieurs fichiers.

## Pays et produits couverts

Le script utilise quatre jeux complémentaires :

| Jeu Eurostat | Couverture et rôle |
| --- | --- |
| `DS-045409` | NC8 : pays de l’UE et Royaume-Uni historique. Source initiale, conservée. |
| `DS-059342` | NC8 complémentaire : Albanie, Bosnie-Herzégovine, Monténégro, Macédoine du Nord, Türkiye, Kosovo et Serbie sur les produits retenus. |
| `DS-059351` | NC8 complémentaire : Irlande du Nord, à partir de 2021. |
| `DS-059341` | HS6 commun : pays UE et hors UE disponibles, notamment Suisse, Norvège, Islande, Géorgie, Moldavie et Ukraine. |

Un **pays déclarant** fournit ses propres statistiques. Un **partenaire** est
le pays avec lequel il échange. Les partenaires hors UE étaient déjà présents
dans la source initiale ; l’extension ajoute des déclarants hors UE.

Pour les deux jeux accessibles par API, les déclarants sont découverts à chaque
collecte. Les agrégats déclarants « UE » et « zone euro » sont exclus.
Les partenaires géographiques regroupés restent présents : ne pas les additionner
à leurs pays membres.

Les neuf produits NC8 sélectionnés concernent les primates, cétacés et espèces
associées, reptiles, oiseaux de proie, perroquets et perruches, autres oiseaux,
insectes hors abeilles et poissons d’ornement. Les codes exacts figurent dans
`PRODUCTS` dans [constants.py](eurostat/constants.py). Le jeu HS6 utilise leurs préfixes
à six chiffres, avec les catégories potentiellement plus larges que cela implique.
Il ne s’agit donc pas de tout le commerce d’animaux vivants.

La présence d’un pays dans un jeu ne garantit pas des observations sur chaque
produit et chaque mois. Par exemple, l’extraction du 4 décembre 2026 ne retourne
aucune observation pour `LI` (Liechtenstein) ni `XM` (ancien code du Monténégro).
Le Monténégro est bien présent sous `ME`.

## Fichiers produits

Chaque jeu conserve son propre CSV et son propre modèle dbt « raw »,
c’est-à-dire sa table d’entrée avant les transformations métier.
Les CSV sont placés dans `dbt_ETM/input_sources/eurostat/last_version/`.

| Jeu | Fichier CSV | Modèle dbt |
| --- | --- | --- |
| `DS-045409` | `commerce_eurostat_mensuel.csv` | `raw_eurostat_mensuel` |
| `DS-059342` | `commerce_eurostat_enlargement_nc8.csv` | `raw_eurostat_enlargement_nc8` |
| `DS-059351` | `commerce_eurostat_irlande_nord_nc8.csv` | `raw_eurostat_irlande_nord_nc8` |
| `DS-059341` | `commerce_eurostat_hs6_mensuel.csv` | `raw_eurostat_hs6_mensuel` |

Les fichiers conservent pays déclarant, partenaire, produit, mois, sens du flux
et mesures disponibles. Les codes produits restent du texte pour garder leurs
zéros initiaux. Les fichiers issus des archives conservent aussi le type de
commerce et la procédure statistique, sans les additionner implicitement.

## Comprendre les unités

| Mesure | Unité conservée |
| --- | --- |
| `valeur_en_euros` | Euros, sans multiplication par mille. |
| `quantite_par_100kg` dans `DS-045409` | Centaines de kg de masse nette : 6,85 signifie 685 kg. |
| `quantite_en_kg` dans les trois autres jeux | Kg de masse nette. |
| `quantite_complementaire` dans les jeux NC8 | Unité indiquée par `unite_complementaire` ; `p/st` signifie individus. |

Les unités NC8 de la source initiale proviennent des référentiels officiels
`CN.txt` et `CN8-SUPPL_UNIT.txt`, selon le produit et sa date de validité.
Les archives fournissent directement leur unité. Le code officiel `PST`
est présenté sous l’alias `p/st` ; les autres unités sont conservées.

`NO_SU` signifie « sans unité complémentaire ». Cela ne signifie pas zéro animal.
Dans les archives, la quantité complémentaire est alors laissée vide.
Une unité inconnue reste également vide, sans supposer qu’il s’agit d’individus.
Les autres zéros renseignés sont conservés ; une valeur absente reste absente.

## Ce qui est implémenté

- Une seule commande collecte les quatre jeux, chacun dans son fichier.
- Les jeux `DS-045409` et `DS-059341` sont téléchargés par API, par pays et année.
- Les jeux `DS-059342` et `DS-059351` sont lus depuis leurs archives mensuelles
  officielles : leurs accès API testés renvoient 404. La bibliothèque Python
  `py7zr` permet de lire ces archives, sans commande système supplémentaire.
- Seuls les vrais codes NC8 sélectionnés sont retenus. Un code comme `010620XX`
  n’est pas transformé en `01062000`. Les classifications nationales à huit chiffres
  de Suisse, Norvège et Islande ne sont pas assimilées à la NC8.
- Les données restent séparées par source, avec un modèle raw et des tests dbt
  pour chaque fichier.

## Organisation du code

Le package [eurostat/](eurostat/) répartit la collecte par responsabilité :

| Fichier | Rôle |
| --- | --- |
| [constants.py](eurostat/constants.py) | Produits, flux, fréquence, périodes, URLs, chemins et seuils HTTP. |
| [datasets.py](eurostat/datasets.py) | Définition des quatre jeux, de leurs mesures et de leurs fichiers. |
| [http.py](eurostat/http.py) | Requêtes HTTP et délais de reprise. |
| [reference.py](eurostat/reference.py) | Déclarants disponibles, appartenance à l’UE et unités complémentaires. |
| [api.py](eurostat/api.py) | Requêtes Comext et conversion JSON-stat. |
| [bulk.py](eurostat/bulk.py) | Lecture des archives 7z et collecte mensuelle NC8. |
| [export.py](eurostat/export.py) | Archivage local et remplacement atomique des CSV. |
| [pipeline.py](eurostat/pipeline.py) | Enchaînement des jeux et orchestration des lots API. |
| [\_\_init\_\_.py](eurostat/__init__.py) | Exposition de `run()` et `OUTPUT_DIR` pour la CLI et le wrapper Cellar. |
| [\_\_main\_\_.py](eurostat/__main__.py) | Exécution avec `python -m ingestion.sources.eurostat`. |

Les paramètres d’extraction restent définis dans `constants.py` et `datasets.py`.
Le répertoire de sortie provient de `CONFIG.eurostat_output_dir`, chargé depuis
`ingestion/config.yaml`. Les autres paramètres Eurostat du YAML ne pilotent pas
encore cette collecte.

## Protection contre les échecs

Les erreurs réseau temporaires et les réponses HTTP 429, 500, 502, 503 ou 504
peuvent être retentées jusqu’à cinq tentatives. L’attente augmente entre les essais
(environ 1, 2, 4 puis 8 secondes), avec une petite variation aléatoire.
Le délai `Retry-After` demandé par Eurostat est respecté. Chaque requête utilise
un timeout de 60 secondes ; il ne s’agit pas d’une limite pour toute la collecte.

Un lot vide est signalé, sans être interprété comme un commerce nul.
Une collecte entièrement vide pour un jeu échoue. Les erreurs de lecture,
de format ou de conversion interrompent également le traitement.

Chaque nouveau CSV est entièrement écrit dans un fichier temporaire avant
remplacement. L’ancienne version est copiée dans
`dbt_ETM/input_sources/eurostat/archive/archive_<date>/`.
Un échec d’écriture, d’archivage ou de remplacement préserve le CSV précédent.

**Cette protection s’applique fichier par fichier.** Si un jeu échoue, un autre
peut déjà avoir été actualisé. Il n’y a pas de reprise au dernier lot : une relance
recommence la collecte.

Le wrapper `eurostat_with_storage.py` peut ensuite publier les CSV sur Cellar.
Il ne commence la publication qu’après réussite des quatre collectes.
L’upload distant n’est pas transactionnel et son archivage reste à implémenter.
La commande d’extraction seule ne publie rien.

## Lancer et vérifier

Depuis la racine du dépôt, collecter les quatre fichiers :

```bash
uv run ingest eurostat
```

L’exécution directe du module lance la même collecte :

```bash
uv run python -m ingestion.sources.eurostat
```

Depuis `dbt_ETM`, construire et tester les quatre raw :

```bash
uv run dbt build --select \
  raw_eurostat_mensuel raw_eurostat_hs6_mensuel \
  raw_eurostat_enlargement_nc8 raw_eurostat_irlande_nord_nc8
```

Les validations locales du 4 décembre 2026 ont réussi : quatre modèles raw,
42 tests dbt et 20 tests Python. Les tests Python couvraient notamment les reprises
HTTP, les unités, les valeurs absentes et la préservation des anciens CSV.
Ils ont été retirés de cette PR et conservés séparément, en attendant leur reprise
avec le socle pytest du dépôt ; ils ne sont donc pas exécutés par la CI de cette PR.
Ces validations historiques ne prouvent pas que chaque pays transmet tous ses échanges.

## Sources officielles

- [Métadonnées détaillées Eurostat](https://ec.europa.eu/eurostat/cache/metadata/en/ext_go_detail_sims.htm) : unités (§4), comparabilité et différences de méthodes (§15).
- [Guide de l’API Comext](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database).
- [Catalogue Easy Comext](https://ec.europa.eu/eurostat/comext/newxtweb/setupdimselection.do) : jeux et nomenclatures disponibles.
- [Archives officielles hors UE](https://ec.europa.eu/eurostat/api/dissemination/files?dir=comext/COMEXT_OTHER_DATA/NON_EU_DATASETS).
