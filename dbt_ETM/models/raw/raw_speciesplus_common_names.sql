-- raw_speciesplus_common_names

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_common_names.csv',
    header = true
)
