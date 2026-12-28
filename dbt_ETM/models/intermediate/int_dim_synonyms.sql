SELECT
    LOWER(
        TRIM(REGEXP_REPLACE(full_name, '\s+', ' ', 'g'))
    ) AS synonym_norm,
    rank,
    taxon_concept_id,
    id
FROM {{ ref('raw_speciesplus_synonyms') }}
