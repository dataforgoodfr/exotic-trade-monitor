WITH codes_principaux AS (
    SELECT
        'EUROSTAT' AS source,
        code_eurostat AS code_source,
        lbl_eurostat AS libelle_source,
        code_referentiel,
        lbl_referentiel AS libelle_referentiel,
        en_europe,
        'pays' AS type_code,
        remarque,
        2 AS priorite
    FROM {{ ref('raw_referentiel_pays_europe') }}

    UNION ALL

    SELECT
        'CITES' AS source,
        code_cites AS code_source,
        lbl_cites AS libelle_source,
        code_referentiel,
        lbl_referentiel AS libelle_referentiel,
        en_europe,
        'pays' AS type_code,
        remarque,
        2 AS priorite
    FROM {{ ref('raw_referentiel_pays_europe') }}
    WHERE code_cites IS NOT NULL
),

codes_complementaires AS (
    SELECT
        source,
        code_source,
        libelle_source,
        code_referentiel,
        libelle_referentiel,
        en_europe,
        type_code,
        remarque,
        CASE WHEN source = 'TOUTES' THEN 1 ELSE 3 END AS priorite
    FROM {{ ref('raw_correspondances_codes_geo') }}
    WHERE source != 'TOUTES'

    UNION ALL

    SELECT
        'CITES' AS source,
        code_source,
        libelle_source,
        code_referentiel,
        libelle_referentiel,
        en_europe,
        type_code,
        remarque,
        1 AS priorite
    FROM {{ ref('raw_correspondances_codes_geo') }}
    WHERE source = 'TOUTES'

    UNION ALL

    SELECT
        'EUROSTAT' AS source,
        code_source,
        libelle_source,
        code_referentiel,
        libelle_referentiel,
        en_europe,
        type_code,
        remarque,
        1 AS priorite
    FROM {{ ref('raw_correspondances_codes_geo') }}
    WHERE source = 'TOUTES'
),

codes AS (
    SELECT * FROM codes_principaux
    UNION ALL
    SELECT * FROM codes_complementaires
),

codes_par_code AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY source, code_source
            ORDER BY priorite DESC
        ) AS rang_code
    FROM codes
    WHERE code_source IS NOT NULL
),

codes_par_libelle AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY source, libelle_source
            ORDER BY priorite DESC
        ) AS rang_libelle
    FROM codes
    WHERE libelle_source IS NOT NULL
)

SELECT
    source || ':CODE:' || code_source AS mapping_key,
    source,
    code_source,
    libelle_source,
    code_referentiel,
    libelle_referentiel,
    en_europe,
    type_code,
    remarque
FROM codes_par_code
WHERE rang_code = 1

UNION ALL

SELECT
    source || ':LABEL:' || libelle_source AS mapping_key,
    source,
    code_source,
    libelle_source,
    code_referentiel,
    libelle_referentiel,
    en_europe,
    type_code,
    remarque
FROM codes_par_libelle
WHERE rang_libelle = 1
