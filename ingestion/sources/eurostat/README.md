# Eurostat : données collectées et utilisation

Le module `ingestion.sources.eurostat` collecte des données de commerce d’animaux
vivants et d’œufs fécondés pour incubation : valeur des échanges, masse et,
lorsque disponible, quantité complémentaire dans l’unité du produit.
Il couvre les importations et les exportations depuis janvier 2013.
Les derniers mois disponibles varient selon les pays.

## Choisir les bonnes données

**Pour comparer les valeurs et les masses entre pays**, utiliser le jeu commun
HS6 (`DS-059341`). Les produits y sont classés selon une nomenclature
internationale à six chiffres. Comparer les mêmes produits, périodes,
partenaires et flux : une importation ne s’interprète pas comme une exportation.
Cette base commune ne supprime pas toutes les différences de méthodes nationales.
Elle n’applique pas non plus toutes les exclusions définies au niveau NC8 :
les HS6 `010614` et `040719` incluent des produits exclus du périmètre d’analyse
(voir les limites ci-dessous).

**Pour étudier un produit plus précisément**, utiliser les données NC8 disponibles.
La NC8 ajoute deux chiffres au classement HS6. Par exemple, `01061490` exclut
les lapins domestiques, alors que le HS6 `010614` les inclut.
Les produits NC8 sélectionnés ne couvrent donc pas toujours toute la catégorie HS6.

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

La présence d’un pays dans un jeu ne garantit pas des observations sur chaque
produit et chaque mois. Par exemple, l’extraction du 4 décembre 2026 ne retourne
aucune observation pour `LI` (Liechtenstein) ni `XM` (ancien code du Monténégro).
Le Monténégro est bien présent sous `ME`.

### Sélection des produits NC8

Les treize produits NC8 sélectionnés concernent les primates, cétacés et espèces
associées, reptiles, oiseaux de proie, perroquets et perruches, autres oiseaux,
insectes hors abeilles, poissons d’ornement, lapins non domestiques et lièvres,
pigeons, autres animaux vivants et œufs fécondés pour incubation hors basse-cour.
Les codes exacts figurent dans `eurostat.products` dans
[config.yaml](../../config.yaml). Le jeu HS6 utilise leurs préfixes
à six chiffres, avec les catégories potentiellement plus larges que cela implique.
Il ne s’agit donc pas de tout le commerce d’animaux vivants.

