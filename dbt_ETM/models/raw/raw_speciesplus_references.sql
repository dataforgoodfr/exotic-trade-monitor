-- raw_speciesplus_references

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_references.csv',
    header = true
)
