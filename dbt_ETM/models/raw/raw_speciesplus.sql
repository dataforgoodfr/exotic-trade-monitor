-- raw_speciesplus

SELECT
    id,
    full_name,
    author_year,
    rank,
    name_status,
    active,
    updated_at,
    kingdom,
    phylum,
    class,
    "order",
    family,
    common_names,
    cites_listing,
    cites_appendices,
    eu_listing,
    eu_annexes
FROM {{ source('src_speciesplus', 'taxon_concepts') }}
