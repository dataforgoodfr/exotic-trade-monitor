SELECT
    countries.code_referentiel,
    countries.lbl_referentiel,
    cartographie.latitude,
    cartographie.longitude,
    cartographie.geojson_geometry
FROM {{ ref('raw_referentiel_pays_europe') }} AS countries
LEFT JOIN {{ ref('raw_pays_cartographie') }} AS cartographie
    ON countries.code_referentiel = cartographie.code_referentiel
WHERE cartographie.latitude IS NULL
    OR cartographie.longitude IS NULL
    OR (
        countries.code_referentiel != 'XK'
        AND cartographie.geojson_geometry IS NULL
    )
    OR (
        countries.code_referentiel = 'XK'
        AND cartographie.geojson_geometry IS NOT NULL
    )
