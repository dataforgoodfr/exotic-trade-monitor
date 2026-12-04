-- raw_speciesplus_eu_decisions

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_eu_decisions.csv',
    header = true
)
