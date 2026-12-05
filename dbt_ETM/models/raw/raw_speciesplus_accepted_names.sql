-- raw_speciesplus_accepted_names

SELECT
    taxon_concept_id,
    id,
    full_name,
    author_year,
    rank
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
