-- raw_speciesplus

SELECT
    id,
    full_name,
    author_year,
    rank,
    name_status,
    updated_at,
    active,
    cites_listing,
    eu_listing,
    higher_taxa_kingdom,
    higher_taxa_phylum,
    higher_taxa_class,
    higher_taxa_order,
    higher_taxa_family
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_taxon_concepts.csv',
    header = true
)
