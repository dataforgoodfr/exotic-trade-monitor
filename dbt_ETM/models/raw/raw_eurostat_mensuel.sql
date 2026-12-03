SELECT
    "Fréquence" AS frequence,
    reporter_query AS reporter_code,
    "REPORTER" AS reporter,
    "PARTNER" AS partner,
    product_query AS product_code,
    "PRODUCT" AS product,
    flow_query AS flow_code,
    "FLOW" AS flow,
    "INDICATORS" AS indicator,
    "TIME_PERIOD" AS time_period,
    CAST("value" AS DOUBLE) AS valeur_en_euros,
    CAST("pays_in_UE" AS BOOLEAN) AS pays_in_ue,
    CAST(api_updated AS TIMESTAMPTZ) AS api_updated,
    CAST(extracted_at AS TIMESTAMP) AS extracted_at
FROM {{ source('src_eurostat_mensuel', 'eurostat_mensuel_file') }}
