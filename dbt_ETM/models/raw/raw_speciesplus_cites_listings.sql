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
    taxon_concept_id,
    id,
    CAST(is_current AS BOOLEAN) AS is_current,
    CAST(effective_at AS TIMESTAMP) AS effective_at
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
