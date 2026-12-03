-- Déclarations d'importation françaises, tous partenaires et niveaux géographiques.
SELECT *
FROM {{ ref('int_eurostat_echanges') }}
WHERE flow_code = '1' AND declarant_code = 'FR'
