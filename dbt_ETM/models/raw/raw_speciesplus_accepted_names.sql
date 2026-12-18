-- raw_speciesplus_accepted_names

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'id'
    ]) }} AS "accepted_name_pk",
    "id" AS "accepted_name_id",
    "taxon_concept_id",
    "full_name",
    "author_year",
    "rank"
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
