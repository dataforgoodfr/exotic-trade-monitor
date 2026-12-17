# Charge les variables nécessaires à OpenTofu depuis Clever Cloud (bash / zsh).

ORG=orga_16494a30-6ce4-48aa-9935-67968648267d
TF_STATE_CELLAR=addon_e0fcb99e-7f39-45a3-83ee-883992210f90
METABASE_APP=app_261ae440-b203-4f58-9831-60ebf31a82dd

# Provider clevercloud
_profile=$(jq -c '.profiles[0]' ~/.config/clever-cloud/clever-tools.json)
export CC_OAUTH_TOKEN="$(printf '%s' "$_profile" | jq -r .token)"
export CC_OAUTH_SECRET="$(printf '%s' "$_profile" | jq -r .secret)"
export CC_ORGANISATION="$ORG"

# Backend S3
_cellar=$(clever addon env "$TF_STATE_CELLAR" -F json)
export AWS_ACCESS_KEY_ID="$(printf '%s' "$_cellar" | jq -r .CELLAR_ADDON_KEY_ID)"
export AWS_SECRET_ACCESS_KEY="$(printf '%s' "$_cellar" | jq -r .CELLAR_ADDON_KEY_SECRET)"

# Secrets Metabase
_appenv=$(clever env --app "$METABASE_APP" -F json)
export TF_VAR_mb_session_secret="$(printf '%s' "$_appenv" | jq -r '.env[] | select(.name=="MB_SESSION_SECRET_KEY") | .value')"
export TF_VAR_mb_encryption_secret="$(printf '%s' "$_appenv" | jq -r '.env[] | select(.name=="MB_ENCRYPTION_SECRET_KEY") | .value')"

# Pas de variables locales hors fonction en POSIX : on nettoie à la main
unset ORG TF_STATE_CELLAR METABASE_APP _profile _cellar _appenv

echo "OpenTofu env chargé !"
