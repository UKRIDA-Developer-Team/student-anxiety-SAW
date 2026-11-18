"""Local development settings for the SAW DSS.

The production settings module (``saw_dss.settings``) deliberately reads only
the process environment. This module loads the gitignored ``.env`` file and
supplies development-friendly defaults, then inherits everything else from
the production module unchanged.

Usage (the wrapper sets DJANGO_SETTINGS_MODULE for you)::

    ./dev.sh runserver
    ./dev.sh migrate
    ./dev.sh createsuperuser

Real environment variables always win over values in ``.env``.
"""

import os
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

# django-environ does not overwrite variables that are already set, so any
# value exported by the shell takes precedence over the local .env file.
environ.Env.read_env(BASE_DIR / ".env")

# Defaults must be in os.environ *before* importing the production module:
# it computes the DEBUG-dependent security settings and the DATABASES dict
# at import time. An empty DATABASE_URL selects local SQLite (db.sqlite3).
os.environ.setdefault("DJANGO_DEBUG", "True")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
os.environ.setdefault("DATABASE_URL", "")

from .settings import *  # noqa: F401,F403,E402
