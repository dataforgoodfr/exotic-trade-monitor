# Eurostat : partenaires et calcul des totaux

## Contexte

Dans Exotic Trade Monitor, la collecte Eurostat alimente un CSV mensuel, puis les
modèles dbt et les tableaux de bord Metabase sur les importations françaises et UE.
Une ligne correspond à un déclarant, un partenaire, un mois, un produit NC8 et un flux.
Les mesures sont la valeur en euros, le poids en centaines de kg et la quantité
complémentaire lorsqu'elle est disponible.

**Le partenaire peut être un pays, mais aussi un total déjà calculé par Eurostat.**
La source mélange donc plusieurs niveaux qui se recouvrent. Les nouveaux modèles
les conservent et les distinguent par `niveau_partenaire`.

## Niveaux disponibles

| Niveau               | Exemples                                            | Usage                                              |
| -------------------- | --------------------------------------------------- | -------------------------------------------------- |
| `pays_ou_territoire` | Espagne, États-Unis, territoires                    | Répartition des fournisseurs                       |
| `categorie_speciale` | Pays non déterminés, confidentialité, avitaillement | Part du détail non attribuable à un pays ordinaire |
| `monde`              | Tous les pays du monde                              | Total officiel                                     |
| `agregat_ue`         | Intra-UE, Extra-UE et variantes UE27                | Partition UE de composition choisie                |
| `agregat_zone_euro`  | Intra/Extra-zone euro et variantes                  | Partition de zone euro choisie                     |

## Consigne Metabase

- **Pour un total : filtrer `niveau_partenaire = 'monde'`.** Ne jamais lui ajouter le détail.
- **Pour une répartition : utiliser pays/territoires et catégories spéciales**, en les
  présentant séparément. Les pays seuls peuvent sous-estimer le total.
- Pour Intra/Extra-UE, choisir une seule paire de libellés de même composition.
  Le filtre `agregat_ue` seul ne suffit pas : « Intra-UE » et « Intra-UE27 » peuvent se recouvrir.
- Si Monde manque, laisser le total officiel manquant. Une somme du détail doit être
  présentée séparément comme « total recalculé », sans remplacement automatique.
- Utiliser uniquement les déclarations d'importation ; ne pas ajouter les exportations miroir.
- Les importations des membres de l'UE incluent intra-UE et extra-UE. Elles ne mesurent
  pas uniquement les entrées depuis l'extérieur de l'UE.

## Exemple et vérification

Belgique, importations de poissons d'ornement `03011900`, mars 2026 :
**15 056 € par pays/territoire + 38 660 € de pays non déterminés = 53 716 € Monde.**
Ajouter Monde aux deux premières valeurs compterait deux fois le même total.

Contrôle du 3 décembre 2026 sur l'extraction locale de janvier 2023 à septembre 2026
(27 déclarants, neuf produits) : pour les importations, le détail **avec les catégories
spéciales** reconstitue les 5 736 totaux Monde en euros et en poids disponibles, ainsi
que les 1 874 quantités complémentaires Monde renseignées. Les poids concordent à la
précision numérique près. Mais 45 combinaisons déclarant/mois/produit ont du détail
sans total Monde : ne pas généraliser la concordance aux totaux absents ou aux futures extractions.

## Précautions

Une valeur NULL n'est pas un zéro. Les quantités complémentaires doivent être lues
avec leur unité ; ne pas déduire un nombre d'animaux du poids. Comparer des années
sur des mois équivalents. Une cohorte UE constante corrige les entrées/sorties de pays,
mais pas les données manquantes.

L'appartenance UE est calculée dans le modèle intermédiaire à partir de la macro
`eurostat_periodes_ue`, puis utilisée par les modèles Metabase. Elle n'est plus calculée
dans l'ingestion Python ni exposée par le modèle raw. Les anciens CSV contenant
`pays_dans_ue` restent lisibles : cette colonne supplémentaire est ignorée.

Le classement repose sur les libellés français actuels de `DS-045409` : il faut le
revérifier si ces libellés changent. Le partenaire d'une importation désigne l'origine
extra-UE ou la provenance intra-UE ; ce n'est pas systématiquement le pays d'expédition.

Sources : [métadonnées Eurostat](https://ec.europa.eu/eurostat/cache/metadata/en/ext_go_detail_sims.htm)
et [guide API Comext](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database).
