WITH observations AS (
    SELECT
        *,
        CAST(TRY_STRPTIME(time_period, '%Y-%m') AS DATE) AS mois
    FROM {{ ref('raw_eurostat_hs6_mensuel') }}
)

SELECT
    'DS-059341' AS source_dataset,
    reporter_code AS declarant_code,
    reporter AS declarant,
    partner AS partenaire,
    product_code,
    product,
    flow_code,
    mois,
    CASE flow_code
        WHEN '1' THEN reporter
        WHEN '2' THEN partner
    END AS pays_importateur,
    CASE flow_code
        WHEN '1' THEN partner
        WHEN '2' THEN reporter
    END AS pays_exportateur,
    CASE WHEN flow_code = '1' THEN reporter_code END AS pays_importateur_code,
    CASE WHEN flow_code = '2' THEN reporter_code END AS pays_exportateur_code,
    valeur_en_euros,
    quantite_en_kg,
    {{ eurostat_niveau_partenaire('partner') }} AS niveau_partenaire,
    YEAR(mois) AS annee,
    pays_dans_ue AS declarant_dans_ue,
    api_updated,
    extracted_at
FROM observations
