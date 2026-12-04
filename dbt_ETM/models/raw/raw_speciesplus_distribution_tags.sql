-- raw_speciesplus_distribution_tags

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_distribution_tags.csv',
    header = true
)
