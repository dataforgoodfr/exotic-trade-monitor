-- nom commun français standardisé

SELECT DISTINCT
    LOWER(
        TRIM(REGEXP_REPLACE(name, '\s+', ' ', 'g'))
    ) AS nom_français_norm,
    taxon_concept_id
FROM {{ ref('raw_speciesplus_common_names') }}
WHERE language = 'FR'
