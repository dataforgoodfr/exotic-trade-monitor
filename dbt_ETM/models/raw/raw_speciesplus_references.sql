-- raw_speciesplus_references

SELECT
    CONCAT(
        taxon_concept_id,
        '',
        id
    ) AS reference_id,
    id AS reference_official_code,
    taxon_concept_id,
    citation,
    CAST(is_standard AS BOOLEAN) AS is_standard
FROM {{ source('src_speciesplus_references', 'references') }}
