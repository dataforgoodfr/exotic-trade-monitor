SELECT
    source,
    code_source,
    libelle_source,
    code_referentiel,
    libelle_referentiel,
    en_europe,
    type_code,
    remarque
FROM {{ source('src_ref_country', 'correspondances_codes_geo') }}
