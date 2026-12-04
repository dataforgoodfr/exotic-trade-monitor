-- raw_speciesplus_synonyms

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_synonyms.csv',
    header = true
)
