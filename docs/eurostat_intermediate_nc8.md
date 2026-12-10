# Modèle intermédiaire Eurostat NC8

## Objectif et sources

`int_eurostat_echanges_nc8` réunit les trois sources NC8 dans une vue, sans
filtrage, agrégation ni suppression des déclarations miroir. Les raw conservent leurs colonnes et leurs données ; seuls les noms des trois
modèles NC8 sont harmonisés. Le HS6 est préparé dans un
[modèle séparé](eurostat_intermediate_hs6.md) et ne doit pas être additionné au NC8.

| `source_dataset` | Raw | Lignes dans la validation locale du 10 décembre 2026 |
| --- | --- | ---: |
| `DS-045409` | `raw_eurostat_nc8_mensuel` | 446 804 |
| `DS-059342` | `raw_eurostat_nc8_elargissement_mensuel` | 6 622 |
| `DS-059351` | `raw_eurostat_nc8_irlande_nord_mensuel` | 269 |
| Total NC8 | `UNION ALL` des trois sources | 453 695 |

Le modèle SQL et son YAML se trouvent dans `dbt_ETM/models/intermediate/`.
La vue locale est `dev.main_intermediaire.int_eurostat_echanges_nc8`.

## Grain et règles de réunion

Une ligne est identifiée par **source × déclarant × identifiant partenaire ×
produit NC8 × mois × flux × type de commerce × procédure statistique**.

`partenaire_identifiant` reprend le code des archives, ou le libellé de la source
API. Il sert à identifier les lignes au sein d’une source ; il ne constitue pas un
code pays harmonisé pour des jointures entre sources.

Les colonnes `trade_type` et `stat_procedure` sont conservées depuis les archives.
Elles valent `NULL` pour DS-045409, qui ne les fournit pas dans ce raw. Une valeur
absente ne signifie pas « toutes procédures » ni un type de commerce particulier.
Ne pas sommer les variantes sans avoir vérifié leur sens statistique.

Les trois sources n’ont aucun déclarant commun dans l’extraction examinée. Le
modèle conserve néanmoins `source_dataset` et ne choisit pas silencieusement une
source prioritaire. Un test bloque le build si plusieurs sources couvrent la même
combinaison déclarant/produit/mois/flux. Ce contrôle est volontairement conservateur :
un échec demande d’examiner les partenaires, les procédures et les priorités avant
une somme entre sources ; il ne démontre pas à lui seul un doublon exact.

## Harmonisation sans inventer les informations manquantes

| Champ | DS-045409, API NC8 | DS-059342 et DS-059351, archives |
| --- | --- | --- |
| Déclarant | Code et libellé | Code ; libellé `NULL` |
| Partenaire | Libellé ; code `NULL` | Code ; libellé `NULL` |
| Produit | Code et libellé | Code ; libellé `NULL` |
| Masse en kg | Centaines de kg × 100, arrondi au kg | Kg d’origine, sans arrondi |
| Quantité complémentaire | Quantité et unité conservées | Quantité et unité conservées |
| Appartenance UE | `pays_dans_ue` renommé | `NULL` : champ absent du raw |
| Mise à jour API | `api_updated` conservé | `NULL` : pas de date API |
| Type de commerce et procédure | `NULL` | Valeurs d’origine conservées |

Aucune correspondance code/libellé n’est déduite des noms. Les rôles en libellés
restent donc `NULL` dans les archives, tandis que leurs codes sont disponibles.
`declarant_dans_ue IS NULL` signifie information non fournie, pas « hors UE ».
Un filtre sur ce booléen exclurait les archives : leur rattachement futur nécessite
une décision explicite et ne doit pas être supposé ici.

## Schéma de sortie

