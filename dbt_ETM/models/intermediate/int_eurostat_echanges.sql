WITH periodes_ue AS (
    {{ eurostat_periodes_ue() }}
),

observations AS (
    SELECT
        *,
        CAST(STRPTIME(time_period, '%Y-%m') AS DATE) AS mois
    FROM {{ ref('raw_eurostat_mensuel') }}
)

SELECT
    source_eurostat.frequence,
    source_eurostat.time_period,
    source_eurostat.mois,
    source_eurostat.reporter_code AS declarant_code,
    source_eurostat.reporter AS declarant,
    source_eurostat.partner AS partenaire,
    source_eurostat.flow_code,
    source_eurostat.flow,
    source_eurostat.product_code,
    source_eurostat.product,
    source_eurostat.unite_complementaire,
    source_eurostat.valeur_en_euros,
    source_eurostat."quantite_par_100kg",
    source_eurostat.quantite_complementaire,
    periodes_ue.debut_ue AS declarant_debut_ue,
    periodes_ue.fin_ue AS declarant_fin_ue,
    source_eurostat.api_updated,
    source_eurostat.extracted_at,
    CAST(SUBSTR(source_eurostat.time_period, 1, 4) AS INTEGER) AS annee,
    CASE
        WHEN source_eurostat.partner = 'Tous les pays du monde' THEN 'monde'
        WHEN
            source_eurostat.partner LIKE 'Intra-UE%'
            OR source_eurostat.partner LIKE 'Extra-UE%' THEN 'agregat_ue'
        WHEN
            source_eurostat.partner LIKE 'Intra-zone euro%'
            OR source_eurostat.partner LIKE 'Extra-zone euro%' THEN 'agregat_zone_euro'
        WHEN
            source_eurostat.partner = 'Haute mer'
            OR source_eurostat.partner LIKE 'Avitaillement et soutage%'
            OR source_eurostat.partner LIKE 'Pays et territoires non %'
            THEN 'categorie_speciale'
        ELSE 'pays_ou_territoire'
    END AS niveau_partenaire,
    CASE
        WHEN source_eurostat.flow_code = '1' THEN source_eurostat.reporter
        ELSE source_eurostat.partner
    END AS pays_importateur,
    CASE
        WHEN source_eurostat.flow_code = '2' THEN source_eurostat.reporter
        ELSE source_eurostat.partner
    END AS pays_exportateur,
    -- Le CSV ne contient pas le code du partenaire : seul le déclarant est codé.
    CASE WHEN source_eurostat.flow_code = '1' THEN source_eurostat.reporter_code END AS pays_importateur_code,
    CASE WHEN source_eurostat.flow_code = '2' THEN source_eurostat.reporter_code END AS pays_exportateur_code,
    -- Le référentiel dbt est la source du calcul UE, indépendamment du booléen du CSV.
    (
        source_eurostat.mois >= periodes_ue.debut_ue
        AND (periodes_ue.fin_ue IS NULL OR source_eurostat.mois < periodes_ue.fin_ue)
    ) AS declarant_dans_ue
FROM observations AS source_eurostat
LEFT JOIN periodes_ue ON source_eurostat.reporter_code = periodes_ue.pays_code
