-- raw_speciesplus_accepted_names

SELECT
    CONCAT(
        taxon_concept_id,
        '',
        id
    ) AS accepted_name_id,
    id AS accepted_name_official_code,
    taxon_concept_id,
    full_name,
    author_year,
    rank
FROM {{ source('src_speciesplus_accepted_names', 'accepted_names') }}
