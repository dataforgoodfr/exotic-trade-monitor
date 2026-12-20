WITH correspondances_attendues AS (
    SELECT expected.*
    FROM (
        VALUES
        ('EUROSTAT:CODE:CH', 'CH', 'oui', 'pays'),
        ('CITES:CODE:CH', 'CH', 'oui', 'pays'),
        ('EUROSTAT:CODE:RU', 'RU', 'oui', 'pays'),
        ('CITES:CODE:RU', 'RU', 'oui', 'pays'),
        ('EUROSTAT:CODE:BY', 'BY', 'oui', 'pays'),
        ('CITES:CODE:BY', 'BY', 'oui', 'pays'),
        ('EUROSTAT:CODE:XM', 'ME', 'oui', 'alias'),
        ('EUROSTAT:LABEL:Biélorussie (Belarus)', 'BY', 'oui', 'alias'),
        ('EUROSTAT:LABEL:Russie, Fédération de', 'RU', 'oui', 'alias'),
        ('EUROSTAT:LABEL:Belgique (incl. Luxembourg ''LU'' -> 1998)', 'BE', 'oui', 'alias'),
        ('EUROSTAT:LABEL:Italie (incl. Saint-Marin ''SM'' -> 1993)', 'IT', 'oui', 'alias'),
        ('EUROSTAT:LABEL:Suisse (incl. Liechtenstein ''LI'' -> 1994)', 'CH', 'oui', 'alias')
    ) AS expected (mapping_key, code_referentiel, en_europe, type_code)
)

SELECT
    expected.mapping_key,
    expected.code_referentiel AS code_attendu,
    actual.code_referentiel AS code_observe,
    expected.en_europe AS europe_attendue,
    actual.en_europe AS europe_observee,
    expected.type_code AS type_attendu,
    actual.type_code AS type_observe
FROM correspondances_attendues AS expected
LEFT JOIN {{ ref('int_pays_codes') }} AS actual
    ON expected.mapping_key = actual.mapping_key
WHERE
    actual.mapping_key IS NULL
    OR actual.code_referentiel IS DISTINCT FROM expected.code_referentiel
    OR actual.en_europe IS DISTINCT FROM expected.en_europe
    OR actual.type_code IS DISTINCT FROM expected.type_code
