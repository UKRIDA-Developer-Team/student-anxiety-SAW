#!/usr/bin/env bash
# Deploy variant for the "turudulu" server.
#
# Unlike deploy/deploy.sh, this script reads the environment from an external
# file (default /etc/turudulu.env) and restarts turudulu.service instead of
# saw-dss.service. Run it with sudo from the repository root:
#
#   sudo ./deploy/deploy-turudulu.sh
#
# Optional overrides:
#   SERVICE_NAME=turudulu.service
#   ENV_FILE=/etc/turudulu.env
#   SKIP_PULL=1        # skip git pull
#   SKIP_INSTALL=1     # skip pip/tailwind
#   CF_ZONE_ID / CF_API_TOKEN  # purge Cloudflare cache after deploy
#
# The script loads ENV_FILE before running manage.py, so settings.py sees the
# same SECRET_KEY, DATABASE_URL, DEBUG, etc. as the systemd service.
set -o errexit
set -o nounset
set -o pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

SERVICE_NAME="${SERVICE_NAME:-turudulu.service}"
ENV_FILE="${ENV_FILE:-/etc/turudulu.env}"
PYTHON="$APP_DIR/.venv/bin/python"

log() { printf '\n==> %s\n' "$*"; }

if [ ! -x "$PYTHON" ]; then
    echo "ERROR: $PYTHON not found. Create the virtualenv first." >&2
    exit 1
fi

if [ ! -r "$ENV_FILE" ]; then
    echo "ERROR: cannot read $ENV_FILE. Run this script with sudo." >&2
    exit 1
fi

# Load the same variables systemd passes to the service.
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

# Prefer the checkout owner: that is the account that can write the repo and
# where pip/npm caches belong. Fall back to the unit's User= when unknown.
SERVICE_USER="$(systemctl show "$SERVICE_NAME" -p User --value 2>/dev/null || true)"
REPO_OWNER="$(stat -c '%U' "$APP_DIR" 2>/dev/null || true)"
RUN_USER="${REPO_OWNER:-${SERVICE_USER:-root}}"
RUN_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6 2>/dev/null || true)"
RUN_HOME="${RUN_HOME:-/home/$RUN_USER}"

# Run commands that modify the checkout/staticfiles as the repo owner so a
# later deploy does not fail on root-owned files. HOME is switched so pip/npm
# caches do not land in /root.
as_repo_user() {
    if [ "$(id -u)" -eq 0 ] && [ "$RUN_USER" != "root" ] \
        && command -v runuser >/dev/null 2>&1; then
        runuser -u "$RUN_USER" --preserve-environment -- \
            env HOME="$RUN_HOME" "$@"
    else
        "$@"
    fi
}

if [ "${SKIP_PULL:-0}" != "1" ]; then
    log "Pulling latest code"
    as_repo_user git pull --ff-only
fi

if [ "${SKIP_INSTALL:-0}" != "1" ]; then
    log "Installing Python dependencies"
    as_repo_user "$PYTHON" -m pip install --upgrade pip
    as_repo_user "$PYTHON" -m pip install -r requirements.txt

    log "Building Tailwind CSS"
    if ! as_repo_user "$PYTHON" manage.py tailwind build; then
        echo "WARNING: tailwind build failed - continuing with existing CSS" >&2
    fi
fi

log "Collecting static files"
as_repo_user "$PYTHON" manage.py collectstatic --no-input

log "Applying database migrations"
as_repo_user "$PYTHON" manage.py migrate --noinput

STATIC_ROOT="$(
    as_repo_user "$PYTHON" - <<'PY'
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "saw_dss.settings")
import django

django.setup()
from django.conf import settings

print(settings.STATIC_ROOT)
PY
)"

if [ -f "$STATIC_ROOT/staticfiles.json" ]; then
    log "Static root: $STATIC_ROOT"
    grep -o '"js/admin_dashboard.js": "[^"]*"' "$STATIC_ROOT/staticfiles.json" || true
fi

# collectstatic only helps if nginx serves the same directory. Catch the
# common /srv vs /opt mismatch before it turns into a 404 for hashed assets.
if command -v nginx >/dev/null 2>&1; then
    NGINX_STATIC_ALIAS="$(
        nginx -T 2>/dev/null | awk '
            /location[[:space:]]+\/static\// { inside = 1 }
            inside && /alias[[:space:]]/ { print $2; exit }
        ' || true
    )"
    if [ -n "$NGINX_STATIC_ALIAS" ]; then
        log "Nginx /static/ alias: $NGINX_STATIC_ALIAS"
        if [ "${NGINX_STATIC_ALIAS%/}" != "${STATIC_ROOT%/}" ]; then
            echo "WARNING: nginx /static/ alias and STATIC_ROOT differ." >&2
            echo "         collectstatic wrote to: $STATIC_ROOT" >&2
            echo "         nginx serves:          $NGINX_STATIC_ALIAS" >&2
            echo "         New hashed assets will 404 until these match." >&2
        fi
    fi
fi

log "Restarting $SERVICE_NAME"
if systemctl cat "$SERVICE_NAME" >/dev/null 2>&1; then
    systemctl restart "$SERVICE_NAME"
else
    echo "WARNING: unit $SERVICE_NAME not found; restart skipped" >&2
fi

if [ -n "${CF_ZONE_ID:-}" ] && [ -n "${CF_API_TOKEN:-}" ]; then
    log "Purging Cloudflare cache"
    curl -fsS -X POST \
        "https://api.cloudflare.com/client/v4/zones/$CF_ZONE_ID/purge_cache" \
        -H "Authorization: Bearer $CF_API_TOKEN" \
        -H "Content-Type: application/json" \
        --data '{"purge_everything":true}' >/dev/null
    echo "Cloudflare cache purged."
else
    echo "Cloudflare purge skipped (set CF_ZONE_ID and CF_API_TOKEN to enable)."
fi

log "Deploy complete"
