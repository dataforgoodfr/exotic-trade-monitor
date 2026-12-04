-- raw_speciesplus_distributions

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_distributions.csv',
    header = true
)
