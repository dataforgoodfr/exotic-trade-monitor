-- raw_speciesplus_common_names

SELECT
    taxon_concept_id,
    name,
    language
FROM {{ source('src_speciesplus_common_names', 'common_names') }}
