#!/usr/bin/env bash
# Local development runner. Uses saw_dss.settings_local, which loads the
# gitignored .env file and leaves saw_dss.settings (production) untouched.
#
#   ./dev.sh runserver
#   ./dev.sh migrate
#   ./dev.sh createsuperuser
#   ./dev.sh check
set -o errexit

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

export DJANGO_SETTINGS_MODULE=saw_dss.settings_local

if [ -n "${VIRTUAL_ENV:-}" ]; then
    PYTHON="$VIRTUAL_ENV/bin/python"
elif [ -x "$APP_DIR/.venv/bin/python" ]; then
    PYTHON="$APP_DIR/.venv/bin/python"
else
    PYTHON="python3"
fi

exec "$PYTHON" manage.py "$@"
