-- raw_speciesplus_common_names

SELECT DISTINCT
    name,
    language,
    taxon_concept_id
FROM {{ source('src_speciesplus_common_names', 'common_names') }}
