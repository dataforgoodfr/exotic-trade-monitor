-- raw_speciesplus

SELECT
    full_name,
    author_year,
    rank,
    name_status,
    cites_listing,
    eu_listing,
    higher_taxa_kingdom,
    higher_taxa_phylum,
    higher_taxa_class,
    higher_taxa_order,
    higher_taxa_family,
    CAST(id AS BIGINT) AS id,
    CAST(updated_at AS TIMESTAMP) AS updated_at,
    CAST(active AS BOOLEAN) AS active
FROM {{ source('src_speciesplus_taxon_concepts', 'taxon_concepts') }}
