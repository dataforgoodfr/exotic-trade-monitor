-- raw_speciesplus_synonyms

SELECT
    taxon_concept_id,
    id,
    full_name,
    author_year,
    rank
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
