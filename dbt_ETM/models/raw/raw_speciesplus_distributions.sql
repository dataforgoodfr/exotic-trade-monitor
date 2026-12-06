-- raw_speciesplus_distributions

SELECT
    "iso_code2",
    name,
    type,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id
FROM {{ source('src_speciesplus_distributions', 'distributions') }}
