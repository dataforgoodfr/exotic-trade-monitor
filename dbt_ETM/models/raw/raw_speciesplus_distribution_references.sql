-- raw_speciesplus_distribution_references

SELECT
    "taxon_concept_id",
    "distribution_id",
    "reference"
FROM {{ source('src_speciesplus_distribution_references', 'distribution_references') }}
