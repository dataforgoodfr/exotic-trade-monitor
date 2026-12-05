-- raw_speciesplus_eu_decisions

SELECT
    taxon_concept_id,
    id,
    notes,
    start_date,
    is_current,
    eu_decision_type_name,
    eu_decision_type_description,
    eu_decision_type_type,
    "geo_entity_iso_code2",
    geo_entity_name,
    geo_entity_type,
    start_event_name,
    start_event_date,
    start_event_url,
    source_code,
    source_name,
    term_code,
    term_name
FROM {{ source('src_speciesplus_eu_decisions', 'eu_decisions') }}
