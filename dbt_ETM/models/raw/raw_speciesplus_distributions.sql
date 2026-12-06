-- raw_speciesplus_distributions

SELECT
    "iso_code2",
    name,
    type,
    taxon_concept_id,
    id
FROM {{ source('src_speciesplus_distributions', 'distributions') }}
