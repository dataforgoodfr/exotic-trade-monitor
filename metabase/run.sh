#!/bin/sh

mkdir -p data
curl -fsSL --connect-timeout 5 --max-time 300 --aws-sigv4 'aws:amz:par:s3' --user "$CELLAR_ADDON_KEY_ID:$CELLAR_ADDON_KEY_SECRET" -o data/dev.duckdb "https://$CELLAR_ADDON_HOST/duckdb/dev.duckdb" || { echo "Erreur avec la base de production"; exit 1; }
curl -fsSL --connect-timeout 5 --max-time 300 --aws-sigv4 'aws:amz:par:s3' --user "$CELLAR_STG_ADDON_KEY_ID:$CELLAR_STG_ADDON_KEY_SECRET" -o data/stg.duckdb "https://$CELLAR_STG_ADDON_HOST/duckdb-stg/dev.duckdb" || { echo "Erreur avec la base de staging, demarrage avec la prod uniquement"; rm -f data/stg.duckdb; }
