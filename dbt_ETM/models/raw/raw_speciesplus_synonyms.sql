-- raw_speciesplus_synonyms

SELECT
    CONCAT(
        taxon_concept_id,
        '',
        id
    ) AS synonym_id,
    id AS synonym_official_code,
    taxon_concept_id,
    full_name,
    author_year,
    rank
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