| Colonne | Type | Définition |
| --- | --- | --- |
| `source_dataset` | VARCHAR | Jeu Eurostat d’origine ; les sources sont conservées sans déduplication implicite. |
| `declarant_code` | VARCHAR | Code du pays déclarant fourni par Eurostat. |
| `declarant` | VARCHAR | Libellé du déclarant ; NULL lorsque seule sa codification est fournie. |
| `partenaire_code` | VARCHAR | Code partenaire des archives ; NULL dans le jeu API, sans correspondance déduite des noms. |
| `partenaire` | VARCHAR | Libellé partenaire du jeu API ; NULL dans les archives. Peut désigner un agrégat. |
| `partenaire_identifiant` | VARCHAR | Code partenaire pour les archives, sinon libellé API. Identifiant utilisé avec source_dataset, sans harmonisation entre sources. |
| `product_code` | VARCHAR | Code produit en texte avec ses zéros initiaux. |
| `product` | VARCHAR | Libellé du produit ; NULL lorsque la source fournit uniquement le code. |
| `flow_code` | VARCHAR | Sens de la déclaration : 1 = importation, 2 = exportation. |
| `mois` | DATE | Premier jour du mois observé ; NULL si la conversion de time_period échoue. |
| `pays_importateur` | VARCHAR | Libellé du déclarant pour une importation, du partenaire pour une exportation ; peut être NULL ou un agrégat. |
| `pays_exportateur` | VARCHAR | Libellé du partenaire pour une importation, du déclarant pour une exportation ; peut être NULL ou un agrégat. |
| `pays_importateur_code` | VARCHAR | Code connu de l’importateur selon le flux. Peut aussi être renseigné pour une exportation miroir dans les archives. |
| `pays_exportateur_code` | VARCHAR | Code connu de l’exportateur selon le flux. Peut désigner une catégorie partenaire spéciale. |
| `valeur_en_euros` | DOUBLE | Valeur en euros, sans conversion ni remplacement des valeurs absentes. |
| `quantite_par_100kg` | DOUBLE | Masse d’origine de DS-045409 en centaines de kg ; NULL pour les archives qui fournissent directement des kg. |
| `quantite_en_kg` | DOUBLE | Masse en kg. DS-045409 : multiplication par 100 et arrondi au kg ; archives et HS6 : kg conservés sans arrondi. |
| `quantite_en_unites` | DOUBLE | Quantité complémentaire lorsque l’unité vaut p/st ; NULL sinon. Peut compter des œufs, pas uniquement des animaux. |
| `quantite_complementaire` | DOUBLE | Quantité complémentaire d’origine, à interpréter avec son unité ; NULL ne signifie pas zéro. |
| `unite_complementaire` | VARCHAR | Unité d’origine ; p/st = unités comptées, NO_SU = sans unité complémentaire. |
| `niveau_partenaire` | VARCHAR | Niveau à choisir avant toute somme ; non_classe déclenche le test des catégories autorisées. |
| `annee` | BIGINT | Année extraite du mois observé. |
| `declarant_dans_ue` | BOOLEAN | Appartenance UE reprise de pays_dans_ue pour les jeux API ; NULL dans les archives qui ne fournissent pas ce champ. |
| `trade_type` | VARCHAR | Type de commerce des archives, conservé sans agrégation ; NULL pour le jeu API. |
| `stat_procedure` | VARCHAR | Procédure statistique des archives, conservée sans agrégation ; NULL pour le jeu API. |
| `api_updated` | TIMESTAMP WITH TIME ZONE | Mise à jour annoncée par l’API ; NULL dans les archives. |
| `extracted_at` | TIMESTAMP | Date et heure de collecte, conservées depuis le raw. |

## Sens des échanges et déclarations miroir

| Flux | Importateur | Exportateur |
| --- | --- | --- |
| `1`, importation | Déclarant | Partenaire |
| `2`, exportation | Partenaire | Déclarant |

Cette règle s’applique séparément aux codes et aux libellés disponibles. Un rôle
peut désigner un agrégat ou une catégorie spéciale ; la présence d’un code ne
prouve pas qu’il s’agit d’un pays individuel.

Pour mesurer les importations déclarées par la France, filtrer sur
`declarant_code = 'FR' AND flow_code = '1'`. Filtrer seulement sur
`pays_importateur` ou `pays_importateur_code` peut aussi sélectionner des
exportations de partenaires vers la France, donc des déclarations miroir.
**Le filtre sur le seul code importateur n’est plus équivalent au filtre
sur le déclarant et le flux dans le modèle NC8 réuni**, car les archives fournissent des codes partenaires.
Les libellés d’Eurostat peuvent aussi contenir des précisions historiques et ne
sont pas nécessairement exactement `France`.

Les miroirs sont conservés. Les déclarations des deux côtés peuvent différer par
méthode, période ou valorisation. Le partenaire d’une importation représente
l’origine extra-UE ou la provenance intra-UE, pas systématiquement l’expédition.

## Niveaux partenaires et doubles comptes

La macro partagée `eurostat_niveau_partenaire` classe les libellés des sources API
et les codes des archives. Elle ne calcule aucune appartenance à l’UE.

| Catégorie | Règle |
| --- | --- |
| `monde` | Libellé `Tous les pays du monde`. |
| `agregat_ue` | Libellé commençant par `Intra-UE` ou `Extra-UE`. |
| `agregat_zone_euro` | Libellé commençant par `Intra-zone euro` ou `Extra-zone euro`. |
| `categorie_speciale` | Libellés Haute mer, Avitaillement et soutage, Pays et territoires non… ; codes `QP`, `QQ`, `QR`, `QS`, `QU`, `QV`, `QW`, `QX`, `QY`, `QZ`, `EU`. |
| `pays_ou_territoire` | Autres libellés API ; codes à deux lettres majuscules après exclusion des codes spéciaux. |
| `non_classe` | Code d’un autre format ou partenaire absent ; le test des catégories autorisées échoue. |

