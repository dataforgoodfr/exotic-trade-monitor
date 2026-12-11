-- Review priorities if sources begin covering the same reporter/product/month/flow.
SELECT
    declarant_code,
    product_code,
    mois,
    flow_code,
    COUNT(DISTINCT source_dataset) AS nombre_sources
FROM {{ ref('int_eurostat_echanges_nc8') }}
GROUP BY declarant_code, product_code, mois, flow_code
HAVING COUNT(DISTINCT source_dataset) > 1
