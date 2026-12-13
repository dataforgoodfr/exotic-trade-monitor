-- Each source must retain every input row, including zero and null measures.
WITH attendus AS (
    SELECT
        'DS-045409' AS source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('raw_eurostat_nc8_mensuel') }}
    UNION ALL
    SELECT
        'DS-059342' AS source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('raw_eurostat_nc8_elargissement_mensuel') }}
    UNION ALL
    SELECT
        'DS-059351' AS source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('raw_eurostat_nc8_irlande_nord_mensuel') }}
    UNION ALL
    SELECT
        'DS-059341' AS source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('raw_eurostat_hs6_mensuel') }}
),

obtenus AS (
    SELECT
        source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('int_eurostat_echanges_nc8') }}
    GROUP BY source_dataset
    UNION ALL
    SELECT
        source_dataset,
        COUNT(*) AS nombre
    FROM {{ ref('int_eurostat_echanges_hs6') }}
    GROUP BY source_dataset
)

SELECT
    COALESCE(attendus.source_dataset, obtenus.source_dataset) AS source_dataset,
    attendus.nombre AS attendu,
    obtenus.nombre AS obtenu
FROM attendus
FULL OUTER JOIN obtenus ON attendus.source_dataset = obtenus.source_dataset
WHERE COALESCE(attendus.nombre, 0) <> COALESCE(obtenus.nombre, 0)
