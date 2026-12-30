WITH features AS (
    SELECT unnest(features) AS feature
    FROM {{ source('src_ref_country', 'pays_cartographie') }}
),

cartographie_gisco AS (
    SELECT
        CASE feature.properties.cntr_id
            WHEN 'EL' THEN 'GR'
            WHEN 'UK' THEN 'GB'
            WHEN 'RS' THEN 'XS'
            ELSE feature.properties.cntr_id
        END AS code_referentiel,
        feature.properties.cntr_id AS code_gisco,
        feature.properties.name_engl AS nom_gisco,
        st_x(
            st_centroid(st_geomfromgeojson(to_json(feature.geometry)))
        ) AS longitude,
        st_y(
            st_centroid(st_geomfromgeojson(to_json(feature.geometry)))
        ) AS latitude,
        to_json(feature.geometry) AS geojson_geometry
    FROM features
)

SELECT cartographie_gisco.*
FROM cartographie_gisco
INNER JOIN {{ source('src_ref_country', 'referentiel_pays_europe') }} AS countries
    ON cartographie_gisco.code_referentiel = countries.code_referentiel

UNION ALL

SELECT
    'XK' AS code_referentiel,
    NULL::VARCHAR AS code_gisco,
    'Kosovo' AS nom_gisco,
    21.1655 AS longitude,
    42.6629 AS latitude,
    NULL::JSON AS geojson_geometry
