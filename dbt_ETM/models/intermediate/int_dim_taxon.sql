-- une ligne par taxon accepté Species+, référentiel unique

SELECT
    LOWER(
        TRIM(REGEXP_REPLACE(full_name, '\s+', ' ', 'g'))
    ) AS nom_norm,
    id AS taxon_id
FROM {{ ref('raw_speciesplus') }}
WHERE
    name_status = 'A'
    AND active = true
