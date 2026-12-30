# Metabase

Ce dossier contient les versions deployées sur l'application Metabase partagée par la prod et le staging.
Les versions concernent :

- Metabase
- Le driver communautaire DuckDb

## Les fichiers

- versions.env : les versions de Metabase et du driver DuckDb
- build.sh : le pre-build hook Clever Cloud qui télécharge le jar Metabase et le driver
- run.sh : le pre-run hook de Clever Cloud qui copie la base DuckDb depuis le storage au démarrage

## Montée de version

Pour monter de version, il faut vérifier la compabilité entre Metabase et le driver DuckDb qui controlle la connection à la base.
Vérifier ici les dernieres versions du driver et les versions de metabase supportées :

- [Releases du driver DuckDb](https://github.com/motherduckdb/metabase_duckdb_driver/releases)
- [Versions de Metabase supportées](https://github.com/motherduckdb/metabase_duckdb_driver/blob/main/metabase_versions.json)

Attention, c'est dans les infos de la release qu'il faut chercher la ou les versions Metabase compatibles. Le check du fichier metabase_versions.json sert simplement de garde fou.
Mettre à jour le fichier `versions.env` avec les versions adequates et vérifiées :

```sh
METABASE=0.65.10
DUCKDB_DRIVER=2.0.1.0
```

## Vérification

Etant donné que nous ne disposons pas d'un environnement de staging a proprement parler pour qualifier la compatibilité via l'infrastructure Clever Cloud, il est fortement conseillé de tester la compatibilité en local. Guidelines de test en local à completer.

## Deploiement

Push la modification du fichier de version sur une branche et créer une PR.
Lorsque la PR est validé et la branche mergée dans `main`, le workflow Github `metabase.yaml` va executer la monté de version sur l'instance.
