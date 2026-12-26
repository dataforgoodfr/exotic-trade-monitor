WITH codes_source AS (
    SELECT
        NULLIF(TRIM(reporter_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_mensuel') }}

    UNION

    SELECT
        NULL::VARCHAR AS code_source,
        NULLIF(TRIM(partner), '') AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_mensuel') }}

    UNION

    SELECT
        NULLIF(TRIM(reporter_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_hs6_mensuel') }}

    UNION

    SELECT
        NULL::VARCHAR AS code_source,
        NULLIF(TRIM(partner), '') AS libelle_source
    FROM {{ ref('raw_eurostat_hs6_mensuel') }}

    UNION

    SELECT
        NULLIF(TRIM(reporter_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_elargissement_mensuel') }}

    UNION

    SELECT
        NULLIF(TRIM(partner_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_elargissement_mensuel') }}

    UNION

    SELECT
        NULLIF(TRIM(reporter_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_irlande_nord_mensuel') }}

    UNION

    SELECT
        NULLIF(TRIM(partner_code), '') AS code_source,
        NULL::VARCHAR AS libelle_source
    FROM {{ ref('raw_eurostat_nc8_irlande_nord_mensuel') }}
),

codes_non_cartographies AS (
    SELECT codes_source.code_source, codes_source.libelle_source
    FROM codes_source
    WHERE (
        codes_source.code_source IS NOT NULL
        OR codes_source.libelle_source IS NOT NULL
    )
        AND NOT EXISTS (
        SELECT 1
        FROM {{ ref('int_pays_codes') }} AS mappings
        WHERE mappings.source = 'EUROSTAT'
            AND (
                (
                    codes_source.code_source IS NOT NULL
                    AND mappings.code_source = codes_source.code_source
                )
                OR (
                    codes_source.libelle_source IS NOT NULL
                    AND mappings.libelle_source = codes_source.libelle_source
                )
                )
    )
)

SELECT * FROM codes_non_cartographies
