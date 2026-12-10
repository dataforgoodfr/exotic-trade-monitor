# Modèle intermédiaire Eurostat HS6

## Objectif et grain

`int_eurostat_echanges_hs6` prépare `raw_eurostat_hs6_mensuel` (`DS-059341`) pour les
comparaisons entre déclarants : dates, rôles importateur/exportateur, provenance et
niveaux partenaires. Une ligne correspond à **source × déclarant × partenaire ×
produit HS6 × mois × flux**. Aucune ligne n’est filtrée, agrégée ou dédupliquée.

Le modèle SQL et son YAML sont dans `dbt_ETM/models/intermediate/`. La vue locale
est `dev.main_intermediaire.int_eurostat_echanges_hs6`. La validation locale a
conservé les 521 710 lignes du raw.

## Pourquoi un modèle séparé du NC8

Le HS6 fournit un niveau de nomenclature commun à davantage de pays déclarants.
Les sources NC8 réunies dans l’[autre intermédiaire](eurostat_intermediate_nc8.md)
apportent un détail produit supplémentaire. Il ne faut pas additionner ces deux
niveaux : les mêmes échanges peuvent y figurer.

Les HS6 `010614` et `040719` incluent des produits exclus par la sélection NC8.
`010639` réunit deux NC8 retenus, dont les pigeons ne sont plus distinguables.
Le HS6 n’est donc pas une simple somme des seuls NC8 sélectionnés. Les restrictions
et la revue du périmètre sont détaillées dans la
[documentation d’ingestion](../ingestion/sources/eurostat/README.md).

## Schéma de sortie

| Colonne | Type | Définition |
| --- | --- | --- |
| `source_dataset` | VARCHAR | Jeu Eurostat d’origine ; les sources sont conservées sans déduplication implicite. |
| `declarant_code` | VARCHAR | Code du pays déclarant fourni par Eurostat. |
| `declarant` | VARCHAR | Libellé du déclarant ; NULL lorsque seule sa codification est fournie. |
| `partenaire` | VARCHAR | Libellé partenaire du jeu API ; NULL dans les archives. Peut désigner un agrégat. |
| `product_code` | VARCHAR | Code produit en texte avec ses zéros initiaux. |
| `product` | VARCHAR | Libellé du produit ; NULL lorsque la source fournit uniquement le code. |
| `flow_code` | VARCHAR | Sens de la déclaration : 1 = importation, 2 = exportation. |
| `mois` | DATE | Premier jour du mois observé ; NULL si la conversion de time_period échoue. |
| `pays_importateur` | VARCHAR | Libellé du déclarant pour une importation, du partenaire pour une exportation ; peut être NULL ou un agrégat. |
| `pays_exportateur` | VARCHAR | Libellé du partenaire pour une importation, du déclarant pour une exportation ; peut être NULL ou un agrégat. |
| `pays_importateur_code` | VARCHAR | Code connu de l’importateur selon le flux. Peut aussi être renseigné pour une exportation miroir dans les archives. |
| `pays_exportateur_code` | VARCHAR | Code connu de l’exportateur selon le flux. Peut désigner une catégorie partenaire spéciale. |
| `valeur_en_euros` | DOUBLE | Valeur en euros, sans conversion ni remplacement des valeurs absentes. |
| `quantite_en_kg` | DOUBLE | Masse en kg. DS-045409 : multiplication par 100 et arrondi au kg ; archives et HS6 : kg conservés sans arrondi. |
| `niveau_partenaire` | VARCHAR | Niveau à choisir avant toute somme ; non_classe déclenche le test des catégories autorisées. |
| `annee` | BIGINT | Année extraite du mois observé. |
| `declarant_dans_ue` | BOOLEAN | Appartenance UE reprise de pays_dans_ue pour les jeux API ; NULL dans les archives qui ne fournissent pas ce champ. |
| `api_updated` | TIMESTAMP WITH TIME ZONE | Mise à jour annoncée par l’API ; NULL dans les archives. |
| `extracted_at` | TIMESTAMP | Date et heure de collecte, conservées depuis le raw. |

## Règles d’utilisation

- `source_dataset` est toujours `DS-059341`.
- La masse est déjà en kg et reste inchangée, sans arrondi ni multiplication.
- Ce raw ne fournit pas de quantité complémentaire : aucune quantité en unités
  n’est inventée depuis la valeur ou le poids.
- Les dates de mise à jour et de collecte et le booléen UE sont repris du raw.
- Le code partenaire n’est pas fourni. Les codes importateur/exportateur ne sont
  renseignés que du côté déclarant ; les deux libellés restent disponibles.
- Pour isoler les importations déclarées par un pays, filtrer sur `declarant_code`
  et `flow_code = '1'`. Le libellé importateur peut aussi inclure les miroirs.
- Les catégories partenaires utilisent la même macro de classement que le NC8.
  Ne pas ajouter Monde au détail ; sélectionner une seule composition Intra/Extra.
- Les zéros et les `NULL` restent distincts. Un mois absent ne signifie pas zéro.

## Tests et validation

Les tests contrôlent le grain unique, les dimensions obligatoires, les sources et
flux autorisés, les catégories partenaires et les codes produits à six chiffres.
Un test commun aux deux intermédiaires vérifie la conservation des lignes par source.
Un test unitaire HS6 couvre les deux sens, une déclaration miroir, les catégories
partenaires, les dates, les zéros et les masses fractionnaires ou absentes.

La validation ciblée des deux intermédiaires a construit deux vues et fait passer
26 tests de données et quatre tests unitaires. Les contrôles de style SQL sont
exécutés séparément ; les deux configurations inutilisées Metabase/website restent
les avertissements dbt préexistants.

## Construire et consulter

Depuis la racine, après chargement des variables d’environnement et avec les raw
construits, fermer DuckDB UI puis lancer :

```bash
cd dbt_ETM
uv run dbt build --select int_eurostat_echanges_nc8 int_eurostat_echanges_hs6
```

Pour lire les vues dans DuckDB UI, la base doit être attachée sous `dev`.
Exemple : les totaux officiels d’importation déclarés par la Suisse, par mois
et produit, sans les ajouter au détail pays :

```sql
SELECT
    mois,
    product_code,
    product,
    valeur_en_euros,
    quantite_en_kg
FROM dev.main_intermediaire.int_eurostat_echanges_hs6
WHERE declarant_code = 'CH'
    AND flow_code = '1'
    AND niveau_partenaire = 'monde'
ORDER BY mois DESC, product_code
LIMIT 100;
```
