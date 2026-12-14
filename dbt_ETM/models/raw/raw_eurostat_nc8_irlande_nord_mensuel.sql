SELECT
    reporter_code,
    partner_code,
    product_code,
    flow_code,
    time_period,
    trade_type,
    stat_procedure,
    unite_complementaire,
    CAST(valeur_en_euros AS DOUBLE) AS valeur_en_euros,
    CAST(quantite_en_kg AS DOUBLE) AS quantite_en_kg,
    CAST(quantite_complementaire AS DOUBLE) AS quantite_complementaire,
    CAST(extracted_at AS TIMESTAMP) AS extracted_at
FROM {{ source('src_eurostat_irlande_nord_nc8', 'trade_file') }}
