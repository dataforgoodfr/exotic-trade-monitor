-- raw_speciesplus_eu_listings

SELECT
    taxon_concept_id,
    id,
    is_current,
    annex,
    change_type,
    effective_at,
    annotation,
    hash_annotation_symbol,
    hash_annotation_note,
    "party_iso_code2",
    party_name,
    party_type
FROM {{ source('src_speciesplus_eu_listings', 'eu_listings') }}
