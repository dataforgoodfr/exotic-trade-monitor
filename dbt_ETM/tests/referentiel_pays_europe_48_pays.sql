SELECT COUNT(*) AS nombre_de_pays
FROM {{ ref('raw_referentiel_pays_europe') }}
HAVING COUNT(*) != 48
