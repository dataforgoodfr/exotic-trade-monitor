-- raw_speciesplus_distribution_references

SELECT *
FROM read_csv_auto(
    'input_sources/speciesplus/last_version/tb_distribution_references.csv',
    header = true
)
