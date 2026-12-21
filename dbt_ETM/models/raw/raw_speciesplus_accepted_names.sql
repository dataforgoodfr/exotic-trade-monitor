-- raw_speciesplus_accepted_names

SELECT
    full_name,
    author_year,
    rank,
    taxon_concept_id,
    id
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
