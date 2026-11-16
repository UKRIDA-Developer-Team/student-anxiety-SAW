#!/usr/bin/env bash
# Server-side update script for the SAW DSS (Debian laptop server; also
# works on the EC2 Ubuntu target).
#
# Safe to run repeatedly. Assumes the repo was cloned to the server, a .env
# file exists at the repo root, and (once) the systemd unit + nginx config
# were installed per DEPLOYMENT.md.
#
# Usage:
#   ./deploy/deploy.sh              # git pull + full build + restart
#   SKIP_PULL=1 ./deploy/deploy.sh  # skip the pull (e.g. you just pulled)
set -o errexit

# Works from any directory: the app root is one level above this script.
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

if [ "${SKIP_PULL:-0}" != "1" ]; then
    echo "==> Pulling latest code"
    git pull --ff-only
fi

echo "==> Refreshing Python environment"
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt

echo "==> Building Tailwind CSS (needs Node.js on PATH)"
if ! ./.venv/bin/python manage.py tailwind build; then
    echo "WARNING: tailwind build failed - continuing with existing CSS"
fi

echo "==> Collecting static files"
./.venv/bin/python manage.py collectstatic --no-input

echo "==> Applying database migrations"
./.venv/bin/python manage.py migrate --noinput

if systemctl is-active --quiet saw-dss 2>/dev/null || systemctl cat saw-dss >/dev/null 2>&1; then
    echo "==> Restarting saw-dss service"
    sudo systemctl restart saw-dss
fi

echo "==> Deploy complete."
