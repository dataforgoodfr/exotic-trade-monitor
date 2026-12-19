-- raw_virion

SELECT
    "HostOriginal" AS host_original,
    "VirusOriginal" AS virus_original,
    CAST("HostFlagID" AS BOOLEAN) AS host_flag_id,
    "DetectionMethod" AS detection_method,
    "DetectionOriginal" AS detection_original,
    "DatabaseVersion" AS database_version,
    CAST("PublicationYear" AS INTEGER) AS publication_year,
    "ReferenceText" AS reference_text,
    CAST("PMID" AS BIGINT) AS pmid,
    CAST("ReleaseYear" AS INTEGER) AS release_year,
    CAST("ReleaseMonth" AS INTEGER) AS release_month,
    CAST("ReleaseDay" AS INTEGER) AS release_day,
    CAST("CollectionYear" AS INTEGER) AS collection_year,
    CAST("CollectionMonth" AS INTEGER) AS collection_month,
    CAST("CollectionDay" AS INTEGER) AS collection_day,
    "HostTaxHashID" AS host_tax_hash_id,
    "VirusTaxHashID" AS virus_tax_hash_id,
    CAST("AssocID" AS BIGINT) AS assoc_id,
    CAST("Release_Date" AS DATE) AS release_date,
    "Collection_Date" AS collection_date
FROM {{ source('src_virion', 'virion') }}
