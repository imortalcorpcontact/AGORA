#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_ROOT="${AGORA_WEB_ROOT:-/var/www/agora}"

if [[ ! -x "$ROOT/backend/.venv/bin/python" ]]; then
  echo "Environnement Python backend introuvable : $ROOT/backend/.venv/bin/python" >&2
  exit 1
fi

# Read the exact paths and public URL used by the running FastAPI settings,
# including values from backend/.env.
SETTINGS_OUTPUT="$(
  cd "$ROOT/backend"
  .venv/bin/python - <<'PY'
from pathlib import Path
from agora_api.settings import settings

mobile_dir = settings.mobile_update_dir
if not mobile_dir.is_absolute():
    mobile_dir = (Path.cwd() / mobile_dir).resolve()
print(settings.public_web_url.rstrip("/"))
print(mobile_dir)
PY
)"

mapfile -t SETTINGS <<< "$SETTINGS_OUTPUT"
PUBLIC_WEB_URL="${SETTINGS[0]:-}"
MOBILE_UPDATE_DIR="${SETTINGS[1]:-}"

case "$PUBLIC_WEB_URL" in
  https://*) ;;
  *)
    echo "AGORA_PUBLIC_WEB_URL doit être défini dans backend/.env avec l'URL HTTPS publique du site." >&2
    echo "Valeur actuellement chargée : ${PUBLIC_WEB_URL:-<vide>}" >&2
    exit 1
    ;;
esac

if [[ -z "$MOBILE_UPDATE_DIR" ]]; then
  echo "AGORA_MOBILE_UPDATE_DIR est vide dans la configuration backend." >&2
  exit 1
fi

echo "1/3 — Construction du site AGORA"
npm --prefix "$ROOT/web" run build
test -f "$ROOT/web/dist/index.html"

echo "2/3 — Déploiement du site vers $WEB_ROOT"
sudo install -d -m 0755 "$WEB_ROOT"
sudo rsync -a --delete "$ROOT/web/dist/" "$WEB_ROOT/"

echo "3/3 — Publication de la même interface pour Android"
sudo install -d -m 0755 "$MOBILE_UPDATE_DIR"
sudo python3 "$ROOT/scripts/publish_mobile_update.py" \
  --dist "$ROOT/web/dist" \
  --target-dir "$MOBILE_UPDATE_DIR"

echo
echo "Déploiement terminé."
echo "Site : $PUBLIC_WEB_URL"
echo "L'APK avec Capacitor Updater téléchargera l'interface au prochain passage en arrière-plan."
