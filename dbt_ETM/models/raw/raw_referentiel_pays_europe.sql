SELECT
    countries.code_referentiel,
    countries.lbl_referentiel,
    countries.code_eurostat,
    countries.lbl_eurostat,
    countries.code_cites,
    countries.lbl_cites,
    countries.en_europe,
    countries.remarque,
    cartographie.latitude,
    cartographie.longitude,
    cartographie.geojson_geometry
FROM {{ source('src_ref_country', 'referentiel_pays_europe') }} AS countries
LEFT JOIN {{ ref('raw_pays_cartographie') }} AS cartographie
    ON
        countries.code_referentiel = cartographie.code_referentiel
