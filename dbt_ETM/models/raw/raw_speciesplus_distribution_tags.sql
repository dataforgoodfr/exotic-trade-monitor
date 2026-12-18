-- raw_speciesplus_distribution_tags

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'distribution_id',
        'tag'
    ]) }} AS "distribution_tag_pk",
    "taxon_concept_id",
    "distribution_id",
    "tag"
FROM {{ source('src_speciesplus_distribution_tags', 'distribution_tags') }}
