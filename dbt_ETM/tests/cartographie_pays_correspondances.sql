WITH correspondances_attendues AS (
    SELECT expected.*
    FROM (
        VALUES
            ('EL', 'GR'),
            ('UK', 'GB'),
            ('RS', 'XS')
    ) AS expected (code_gisco, code_referentiel)
)

SELECT
    expected.code_gisco,
    expected.code_referentiel AS code_attendu,
    actual.code_referentiel AS code_observe
FROM correspondances_attendues AS expected
LEFT JOIN {{ ref('raw_pays_cartographie') }} AS actual
    ON expected.code_gisco = actual.code_gisco
WHERE
    actual.code_gisco IS NULL
    OR actual.code_referentiel IS DISTINCT FROM expected.code_referentiel
