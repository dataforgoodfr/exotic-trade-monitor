SELECT
    cites.*,
    importer.code_referentiel AS importer_code_referentiel,
    importer.en_europe AS importer_en_europe,
    importer.type_code AS importer_type_code,
    exporter.code_referentiel AS exporter_code_referentiel,
    exporter.en_europe AS exporter_en_europe,
    exporter.type_code AS exporter_type_code,
    origin.code_referentiel AS origin_code_referentiel,
    origin.en_europe AS origin_en_europe,
    origin.type_code AS origin_type_code
FROM {{ ref('raw_cites') }} AS cites
LEFT JOIN {{ ref('int_pays_codes') }} AS importer
    ON
        importer.source = 'CITES'
        AND importer.mapping_key LIKE 'CITES:CODE:%'
        AND importer.code_source = NULLIF(TRIM(cites.importer), '')
LEFT JOIN {{ ref('int_pays_codes') }} AS exporter
    ON
        exporter.source = 'CITES'
        AND exporter.mapping_key LIKE 'CITES:CODE:%'
        AND exporter.code_source = NULLIF(TRIM(cites.exporter), '')
LEFT JOIN {{ ref('int_pays_codes') }} AS origin
    ON
        origin.source = 'CITES'
        AND origin.mapping_key LIKE 'CITES:CODE:%'
        AND origin.code_source = NULLIF(TRIM(cites.origin), '')
