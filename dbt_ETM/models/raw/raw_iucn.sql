-- raw_iucn

SELECT
    iucn_scientific_name,
    assessment_date,
    assessment_scopes,
    categorie_uicn,
    CAST(taxon_sis_id AS INTEGER) AS taxon_sis_id,
    CAST(assessment_id AS INTEGER) AS assessment_id,
    TRY_CAST(assessment_year AS INTEGER) AS assessment_year,
    CAST(assessment_latest AS BOOLEAN) AS assessment_latest,
    CAST(possibly_extinct AS BOOLEAN) AS possibly_extinct,
    CAST(possibly_extinct_in_the_wild AS BOOLEAN) AS possibly_extinct_in_the_wild,
    CAST(source_page AS INTEGER) AS source_page
FROM {{ source('src_iucn', 'iucn_species') }}
