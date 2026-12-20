-- raw_speciesplus_distribution_tags

SELECT
    "taxon_concept_id",
    "distribution_id",
    "tag"
FROM {{ source('src_speciesplus_distribution_tags', 'distribution_tags') }}
