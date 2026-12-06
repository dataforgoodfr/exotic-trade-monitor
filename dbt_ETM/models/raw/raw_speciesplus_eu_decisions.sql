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
    CAST(taxon_concept_id AS BIGINT) AS taxon_concept_id,
    CAST(id AS BIGINT) AS id,
    CAST(start_date AS TIMESTAMP) AS start_date,
    CAST(is_current AS BOOLEAN) AS is_current,
    CAST(start_event_date AS TIMESTAMP) AS start_event_date
FROM {{ source('src_speciesplus_eu_decisions', 'eu_decisions') }}
