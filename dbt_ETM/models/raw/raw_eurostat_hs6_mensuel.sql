SELECT
    "Fréquence" AS frequence,
    reporter_query AS reporter_code,
    "REPORTER" AS reporter,
    "PARTNER" AS partner,
    product_query AS product_code,
    "PRODUCT" AS product,
    flow_query AS flow_code,
    "FLOW" AS flow,
    "TIME_PERIOD" AS time_period,
    CAST(valeur_en_euros AS DOUBLE) AS valeur_en_euros,
    CAST(quantite_en_kg AS DOUBLE) AS quantite_en_kg,
    CAST(pays_dans_ue AS BOOLEAN) AS pays_dans_ue,
    CAST(api_updated AS TIMESTAMPTZ) AS api_updated,
    CAST(extracted_at AS TIMESTAMP) AS extracted_at
FROM {{ source('src_eurostat_hs6_mensuel', 'eurostat_hs6_mensuel_file') }}
