-- raw_speciesplus_distributions

SELECT
    "id",
    "taxon_concept_id",
    "iso_code2",
    "name",
    "type"
FROM {{ source('src_speciesplus_distributions', 'distributions') }}
