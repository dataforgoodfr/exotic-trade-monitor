SELECT
    taxon_id,
    nom_norm AS nom,
    'nom_scientifique_accepte' AS type_nom
FROM {{ ref('int_dim_taxon') }}

UNION ALL

SELECT DISTINCT
    taxon_concept_id AS taxon_id,
    synonym_norm AS nom,
    'synonyme' AS type_nom
FROM {{ ref('int_dim_synonyms') }}

UNION ALL

SELECT DISTINCT
    taxon_concept_id AS taxon_id,
    nom_français_norm AS nom,
    'nom_commun_francais' AS type_nom
FROM {{ ref('int_dim_common_names') }}

UNION ALL

SELECT DISTINCT
    taxon_concept_id AS taxon_id,
    nom_secondaire_norm AS nom,
    'nom_scientifique_secondaire_accepte' AS type_nom
FROM {{ ref('int_dim_accepted_names') }}
