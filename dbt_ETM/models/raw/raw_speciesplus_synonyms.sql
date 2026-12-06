-- raw_speciesplus_synonyms

SELECT
    full_name,
    author_year,
    rank,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
