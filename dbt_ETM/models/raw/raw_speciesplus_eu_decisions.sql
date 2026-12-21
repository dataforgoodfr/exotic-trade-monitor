-- raw_speciesplus_eu_decisions

SELECT
    notes,
    eu_decision_type_name,
    eu_decision_type_description,
    eu_decision_type_type,
    "geo_entity_iso_code2",
    geo_entity_name,
    geo_entity_type,
    start_event_name,
    start_event_url,
    source_code,
    source_name,
    term_code,
    term_name,
    taxon_concept_id,
    id,
    CAST(is_current AS BOOLEAN) AS is_current,
    COALESCE(
        TRY_STRPTIME("start_date", '%m/%d/%Y'),
        TRY_STRPTIME("start_date", '%Y-%m-%d')
    ) AS start_date,
    COALESCE(
        TRY_STRPTIME("start_event_date", '%m/%d/%Y'),
        TRY_STRPTIME("start_event_date", '%Y-%m-%d')
    ) AS start_event_date
FROM {{ source('src_speciesplus_eu_decisions', 'eu_decisions') }}
