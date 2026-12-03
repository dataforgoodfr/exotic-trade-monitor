WITH bornes AS (
    -- La cohorte ne se réduit pas à la période d'un éventuel CSV de test depuis 2023.
    SELECT
        DATE '{{ var("eurostat_debut_cohorte_ue", "2013-01-01") }}' AS debut,
        MAX(mois) AS fin
    FROM {{ ref('int_eurostat_echanges') }}
)

SELECT echanges.*
FROM {{ ref('int_eurostat_echanges') }} AS echanges
CROSS JOIN bornes
WHERE
    echanges.flow_code = '1'
    AND echanges.declarant_dans_ue IS TRUE
    AND echanges.mois BETWEEN bornes.debut AND bornes.fin
    AND echanges.declarant_debut_ue <= bornes.debut
    AND (echanges.declarant_fin_ue IS NULL OR echanges.declarant_fin_ue > bornes.fin)
