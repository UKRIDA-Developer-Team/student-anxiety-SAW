#!/usr/bin/env bash
# Local development runner. The dev branch's saw_dss/settings.py reads the
# root .env directly, so no DJANGO_SETTINGS_MODULE override is needed.
# (Plain `python manage.py ...` works too once the venv is active.)
#
#   ./dev.sh runserver
#   ./dev.sh migrate
#   ./dev.sh createsuperuser
#   ./dev.sh check
set -o errexit

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

if [ -n "${VIRTUAL_ENV:-}" ]; then
    PYTHON="$VIRTUAL_ENV/bin/python"
elif [ -x "$APP_DIR/.venv/bin/python" ]; then
    PYTHON="$APP_DIR/.venv/bin/python"
else
    PYTHON="python3"
fi

exec "$PYTHON" manage.py "$@"
