-- raw_speciesplus_references

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'id'
    ]) }} AS "reference_pk",
    "id" AS "reference_id",
    "taxon_concept_id",
    "citation",
    CAST("is_standard" AS BOOLEAN) AS "is_standard"
FROM {{ source('src_speciesplus_references', 'references') }}
