# Infra as code

le dossier infra contient la description de l'infrastructure necessaire au projet.

## Creation initiale

La description à été initialisée par un import de l'infrastructure créee via la console Clever Cloud. Les commandes suivantes ont permi de générer une bonne partie des fichiers :

Récupération des composants existants

```sh
tofu init

clever features enable terraform
clever terraform generate --org "Code animal x D4G" > imports.tf
```

Génération des resources

```sh
tofu plan -generate-config-out=generated.tf
```

## Authentification

### Variables

Un certain nombre de variables sont nécessaires à l'authentification sur le backend open tofu dans Clever cloud ainsi qu'au provider et à l'execution du plan / apply:

- les clés CC_OAUTH_TOKEN et CC_OAUTH_SECRET pour l'authentification à clever cloud (stockés dans la config en local si vous avez installé le CLI clever puis `clever login`)
- l'organisation Clever cloud cible CC_ORGANISATION (orga_...)
- les clés du cellar CC dédié au state AWS_ACCESS_KEY_ID et AWS_SECRET_ACCESS_KEY
- les secrets Metabase qui sont nécessaires au plan TF_VAR_mb_session_secret et TF_VAR_mb_encryption_secret issues des secrets courrants de Metabase (MB_SESSION_SECRET_KEY et MB_ENCRYPTION_SECRET_KEY : /!\ ne pas changer sinon on casse l'accès aux sessions et a la config actuelle /!\)

### Prérequis

- clever cli installé et loggué (`clever login`)
- jq installé (pour extraire les variables d'env des json CC retournés par le cli clever)

### Etapes

Depuis la racine du repo :

```sh
cd infra
source env.sh
tofu init # seulement la premiere fois
tofu plan
```

## Mise à jour

La mise à jour doit passer par des étapes successives :

- Mise à jour de l'état souhaité dans les fichiers TF
- `tofu validate` pour vérifier que les fichiers sont valides
- `tofu plan -out=xxx.tfplan` pour sortir le plan d'application de l'état souhaité sur Clever cloud (lister les ajouts / changes / suppressions qui s'appliqueront si le plan est exécuté)
- `tofu apply xxx.tfplan` pour executer le plan

Lors de la création du plan, les variables qui portent les secrets doivent etre fournies (on ne peux pas les laisser en clair dans la configuration). Voir la partie "Authentification" plus haut.

Utilisez `tofu fmt` pour formatter les fichiers de declaration tf avant un commit sur le repo.

## Automatisation

Pour le moment le provionning de l'infrastructure ne fait pas l'objet d'une automatisation via GitHub actions. Ca peut venir. A ce moment là les secrets seront enregistrés dans le repo Github et le workflow portera les etapes de verifications successives, le plan et l'apply après approbation du plan.

## Doc

[Documentation Clever Cloud](https://www.clever.cloud/developers/doc/tools/terraform/)
