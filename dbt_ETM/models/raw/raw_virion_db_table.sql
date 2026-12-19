-- raw_virion_db_table

SELECT
    "DatabaseVersion" AS database_version,
    "Database" AS database_name,
    NULLIF("DatabaseDOI", 'NA') AS database_doi
FROM {{ source('src_virion', 'db_table') }}
