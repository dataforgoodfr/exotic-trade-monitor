-- raw_speciesplus_cites_listings

SELECT
    CONCAT(
        taxon_concept_id,
        '',
        id
    ) AS cities_listing_id,
    id AS cities_listing_official_code,
    taxon_concept_id,
    party_iso_code_2 AS cites_listings_party_iso_code_2,
    hash_annotation_symbol AS cites_listings_hash_annotation_symbol,
    appendix,
    change_type,
    party_name AS cites_listings_party_name,
    party_type AS cites_listings_party_type,
    annotation AS cites_listings_annotation,
    hash_annotation_note AS cites_listings_hash_annotation_note,
    CAST(is_current AS BOOLEAN) AS is_current,
    CAST(COALESCE(
        TRY_STRPTIME(effective_at, '%m/%d/%Y'),
        TRY_STRPTIME(effective_at, '%Y-%m-%d')
    ) AS DATE) AS effective_at
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
