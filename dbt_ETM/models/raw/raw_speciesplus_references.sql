-- raw_speciesplus_references

SELECT
    citation,
    taxon_concept_id,
    id,
    CAST(is_standard AS BOOLEAN) AS is_standard
FROM {{ source('src_speciesplus_references', 'references') }}
