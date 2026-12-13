WITH observations AS (
    SELECT
        'DS-045409' AS source_dataset,
        reporter_code AS declarant_code,
        reporter AS declarant,
        NULL::VARCHAR AS partenaire_code,
        partner AS partenaire,
        product_code,
        product,
        flow_code,
        time_period,
        valeur_en_euros,
        "quantite_par_100kg",
        ROUND("quantite_par_100kg" * 100, 0) AS quantite_en_kg,
        quantite_complementaire,
        unite_complementaire,
        pays_dans_ue AS declarant_dans_ue,
        NULL::VARCHAR AS trade_type,
        NULL::VARCHAR AS stat_procedure,
        api_updated,
        extracted_at
    FROM {{ ref('raw_eurostat_nc8_mensuel') }}

    UNION ALL

    SELECT
        'DS-059342' AS source_dataset,
        reporter_code AS declarant_code,
        NULL::VARCHAR AS declarant,
        partner_code AS partenaire_code,
        NULL::VARCHAR AS partenaire,
        product_code,
        NULL::VARCHAR AS product,
        flow_code,
        time_period,
        valeur_en_euros,
        NULL::DOUBLE AS "quantite_par_100kg",
        quantite_en_kg,
        quantite_complementaire,
        unite_complementaire,
        NULL::BOOLEAN AS declarant_dans_ue,
        trade_type,
        stat_procedure,
        NULL::TIMESTAMPTZ AS api_updated,
        extracted_at
    FROM {{ ref('raw_eurostat_nc8_elargissement_mensuel') }}

    UNION ALL

    SELECT
        'DS-059351' AS source_dataset,
        reporter_code AS declarant_code,
        NULL::VARCHAR AS declarant,
        partner_code AS partenaire_code,
        NULL::VARCHAR AS partenaire,
        product_code,
        NULL::VARCHAR AS product,
        flow_code,
        time_period,
        valeur_en_euros,
        NULL::DOUBLE AS "quantite_par_100kg",
        quantite_en_kg,
        quantite_complementaire,
        unite_complementaire,
        NULL::BOOLEAN AS declarant_dans_ue,
        trade_type,
        stat_procedure,
        NULL::TIMESTAMPTZ AS api_updated,
        extracted_at
    FROM {{ ref('raw_eurostat_nc8_irlande_nord_mensuel') }}
),

dates AS (
    SELECT
        *,
        (TRY_STRPTIME(time_period, '%Y-%m'))::DATE AS mois
    FROM observations
)

SELECT
    source_dataset,
    declarant_code,
    declarant,
    partenaire_code,
    partenaire,
    COALESCE(partenaire_code, partenaire) AS partenaire_identifiant,
    product_code,
    product,
    flow_code,
    mois,
    CASE flow_code
        WHEN '1' THEN declarant
        WHEN '2' THEN partenaire
    END AS pays_importateur,
    CASE flow_code
        WHEN '1' THEN partenaire
        WHEN '2' THEN declarant
    END AS pays_exportateur,
    CASE flow_code
        WHEN '1' THEN declarant_code
        WHEN '2' THEN partenaire_code
    END AS pays_importateur_code,
    CASE flow_code
        WHEN '1' THEN partenaire_code
        WHEN '2' THEN declarant_code
    END AS pays_exportateur_code,
    valeur_en_euros,
    "quantite_par_100kg",
    quantite_en_kg,
    CASE WHEN unite_complementaire = 'p/st' THEN quantite_complementaire END AS quantite_en_unites,
    quantite_complementaire,
    unite_complementaire,
    {{ eurostat_niveau_partenaire('partenaire', 'partenaire_code') }} AS niveau_partenaire,
    YEAR(mois) AS annee,
    declarant_dans_ue,
    trade_type,
    stat_procedure,
    api_updated,
    extracted_at
FROM dates
