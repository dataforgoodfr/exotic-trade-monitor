-- raw_speciesplus_distribution_tags

SELECT
    tag,
    taxon_concept_id,
    distribution_id
FROM {{ source('src_speciesplus_distribution_tags', 'distribution_tags') }}
