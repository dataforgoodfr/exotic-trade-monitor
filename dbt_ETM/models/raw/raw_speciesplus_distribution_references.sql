-- raw_speciesplus_distribution_references

SELECT
    reference,
    taxon_concept_id,
    distribution_id
FROM {{ source('src_speciesplus_distribution_references', 'distribution_references') }}
