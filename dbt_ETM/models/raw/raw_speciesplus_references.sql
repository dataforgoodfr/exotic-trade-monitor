-- raw_speciesplus_references

SELECT
    "id",
    "taxon_concept_id",
    "citation",
    CAST("is_standard" AS BOOLEAN) AS "is_standard"
FROM {{ source('src_speciesplus_references', 'references') }}
