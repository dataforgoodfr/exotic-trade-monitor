-- raw_speciesplus_eu_listings

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'id'
    ]) }} AS "eu_listings_pk",
    id AS "eu_listings_id",
    "taxon_concept_id",
    "party_iso_code2" AS "eu_listings_party_iso_code2",
    "hash_annotation_symbol" AS "eu_listings_hash_annotation_symbol",
    "annex",
    "change_type",
    "party_name" AS "eu_listings_party_name",
    "party_type" AS "eu_listings_party_type",
    "annotation" AS "eu_listings_annotation",
    "hash_annotation_note" AS "eu_listings_hash_annotation_note",
    CAST("is_current" AS BOOLEAN) AS is_current,
    CAST(COALESCE(
        TRY_STRPTIME("effective_at", '%m/%d/%Y'),
        TRY_STRPTIME("effective_at", '%Y-%m-%d')
    ) AS DATE) AS "effective_at"
FROM {{ source('src_speciesplus_eu_listings', 'eu_listings') }}
