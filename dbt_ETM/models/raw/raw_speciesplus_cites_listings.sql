-- raw_speciesplus_cites_listings

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_cites_listings.csv',
    header = true
)
