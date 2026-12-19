-- raw_virion_tax_table

SELECT
    "TaxHashID" AS tax_hash_id,
    "ScientificName" AS scientific_name,
    "Genus" AS genus,
    "Family" AS taxon_family,
    "Order" AS taxon_order,
    "Class" AS taxon_class,
    CAST("NCBITaxID" AS BIGINT) AS ncbi_tax_id,
    CAST(NULLIF("NCBIResolved", 'NA') AS BOOLEAN) AS ncbi_resolved,
    CAST(NULLIF("ICTVRatified", 'NA') AS BOOLEAN) AS ictv_ratified
FROM {{ source('src_virion', 'tax_table') }}
