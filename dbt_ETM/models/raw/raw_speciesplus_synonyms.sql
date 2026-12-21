-- raw_speciesplus_synonyms

SELECT
    full_name,
    author_year,
    rank,
    taxon_concept_id,
    id
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
