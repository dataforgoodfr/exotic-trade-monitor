# Gestion des changements de codes NC8 — proposition

**Discussion technique et métier | Issue [#84](https://github.com/dataforgoodfr/exotic-trade-monitor/issues/84)**

## 1. Contexte

Nous collectons les données Eurostat depuis 2013 à partir de 13 codes NC8 fixés dans `ingestion/config.yaml`.

La nomenclature évolue chaque année : des codes peuvent être remplacés, divisés, fusionnés ou changer de définition. Cela peut entraîner :

- **Collecte :** des données manquantes si les nouveaux codes ne sont pas collectés.
- **Analyse :** des comparaisons incorrectes si le périmètre d'un code a changé.

L'issue #84 demande de pouvoir retrouver les échanges d'une même catégorie au fil du temps, quel que soit le code utilisé.

**Question pour la réunion :** comment adapter notre ingestion pour sélectionner automatiquement les bons codes en fonction de la période demandée ?

## 2. Proposition

Utiliser les deux référentiels officiels Eurostat :

| Référentiel | Contenu |
| --- | --- |
| [CN.txt](https://ec.europa.eu/eurostat/api/dissemination/files?file=comext/COMEXT_METADATA/CLASSIFICATIONS_AND_RELATIONS/CLASSIFICATIONS/ENGLISH/CN.txt) | Codes, libellés et dates de validité |
| [CN8-PRED-SUCC.txt](https://ec.europa.eu/eurostat/api/dissemination/files?file=comext/COMEXT_METADATA/CLASSIFICATIONS_AND_RELATIONS/RELATIONS/CN8-PRED-SUCC.txt) | Correspondances entre anciens et nouveaux codes |

La pipeline utilise déjà CN.txt pour gérer la validité des codes et les unités complémentaires. On pourrait étendre cette logique pour déterminer les codes à collecter à chaque période.

Attention : une correspondance entre deux codes ne signifie pas forcément qu'ils désignent les mêmes produits.

## 3. Exemples hypothétiques — janvier 2027

Les changements et nouveaux codes présentés ci-dessous sont fictifs.

### Cas 1 — Un code est remplacé

| Jusqu'au 31/12/2026 | À partir du 01/01/2027 |
| --- | --- |
| `03011100` — Poissons d'ornement d'eau douce vivants | `03011101` — Poissons d'ornement d'eau douce vivants |

- **Collecte :** utiliser l'ancien code jusqu'à décembre 2026 et le nouveau à partir de janvier 2027.
- **Analyse :** la série reste comparable si la définition est identique.

### Cas 2 — Un code est divisé en deux

| Jusqu'au 31/12/2026 | À partir du 01/01/2027 |
| --- | --- |
| `01064900` — Insectes vivants hors abeilles | `01064910` — Papillons vivants |
| | `01064990` — Autres insectes vivants hors abeilles et papillons |

- **Collecte :** collecter les deux nouveaux codes après validation.
- **Analyse :** leur somme reste comparable à l'ancien total si le périmètre est identique. Impossible d'isoler les papillons avant 2027.

### Cas 3 — Le code reste identique mais sa définition change

| Jusqu'au 31/12/2026 | À partir du 01/01/2027 |
| --- | --- |
| `01061200` — Cétacés, siréniens et pinnipèdes vivants | `01061200` — Cétacés et siréniens vivants |
| | `01061999` — Autres mammifères vivants, dont pinnipèdes |

- **Collecte :** signaler le changement aux PO avant d'ajouter le nouveau code.
- **Analyse :** additionner les deux codes en 2027 inclurait d'autres mammifères ; la série n'est plus directement comparable.

## 4. Architecture proposée

Le schéma distingue le module Eurostat NC8 existant et les composants à ajouter pour gérer les changements de codes. La flèche en pointillés représente la sélection statique actuelle.

```mermaid
flowchart TD
    subgraph EXISTANT["Ingestion Eurostat NC8 — module existant"]
        X["Eurostat : API et archives des échanges"]
        D["Configuration YAML : codes fixes<br/>Paramètres : période demandée"]
        H["Python : collecte Eurostat"]
        I["Stockage : fichiers bruts des échanges"]
        R1["Modèles dbt raw :<br/>NC8 mensuel, élargissement et Irlande du Nord"]
        N["Modèle dbt intermediate existant :<br/>int_eurostat_echanges_nc8"]

        D -.->|Sélection statique actuelle| H
        H --> I --> R1 --> N
    end

    subgraph NOUVEAU["Gestion des changements de codes NC8 — proposition issue 84"]
        A["Eurostat : CN.txt et CN8-PRED-SUCC.txt"]
        B["Python : synchroniser les référentiels"]
        C["Python : détecter les changements"]
        F["Intervention humaine : validation PO"]
        G["Configuration versionnée : décisions métier"]
        E["Python : sélectionner les codes par période"]
        J["Stockage : fichiers bruts des référentiels"]
        R2["dbt source / raw : référentiels NC8"]
        S["Modèles dbt intermediate : normalisation des référentiels"]
        L["Modèle dbt intermediate : historique des correspondances"]

        B --> C --> E
        C -->|Cas ambigus| F --> G --> E
        B --> J --> R2 --> S
        S --> L
    end

    K["Modèle dbt intermediate : échanges enrichis"]
    M["Exploitation : analyse et recherche"]

    A --> B
    X --> H
    D -->|Codes de départ et période| E
    E -->|Sélection dynamique cible| H
    N --> K
    K --> M
    L --> M
    S --> K


    classDef external fill:#E5E7EB,stroke:#64748B,color:#111827
    classDef python fill:#DBEAFE,stroke:#2563EB,color:#172554
    classDef files fill:#FEF3C7,stroke:#D97706,color:#451A03
    classDef dbt fill:#FFE4D6,stroke:#EA580C,color:#431407
    classDef human fill:#F3E8FF,stroke:#9333EA,color:#3B0764
    classDef usage fill:#DCFCE7,stroke:#16A34A,color:#14532D
    class A,X external
    class B,C,E,H python
    class D,G,I,J files
    class R1,R2,S,K,L,N dbt
    class F human
    class M usage
```

**Légende :** gris = Eurostat ; bleu = Python ; jaune = configuration ou stockage ; orange = dbt ; violet = validation PO ; vert = analyse.

- **Python :** synchroniser les référentiels, détecter les changements et déterminer les codes à collecter pour chaque période.
- **Raw :** conserver les fichiers Eurostat d'origine.
- **Intermediate :** retrouver les définitions et correspondances historiques, puis enrichir les échanges à partir de leur code et de leur mois.
- **PO :** valider les changements de périmètre et conserver les décisions pour les prochaines collectes.

## 5. Ce que l'approche permet

- Rechercher des produits à partir de leurs codes ou libellés historiques.
- Détecter les changements de nomenclature.
- Maintenir une série continue lorsque les anciens et nouveaux codes sont équivalents et que les données sont disponibles.
- Signaler les ruptures de périmètre.

**Limite :** tous les codes associés ne sont pas forcément comparables. Il ne faut pas additionner des catégories différentes ni compter plusieurs fois le même échange.

## 6. Questions pour la réunion

- Faut-il synchroniser les référentiels à chaque collecte ou indépendamment ?
- Comment déterminer automatiquement les codes à collecter selon la période ?
- Qui valide les changements de périmètre et comment conserver ces décisions ?
- Comment gérer les données historiques manquantes et les collectes rétroactives ?
- Comment conserver les versions des référentiels et les codes utilisés pour reproduire une collecte ?
- Comment répartir les traitements entre Python et dbt, et signaler aux analystes les ruptures de séries ?
