-- raw_speciesplus_references

SELECT
    taxon_concept_id,
    id,
    citation,
    is_standard
FROM {{ source('src_speciesplus_references', 'references') }}
