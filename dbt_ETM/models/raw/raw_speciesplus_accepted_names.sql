-- raw_speciesplus_accepted_names

SELECT
    "id",
    "taxon_concept_id",
    "full_name",
    "author_year",
    "rank"
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
