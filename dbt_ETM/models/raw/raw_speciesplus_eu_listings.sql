-- raw_speciesplus_eu_listings

SELECT
    annex,
    change_type,
    annotation,
    hash_annotation_symbol,
    hash_annotation_note,
    "party_iso_code2",
    party_name,
    party_type,
    taxon_concept_id,
    id,
    CAST(is_current AS BOOLEAN) AS is_current,
    CAST(effective_at AS TIMESTAMP) AS effective_at
FROM {{ source('src_speciesplus_eu_listings', 'eu_listings') }}
