-- raw_speciesplus_cites_listings

SELECT
    taxon_concept_id,
    id,
    is_current,
    appendix,
    change_type,
    effective_at,
    annotation,
    "party_iso_code2",
    party_name,
    party_type,
    hash_annotation_symbol,
    hash_annotation_note
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
