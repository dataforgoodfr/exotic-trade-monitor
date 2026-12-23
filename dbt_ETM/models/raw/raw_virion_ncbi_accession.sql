-- raw_virion_ncbi_accession

SELECT
    "AssocID" AS assoc_id,
    "NCBIAccession" AS ncbi_accession
FROM {{ source('src_virion', 'ncbi_accession') }}
