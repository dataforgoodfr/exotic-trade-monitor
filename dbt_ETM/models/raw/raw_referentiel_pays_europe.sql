SELECT
    code_referentiel,
    lbl_referentiel,
    code_eurostat,
    lbl_eurostat,
    code_cites,
    lbl_cites,
    en_europe,
    remarque
FROM {{ source('src_ref_country', 'referentiel_pays_europe') }}
