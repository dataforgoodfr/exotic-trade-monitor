-- raw_speciesplus_distribution_references

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'distribution_id',
        'reference'
    ]) }} AS "distribution_reference_pk",
    "taxon_concept_id",
    "distribution_id",
    "reference"
FROM {{ source('src_speciesplus_distribution_references', 'distribution_references') }}
