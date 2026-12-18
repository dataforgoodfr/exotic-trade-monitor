-- raw_speciesplus_synonyms

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'id'
    ]) }} AS "synonym_pk",
    "id" AS "synonym_id",
    "taxon_concept_id",
    "full_name",
    "author_year",
    "rank"
FROM {{ source('src_speciesplus_synonyms', 'synonyms') }}
