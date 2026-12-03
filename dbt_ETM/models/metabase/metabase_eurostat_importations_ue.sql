-- Composition de l'UE au mois de l'observation, y compris les changements en cours d'année.
SELECT *
FROM {{ ref('int_eurostat_echanges') }}
WHERE flow_code = '1' AND declarant_dans_ue IS TRUE
