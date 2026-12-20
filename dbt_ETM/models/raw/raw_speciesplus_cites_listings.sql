-- raw_speciesplus_cites_listings

SELECT
    "id",
    "taxon_concept_id",
    "party_iso_code2",
    "hash_annotation_symbol",
    "appendix",
    "change_type",
    "party_name",
    "party_type",
    "annotation",
    "hash_annotation_note",
    CAST("is_current" AS BOOLEAN) AS "is_current",
    CAST(COALESCE(
        TRY_STRPTIME("effective_at", '%m/%d/%Y'),
        TRY_STRPTIME("effective_at", '%Y-%m-%d')
    ) AS DATE) AS effective_at
FROM {{ source('src_speciesplus_cites_listings', 'cites_listings') }}
