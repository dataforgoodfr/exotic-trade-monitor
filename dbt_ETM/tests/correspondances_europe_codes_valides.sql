SELECT mappings.*
FROM {{ ref('raw_correspondances_codes_geo') }} AS mappings
WHERE mappings.en_europe = 'oui'
    AND mappings.code_referentiel IS NOT NULL
    AND NOT EXISTS (
        SELECT 1
        FROM {{ ref('raw_referentiel_pays_europe') }} AS countries
        WHERE countries.code_referentiel = mappings.code_referentiel
    )
