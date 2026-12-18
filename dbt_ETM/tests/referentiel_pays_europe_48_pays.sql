SELECT COUNT(*) AS nombre_de_pays
FROM {{ ref('referentiel_pays_europe') }}
HAVING COUNT(*) != 48
