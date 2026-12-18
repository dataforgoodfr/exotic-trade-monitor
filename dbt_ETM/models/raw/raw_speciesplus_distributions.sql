-- raw_speciesplus_distributions

SELECT
    "id" AS "distribution_id",
    "taxon_concept_id",
    "iso_code2" AS "distribution_iso_code2",
    "name",
    "type"
FROM {{ source('src_speciesplus_distributions', 'distributions') }}
