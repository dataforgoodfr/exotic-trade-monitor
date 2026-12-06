-- raw_speciesplus_distribution_references

SELECT
    reference,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(distribution_id AS BIGINT) AS distribution_id
FROM {{ source('src_speciesplus_distribution_references', 'distribution_references') }}
