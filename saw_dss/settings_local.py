"""Local development settings for the SAW DSS.

The root ``.env`` file is the only configuration source in development: it is
loaded immediately and overwrites anything inherited from the shell. The
production settings module is then imported unchanged, so dev and production
share exactly the same settings definitions.

Usage (the wrapper sets DJANGO_SETTINGS_MODULE for you)::

    ./dev.sh runserver
    ./dev.sh migrate
    ./dev.sh createsuperuser
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

# Load the root .env first and let it win over variables inherited from the
# shell. All keys (DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS, empty DATABASE_URL, ...)
# live in .env, so there is no second set of defaults to keep in sync.
environ.Env.read_env(BASE_DIR / ".env", overwrite=True)

from .settings import *  # noqa: F401,F403,E402
