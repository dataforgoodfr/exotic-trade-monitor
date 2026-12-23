# Eurostat — Suivre les catégories malgré les changements de codes

Proposition pour l’[issue #84](https://github.com/dataforgoodfr/exotic-trade-monitor/issues/84).

## TLDR

- Collecter tous les codes produits des familles **`0106`, `0301` et `0407`**.
- Laisser les PO définir dans **Google Sheets** les catégories et les codes qui leur correspondent, avec leurs dates de validité.
- Synchroniser ce référentiel dans **Cellar**. Dans **dbt**, rattacher les échanges aux catégories **avant l’enrichissement géographique `_pays`** ; contrôler séparément les changements de codes.

## Ce qu’on collecte

Les trois préfixes remplaceront les 13 codes NC8 actuellement définis dans [config.yaml](../../config.yaml).

| Préfixe | Produits |
| --- | --- |
| `0106` | Autres animaux vivants |
| `0301` | Poissons vivants |
| `0407` | Œufs d’oiseaux en coquilles |

La collecte reste indépendante des décisions des PO. Les échanges NC8 et HS6 restent séparés ; leurs volumes ne doivent pas être additionnés pour mesurer les échanges commerciaux.

## Schéma proposé

```mermaid
%%{init: {"theme": "base", "themeVariables": {"fontSize": "18px", "fontFamily": "Arial, sans-serif", "textColor": "#111827", "lineColor": "#475569", "edgeLabelBackground": "#FFFFFF", "clusterBkg": "#F8FAFC", "clusterBorder": "#64748B", "titleColor": "#111827"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 55, "htmlLabels": false, "padding": 24}}}%%
flowchart TD
    subgraph TELECHARGEMENT["Téléchargement des échanges"]
        Y["ingestion/config.yaml<br/>Préfixes HS4<br/>0106, 0301, 0407"] -->|Périmètre configuré| C
        A["Eurostat · API et archives"] --> C["Python · Collecte<br/>par préfixes HS4"]
        C --> E["Cellar · Échanges bruts"]
    end

    subgraph REFERENTIELS["Référentiels et validation PO"]
        B["Eurostat · Référentiels<br/>CN.txt<br/>CN8-PRED-SUCC.txt"] --> D["Python · Synchronisation<br/>des nomenclatures"]
        D --> G["Cellar · Nomenclatures<br/>versionnées"]
        G --> H["dbt · Validités<br/>et correspondances officielles"]

        P["PO · Google Sheets<br/>Catégories et codes produits<br/>Décisions datées"] --> S["Python · Lire et valider<br/>Archiver puis publier<br/>les référentiels internes"]
        S --> T["Cellar · Versions<br/>du référentiel métier"]
        H --> L
        L --> V["Changements à examiner<br/>Validation PO obligatoire<br/>Interface Metabase envisagée"]
        V -.->|Décisions validées| P
    end

    T --> U["dbt · Mappings produits<br/>validés par les PO"]
    U --> L["dbt · Contrôle des changements<br/>concernant les codes suivis"]
    U --> J


    GP["dbt · raw puis int géographiques<br/>CSV Cellar déposés manuellement"]
    E --> F1["dbt raw Eurostat"]
    F1 --> F2["dbt intermediate<br/>Échanges NC8 et HS6 séparés"]
    F2 --> J["dbt · Rattachement métier<br/>par source, nomenclature,<br/>code et mois"]

    J --> GEOJOIN
    GP --> GEOJOIN["dbt · Modèles Eurostat _pays"]
    GEOJOIN --> K["Modèles d’analyse"]

    classDef external fill:#E5E7EB,stroke:#64748B,color:#111827
    classDef python fill:#DBEAFE,stroke:#2563EB,color:#111827
    classDef files fill:#FEF3C7,stroke:#D97706,color:#111827
    classDef dbt fill:#FFE4D6,stroke:#EA580C,color:#111827
    classDef human fill:#DCFCE7,stroke:#16A34A,color:#111827
    classDef usage fill:#F3E8FF,stroke:#9333EA,color:#111827
    class A,B external
    class C,D,S python
    class Y,E,G,T files
    class F1,F2,GP,GEOJOIN,H,U,J dbt
    class P human
    class K,L,V usage
```

## Comment ça fonctionne

1. **Les PO maintiennent les catégories dans Google Sheets.** Chaque correspondance précise la source, la nomenclature, le code produit, la catégorie et les dates de validité. Les codes restent au format texte pour conserver les zéros initiaux.
2. **GitHub Actions synchronise le référentiel vers Cellar.** Le script valide les données et sauvegarde la version précédente avant de la remplacer. Une mise à jour du référentiel peut être lancée sans télécharger à nouveau les échanges.
3. **Python synchronise les nomenclatures Eurostat.** `CN.txt` fournit les codes, libellés et validités ; `CN8-PRED-SUCC.txt` relie les anciens et nouveaux codes.
4. **dbt signale les changements concernant les codes du référentiel interne.** Remplacement, scission ou changement de définition : les PO examinent le cas et enregistrent leur décision dans Sheets. Metabase est envisagé pour consulter les cas. Aucune correspondance métier n’est validée automatiquement.
5. **dbt rattache les échanges aux catégories**, uniquement à partir des correspondances validées, selon la source, la nomenclature, le code et le mois de l’échange.
6. **Les modèles `_pays` enrichissent ensuite ces échanges avec les pays harmonisés**, à partir de `int_pays_codes`. Les codes et libellés géographiques bruts sont conservés lors du rattachement métier, sans multiplier les lignes. Les deux CSV géographiques restent déposés **manuellement dans Cellar**.

**Ordre des traitements :** échanges NC8/HS6 → rattachement métier → modèles `_pays` → modèles d’analyse. Le contrôle des changements de codes reste indépendant de cet ordre.

Si un code lié à une catégorie passe hors des trois préfixes collectés, le contrôle doit le signaler, même sans échange disponible. Après validation PO, il faudra adapter la collecte et récupérer les périodes manquantes.

## Ce que ça change

Une correction de catégorie pourra s’appliquer aux échanges déjà stockés par une reconstruction dbt. Il faudra collecter l’historique manquant pour les produits ajoutés au périmètre. Une correspondance entre codes ne garantit pas que les séries restent comparables : les PO devront confirmer cette continuité ou signaler une rupture.

Le benchmark 2025 estime le nouveau périmètre à **267 520 lignes et 85 Mo de CSV**, contre **105 659 lignes et 30 Mo** pour la sélection actuelle. Ces chiffres mesurent le stockage des quatre jeux, qui se recouvrent.
