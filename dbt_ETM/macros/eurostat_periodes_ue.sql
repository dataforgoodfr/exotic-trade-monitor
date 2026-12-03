{% macro eurostat_periodes_ue() %}
-- Dates d'adhésion inclusives ; date de sortie exclusive.
-- Source : https://www.consilium.europa.eu/en/policies/how-enlargement-works/timeline-accession-eu-member-states/
SELECT * FROM (
    VALUES
        ('AT', DATE '1995-01-01', NULL::DATE),
        ('BE', DATE '1958-01-01', NULL::DATE),
        ('BG', DATE '2007-01-01', NULL::DATE),
        ('HR', DATE '2013-07-01', NULL::DATE),
        ('CY', DATE '2004-05-01', NULL::DATE),
        ('CZ', DATE '2004-05-01', NULL::DATE),
        ('DK', DATE '1973-01-01', NULL::DATE),
        ('EE', DATE '2004-05-01', NULL::DATE),
        ('FI', DATE '1995-01-01', NULL::DATE),
        ('FR', DATE '1958-01-01', NULL::DATE),
        ('DE', DATE '1958-01-01', NULL::DATE),
        ('GR', DATE '1981-01-01', NULL::DATE),
        ('HU', DATE '2004-05-01', NULL::DATE),
        ('IE', DATE '1973-01-01', NULL::DATE),
        ('IT', DATE '1958-01-01', NULL::DATE),
        ('LV', DATE '2004-05-01', NULL::DATE),
        ('LT', DATE '2004-05-01', NULL::DATE),
        ('LU', DATE '1958-01-01', NULL::DATE),
        ('MT', DATE '2004-05-01', NULL::DATE),
        ('NL', DATE '1958-01-01', NULL::DATE),
        ('PL', DATE '2004-05-01', NULL::DATE),
        ('PT', DATE '1986-01-01', NULL::DATE),
        ('RO', DATE '2007-01-01', NULL::DATE),
        ('SK', DATE '2004-05-01', NULL::DATE),
        ('SI', DATE '2004-05-01', NULL::DATE),
        ('ES', DATE '1986-01-01', NULL::DATE),
        ('SE', DATE '1995-01-01', NULL::DATE),
        ('GB', DATE '1973-01-01', DATE '2020-02-01')
) AS periodes_ue (pays_code, debut_ue, fin_ue)
{% endmacro %}