La sélection suit la [revue des codes validée par l’équipe métier](https://outline.services.dataforgood.fr/doc/eurostat-7ZXnKab6nt).
Les primates, mammifères marins, pigeons, autres animaux vivants et œufs doivent
être analysés à part ; les oiseaux de proie aussi, si possible. Les catégories
« autres oiseaux » et « insectes hors abeilles » restent à explorer.
Ces distinctions concernent l’analyse ; la collecte conserve les codes produits.
Les crustacés (`0306`) restent à explorer avant de choisir les codes NC8 à collecter,
car certaines catégories mélangent vivant et frais. Les coraux, mollusques et
autres invertébrés aquatiques (`0307`, `0308`) sont exclus de cette sélection,
ainsi que les poissons hors ornement et les catégories terrestres écartées dans
la revue, notamment les autres mammifères incluant chiens et chats (`01061900`).

### Limites du périmètre HS6

Les 13 codes NC8 configurés produisent 12 préfixes HS6 distincts. La vérification
du [référentiel officiel NC d’Eurostat](https://ec.europa.eu/eurostat/api/dissemination/files?file=comext/COMEXT_METADATA/CLASSIFICATIONS_AND_RELATIONS/CLASSIFICATIONS/ENGLISH/CN.txt),
effectuée le 9 décembre 2026 sur les codes numériques valides entre 2013 et 2026,
identifie **deux HS6 incluant des produits exclus par l’équipe métier** :

| HS6 collecté | NC8 retenu | NC8 supplémentaires inclus en HS6, exclus de l’analyse |
| --- | --- | --- |
| `010614` — lapins et lièvres vivants | `01061490` — hors lapins domestiques | `01061410` — lapins domestiques. |
| `040719` — autres œufs fécondés d’oiseaux pour incubation | `04071990` — hors basse-cour | `04071911` — dindes ou oies domestiques ; `04071919` — autres volailles, hors dindes, oies et poules. |

Ces produits sont inclus dans la définition des agrégats HS6 ; cela ne prouve
pas qu’ils représentent une part non nulle des échanges de chaque pays et mois.
Le fichier HS6 ne permet pas de les isoler ni de les soustraire. Les valeurs et
masses de ces deux catégories ne doivent donc pas être présentées comme celles
des seuls animaux sauvages exotiques ou des seuls œufs hors basse-cour.
Pour appliquer strictement les exclusions, utiliser les NC8 disponibles ; pour
une comparaison incluant les pays disponibles uniquement en HS6, présenter ces
deux catégories séparément et signaler leur périmètre élargi.

Les dix autres HS6 ne contiennent aucun code NC8 numérique supplémentaire hors
de la sélection sur cette période. Cela ne garantit pas des marchés homogènes :
les catégories retenues peuvent déjà mélanger espèces ou usages en NC8.
Le HS6 `010639` fusionne les deux codes retenus `01063910` et `01063980` :
aucun produit exclu n’est ajouté, mais l’analyse séparée des pigeons demandée
par l’équipe métier devient impossible dans ce jeu.

Cette vérification exclut les codes spéciaux terminés par `XX` du décompte des
sous-catégories NC8 numériques. Des écarts entre jeux restent possibles du fait
des traitements statistiques, de la confidentialité et des données non ventilées.
Elle porte sur les définitions et dates de validité du référentiel, sans mesurer
les montants correspondant aux produits exclus.

## Fichiers produits

Chaque jeu produit son propre CSV. Les modèles dbt « raw », c’est-à-dire les
tables d’entrée avant les transformations métier, sont fournis séparément par
la [PR #68](https://github.com/dataforgoodfr/exotic-trade-monitor/pull/68).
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
Ce traitement utilise le nom de colonne défini dans `measures`. Si cette mesure
n’est pas sélectionnée, aucune colonne de quantité complémentaire n’est ajoutée.
Une unité inconnue reste également vide, sans supposer qu’il s’agit d’individus.
Les autres zéros renseignés sont conservés ; une valeur absente reste absente.

## Ce qui est implémenté

- Une seule commande collecte les quatre jeux, chacun dans son fichier.
- Les jeux `DS-045409` et `DS-059341` sont téléchargés par API, par pays et année.
- Les jeux `DS-059342` et `DS-059351` sont lus depuis leurs archives mensuelles
  officielles : leurs accès API testés renvoient 404. La bibliothèque Python
  `py7zr` permet de lire ces archives, sans commande système supplémentaire.
- Dans les jeux NC8, seuls les codes numériques sélectionnés sont retenus.
  Un code comme `010620XX`
  n’est pas transformé en `01062000`. Les classifications nationales à huit chiffres
  de Suisse, Norvège et Islande ne sont pas assimilées à la NC8.
- Les données restent séparées par jeu ; les modèles et tests dbt associés sont
  décrits dans la section « Fichiers produits ».

## Organisation du code

Le package `ingestion.sources.eurostat` répartit la collecte par responsabilité :

| Fichier | Rôle |
| --- | --- |
| [constants.py](constants.py) | Calcul des périodes et référentiel des adhésions à l’UE. |
| [http.py](http.py) | Requêtes HTTP et délais de reprise. |
| [reference.py](reference.py) | Préfixes produits, déclarants disponibles, appartenance à l’UE et unités complémentaires. |
| [api.py](api.py) | Requêtes Comext et conversion JSON-stat. |
| [bulk.py](bulk.py) | Lecture des archives 7z et collecte mensuelle NC8. |
| [export.py](export.py) | Archivage local et remplacement atomique des CSV. |
| [pipeline.py](pipeline.py) | Enchaînement des jeux et orchestration des lots API. |
| [\_\_init\_\_.py](__init__.py) | Exposition de `run()` pour la CLI et le wrapper Cellar. |
| [\_\_main\_\_.py](__main__.py) | Exécution avec `python -m ingestion.sources.eurostat`. |

Les jeux utilisent directement `EurostatDatasetConfig` dans
[config.py](../../config.py). La fonction `products_for(products, product_digits)`
dans [reference.py](reference.py) déduit leurs préfixes produits et les déduplique
en conservant leur ordre. Elle est utilisée par les collectes API et archives,
sans recopier la configuration dans une seconde représentation.

## Paramétrer l’extraction

La section `eurostat` de [config.yaml](../../config.yaml) pilote la collecte.
Elle est chargée au démarrage de chaque commande, avec le typage Pydantic existant.

| Paramètre | Utilisation |
| --- | --- |
| `products` | Codes NC8 complets, entre guillemets pour conserver leurs zéros initiaux. |
| `flows` | `"1"` pour les importations, `"2"` pour les exportations. |
| `freq`, `start_year` | Fréquence mensuelle `M` et année de départ incluse ; collecte jusqu’au mois courant. |
| `output_dir` | Répertoire des CSV, relatif à `input_sources`. |
| `timeout_seconds`, `max_attempts`, `retryable_statuses` | Timeout par requête, nombre maximal de tentatives et statuts HTTP à retenter. |
| `api_root`, `files_url`, `reference_url`, `bulk_root` | Accès aux données, aux archives et aux référentiels officiels. |
| `datasets` | Jeux à collecter, dans l’ordre de leur déclaration. |

Chaque entrée de `datasets` définit le code du jeu, le nombre de chiffres des
produits (`product_digits`), les indicateurs et noms de colonnes (`measures`),
ainsi que le nom du CSV (`filename`). Pour le HS6, les préfixes à six chiffres
sont déduits des produits NC8 puis dédupliqués. `supplementary_units` active
le chargement des unités officielles pour le jeu NC8 initial.
`bulk_directory` et `bulk_prefix` identifient les archives mensuelles des jeux
complémentaires ; leur présence sélectionne la collecte par archives.

La configuration refuse une liste de jeux vide et des noms de fichiers identiques
entre jeux, avant toute collecte ou publication. Conserver l’entrée `cn8`, utilisée
comme jeu API par défaut. Modifier `products` met à jour les filtres des trois
jeux NC8 et les préfixes du jeu HS6. Une nouvelle collecte est nécessaire pour
que les CSV existants reflètent ce changement.
Les dates d’adhésion à l’UE restent un référentiel dans `constants.py`, indépendant
des paramètres d’extraction.
Modifier les indicateurs, noms de colonnes ou fichiers nécessite également
d’adapter les sources et modèles dbt correspondants.

## Protection contre les échecs

Avec la configuration fournie, les erreurs réseau temporaires et les réponses
HTTP 429, 500, 502, 503 ou 504 peuvent être retentées jusqu’à cinq tentatives.
L’attente augmente entre les essais
(environ 1, 2, 4 puis 8 secondes), avec une petite variation aléatoire.
Le délai `Retry-After` demandé par Eurostat est respecté. Le timeout configuré
est de 60 secondes par requête ; il ne limite pas la durée totale de la collecte.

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

Après intégration des modèles de la PR #68, depuis `dbt_ETM`, construire et tester
les quatre raw à partir des CSV collectés :

```bash
uv run dbt build --select \
  raw_eurostat_mensuel raw_eurostat_hs6_mensuel \
  raw_eurostat_enlargement_nc8 raw_eurostat_irlande_nord_nc8
```

## Sources officielles

- [Métadonnées détaillées Eurostat](https://ec.europa.eu/eurostat/cache/metadata/en/ext_go_detail_sims.htm) : unités (§4), comparabilité et différences de méthodes (§15).
- [Guide de l’API Comext](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database).
- [Catalogue Easy Comext](https://ec.europa.eu/eurostat/comext/newxtweb/setupdimselection.do) : jeux et nomenclatures disponibles.
- [Archives officielles hors UE](https://ec.europa.eu/eurostat/api/dissemination/files?dir=comext/COMEXT_OTHER_DATA/NON_EU_DATASETS).
