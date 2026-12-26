WITH codes_source AS (
    SELECT NULLIF(TRIM(importer), '') AS code_source
    FROM {{ ref('raw_cites') }}

    UNION

    SELECT NULLIF(TRIM(exporter), '') AS code_source
    FROM {{ ref('raw_cites') }}

    UNION

    SELECT NULLIF(TRIM(origin), '') AS code_source
    FROM {{ ref('raw_cites') }}
)

SELECT DISTINCT codes_source.code_source
FROM codes_source
WHERE codes_source.code_source IS NOT NULL
    AND NOT EXISTS (
        SELECT 1
        FROM {{ ref('int_pays_codes') }} AS mappings
        WHERE mappings.source = 'CITES'
            AND mappings.code_source = codes_source.code_source
    )
