-- raw_speciesplus_synonyms

SELECT
    "id",
    "taxon_concept_id",
    "full_name",
    "author_year",
    "rank"
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
