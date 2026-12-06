-- raw_speciesplus_references

SELECT
    citation,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id,
    CAST(is_standard AS BOOLEAN) AS is_standard
FROM {{ source('src_speciesplus_references', 'references') }}
