-- raw_speciesplus_cites_listings

SELECT
    appendix,
    change_type,
    annotation,
    "party_iso_code2",
    party_name,
    party_type,
    hash_annotation_symbol,
    hash_annotation_note,
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id,
    CAST(is_current AS BOOLEAN) AS is_current,
    CAST(effective_at AS TIMESTAMP) AS effective_at
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
