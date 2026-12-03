-- Composition de l'UE au mois de l'observation, y compris les changements en cours d'année.
SELECT
    frequence,
    time_period,
    mois,
    annee,
    declarant_code,
    declarant,
    partenaire,
    niveau_partenaire,
    pays_importateur,
    pays_exportateur,
    pays_importateur_code,
    pays_exportateur_code,
    flow_code,
    flow,
    product_code,
    product,
    unite_complementaire,
    valeur_en_euros,
    "quantite_par_100kg",
    quantite_complementaire,
    declarant_dans_ue,
    declarant_debut_ue,
    declarant_fin_ue,
    api_updated,
    extracted_at
FROM {{ ref('int_eurostat_echanges') }}
WHERE flow_code = '1' AND declarant_dans_ue IS TRUE
