-- raw_speciesplus_accepted_names

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_accepted_names.csv',
    header = true
)