Le code `QU`, présent dans enlargement, représente des pays/territoires non spécifiés,
et non un pays. La liste des codes spéciaux est documentée dans la
[géonomenclature officielle Eurostat 2026](https://ec.europa.eu/eurostat/documents/3859598/23532096/KS-01-26-020-EN-N.pdf/db644144-6a01-6dc3-217f-b1e65c4ccf8e).
Le code `QA` (Qatar) reste un pays : tous les codes commençant par Q ne sont pas spéciaux.

Le classement des codes à deux lettres est une règle de format après exclusions,
pas une validation exhaustive par un référentiel pays. Les nouveaux libellés,
codes et agrégats doivent être examinés lors d’un changement de source. Un code
d’agrégat non reconnu est signalé, sans lui inventer une composition géographique.
Les précisions historiques des libellés, comme celle de la Belgique incluant le
Luxembourg avant 1999, sont conservées sans fusionner les pays sur notre période.

- Pour un total officiel, sélectionner `monde` sans ajouter le détail des pays.
- Les archives examinées ne comportent pas de ligne Monde : filtrer sur `monde`
  les exclut. Ne pas présenter ce résultat comme un total couvrant toutes les sources.
- Une somme du détail des archives doit être présentée comme un total recalculé,
  après examen des types de commerce, procédures et catégories spéciales.
- Pour une répartition, distinguer pays/territoires et catégories spéciales.
- Pour Intra/Extra-UE, choisir une seule paire de même composition. Le filtre
  `agregat_ue` seul ne supprime pas les recouvrements entre variantes.
- Si Monde manque, conserver ce manque ; ne pas le remplacer automatiquement.

## Unités et valeurs manquantes

DS-045409 conserve `quantite_par_100kg` et expose sa conversion en kg arrondie à
zéro décimale. Le contrôle initial n’a détecté aucune fraction de kg au-delà de
`0.000001` kg ; l’arrondi élimine ici les écarts du `DOUBLE`. Une future fraction
réelle serait arrondie ; la mesure d’origine reste disponible pour la retrouver.
Les masses des archives restent en kg, y compris les fractions, sans arrondi.

`quantite_en_unites` reprend la quantité complémentaire uniquement pour `p/st`.
`NO_SU`, une unité inconnue ou absente produit `NULL`, sans estimation depuis le
poids. Le nom reste neutre pour couvrir les œufs fécondés et les animaux vivants.
Ne pas sommer les produits sans vérifier le sens de ce qui est compté.
Les zéros renseignés restent zéro ; les valeurs absentes restent `NULL`.

## Contrôles

- Unicité de la clé complète, dimensions obligatoires et codes NC8 à huit chiffres.
- Valeurs autorisées pour la source, le flux et le niveau partenaire.
- Conservation du nombre de lignes, séparément pour chaque raw.
- Détection conservatrice des recouvrements de couverture entre sources NC8.
- Trois tests unitaires NC8 : quantités complémentaires ; archives et dimensions
  statistiques ; rôles, miroirs, catégories partenaires, dates, masses absentes et masses égales à zéro.

Le test des archives utilise notamment deux procédures et deux types de commerce
sur des observations proches pour vérifier qu’ils ne sont pas fusionnés. Il vérifie
une masse fractionnaire de 2,75 kg, la conservation de zéro et de `NULL`, le code
spécial `QU`, le code pays `QA`, et l’absence de libellés et d’appartenance UE.
Les catégories autorisées ne suffisent pas à prouver que chaque nouveau partenaire
est correctement classé. Les contrôles portent sur l’extraction et les cas testés,
pas sur son exhaustivité géographique ou temporelle.

## Construire et consulter

Depuis la racine, après chargement des variables d’environnement et construction
des quatre raw, fermer DuckDB UI puis lancer :

```bash
cd dbt_ETM
uv run dbt build --select int_eurostat_echanges_nc8 int_eurostat_echanges_hs6
```

La commande construit les deux intermédiaires et lance leurs tests. Le chemin de
base du profil étant relatif, lancer dbt depuis `dbt_ETM`. Pour lire les vues dans
DuckDB UI, attacher la base sous `dev`, le nom utilisé dans leurs références.

```sql
SELECT source_dataset, COUNT(*) AS nombre_lignes
FROM dev.main_intermediaire.int_eurostat_echanges_nc8
GROUP BY source_dataset;
```

Exemple de détail d’Irlande du Nord, sans somme implicite des dimensions statistiques :

```sql
SELECT
    mois,
    declarant_code,
    partenaire_code,
    product_code,
    flow_code,
    trade_type,
    stat_procedure,
    valeur_en_euros,
    quantite_en_kg,
    quantite_en_unites
FROM dev.main_intermediaire.int_eurostat_echanges_nc8
WHERE source_dataset = 'DS-059351'
ORDER BY mois DESC, product_code, partenaire_code
LIMIT 100;
```

## Présentation aux analystes

> Les trois sources NC8 partagent une vue qui harmonise les unités et les rôles
> tout en conservant la source et les dimensions statistiques. Les informations
> absentes restent visibles comme telles. Avant toute somme, on choisit les flux,
> les niveaux géographiques et les procédures adaptés, et on vérifie les
> recouvrements. Le HS6 reste séparé, car son périmètre produit est différent.
