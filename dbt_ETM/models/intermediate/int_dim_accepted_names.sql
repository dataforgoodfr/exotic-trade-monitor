SELECT
    LOWER(
        TRIM(REGEXP_REPLACE(full_name, '\s+', ' ', 'g'))
    ) AS nom_secondaire_norm,
    taxon_concept_id,
    id
FROM {{ ref('raw_speciesplus_accepted_names') }}
