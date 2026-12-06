-- raw_speciesplus_common_names

SELECT
    name,
    language,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id
FROM {{ source('src_speciesplus_common_names', 'common_names') }}
