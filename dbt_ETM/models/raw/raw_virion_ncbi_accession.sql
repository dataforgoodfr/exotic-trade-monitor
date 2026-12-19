-- raw_virion_ncbi_accession

SELECT
    CAST("AssocID" AS BIGINT) AS assoc_id,
    "NCBIAccession" AS ncbi_accession
FROM {{ source('src_virion', 'ncbi_accession') }}
