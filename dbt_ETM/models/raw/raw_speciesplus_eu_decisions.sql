-- raw_speciesplus_eu_decisions

SELECT
    {{ dbt_utils_generate_surrogate_key([
        'taxon_concept_id',
        'id'
    ]) }} AS "eu_decision_pk",
    "id" AS "eu_decision_id",
    "taxon_concept_id",
    "notes",
    "eu_decision_type_name",
    "eu_decision_type_description",
    "eu_decision_type_type",
    "geo_entity_iso_code2",
    "geo_entity_name",
    "geo_entity_type",
    "start_event_name",
    "start_event_url",
    "source_code",
    "source_name",
    "term_code",
    "term_name",
    CAST(COALESCE(
        TRY_STRPTIME("start_date", '%m/%d/%Y'),
        TRY_STRPTIME("start_date", '%Y-%m-%d')
    ) AS DATE) AS "start_date",
    CAST("is_current" AS BOOLEAN) AS "is_current",
    CAST(COALESCE(
        TRY_STRPTIME("start_event_date", '%m/%d/%Y'),
        TRY_STRPTIME("start_event_date", '%Y-%m-%d')
    ) AS DATE) AS "start_event_date"
FROM {{ source('src_speciesplus_eu_decisions', 'eu_decisions') }}
