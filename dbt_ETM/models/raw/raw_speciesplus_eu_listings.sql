-- raw_speciesplus_eu_listings

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_eu_listings.csv',
    header = true
)
