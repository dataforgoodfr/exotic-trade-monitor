-- raw_speciesplus_accepted_names

SELECT
    full_name,
    author_year,
    rank,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
