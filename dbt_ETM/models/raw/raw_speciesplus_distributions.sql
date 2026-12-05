-- raw_speciesplus_distributions

SELECT
    taxon_concept_id,
    id,
    "iso_code2",
    name,
    type
FROM {{ source('src_speciesplus_distributions', 'distributions') }}
