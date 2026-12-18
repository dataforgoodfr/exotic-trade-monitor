SELECT
    exchanges.*,
    reporter_map.code_referentiel AS declarant_code_referentiel,
    reporter_map.en_europe AS declarant_en_europe,
    partner_map.code_referentiel AS partenaire_code_referentiel,
    partner_map.en_europe AS partenaire_en_europe,
    CASE exchanges.flow_code
        WHEN '1' THEN reporter_map.code_referentiel
        WHEN '2' THEN partner_map.code_referentiel
    END AS pays_importateur_code_referentiel,
    CASE exchanges.flow_code
        WHEN '1' THEN partner_map.code_referentiel
        WHEN '2' THEN reporter_map.code_referentiel
    END AS pays_exportateur_code_referentiel,
    CASE exchanges.flow_code
        WHEN '1' THEN reporter_map.en_europe
        WHEN '2' THEN partner_map.en_europe
    END AS pays_importateur_en_europe,
    CASE exchanges.flow_code
        WHEN '1' THEN partner_map.en_europe
        WHEN '2' THEN reporter_map.en_europe
    END AS pays_exportateur_en_europe
FROM {{ ref('int_eurostat_echanges_nc8') }} AS exchanges
LEFT JOIN {{ ref('int_pays_codes') }} AS reporter_map
    ON
        reporter_map.source = 'EUROSTAT'
        AND reporter_map.mapping_key LIKE 'EUROSTAT:CODE:%'
        AND exchanges.declarant_code = reporter_map.code_source
LEFT JOIN {{ ref('int_pays_codes') }} AS partner_map
    ON
        partner_map.source = 'EUROSTAT'
        AND (
            (
                exchanges.partenaire_code IS NOT NULL
                AND partner_map.mapping_key LIKE 'EUROSTAT:CODE:%'
                AND exchanges.partenaire_code = partner_map.code_source
            )
            OR (
                exchanges.partenaire_code IS NULL
                AND partner_map.mapping_key LIKE 'EUROSTAT:LABEL:%'
                AND exchanges.partenaire = partner_map.libelle_source
            )
        )
