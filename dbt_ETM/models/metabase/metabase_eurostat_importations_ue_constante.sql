WITH bornes AS (
    -- La cohorte ne se réduit pas à la période d'un éventuel CSV de test depuis 2023.
    SELECT
        DATE '{{ var("eurostat_debut_cohorte_ue", "2013-01-01") }}' AS debut,
        MAX(mois) AS fin
    FROM {{ ref('int_eurostat_echanges') }}
)

SELECT
    echanges.frequence,
    echanges.time_period,
    echanges.mois,
    echanges.annee,
    echanges.declarant_code,
    echanges.declarant,
    echanges.partenaire,
    echanges.niveau_partenaire,
    echanges.pays_importateur,
    echanges.pays_exportateur,
    echanges.pays_importateur_code,
    echanges.pays_exportateur_code,
    echanges.flow_code,
    echanges.flow,
    echanges.product_code,
    echanges.product,
    echanges.unite_complementaire,
    echanges.valeur_en_euros,
    echanges."quantite_par_100kg",
    echanges.quantite_complementaire,
    echanges.declarant_dans_ue,
    echanges.declarant_debut_ue,
    echanges.declarant_fin_ue,
    echanges.api_updated,
    echanges.extracted_at
FROM {{ ref('int_eurostat_echanges') }} AS echanges
CROSS JOIN bornes
WHERE
    echanges.flow_code = '1'
    AND echanges.declarant_dans_ue IS TRUE
    AND echanges.mois BETWEEN bornes.debut AND bornes.fin
    AND echanges.declarant_debut_ue <= bornes.debut
    AND (echanges.declarant_fin_ue IS NULL OR echanges.declarant_fin_ue > bornes.fin)
