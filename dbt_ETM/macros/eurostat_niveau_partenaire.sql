{% macro eurostat_niveau_partenaire(libelle, code='NULL') %}
CASE
    WHEN {{ libelle }} = 'Tous les pays du monde' THEN 'monde'
    WHEN {{ libelle }} LIKE 'Intra-UE%' OR {{ libelle }} LIKE 'Extra-UE%' THEN 'agregat_ue'
    WHEN {{ libelle }} LIKE 'Intra-zone euro%' OR {{ libelle }} LIKE 'Extra-zone euro%' THEN 'agregat_zone_euro'
    WHEN
        {{ code }} IN ('QP', 'QQ', 'QR', 'QS', 'QU', 'QV', 'QW', 'QX', 'QY', 'QZ', 'EU')
        OR {{ libelle }} = 'Haute mer'
        OR {{ libelle }} LIKE 'Avitaillement et soutage%'
        OR {{ libelle }} LIKE 'Pays et territoires non %'
        THEN 'categorie_speciale'
    WHEN {{ code }} IS NOT NULL THEN
        CASE
            WHEN REGEXP_FULL_MATCH({{ code }}, '[A-Z]{2}') THEN 'pays_ou_territoire'
            ELSE 'non_classe'
        END
    WHEN {{ libelle }} IS NOT NULL THEN 'pays_ou_territoire'
    ELSE 'non_classe'
END
{% endmacro %}
