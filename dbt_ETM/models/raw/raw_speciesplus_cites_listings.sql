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
    COALESCE(
        TRY_STRPTIME(effective_at, '%m/%d/%Y'),
        TRY_STRPTIME(effective_at, '%Y-%m-%d')
    ) AS effective_at
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
