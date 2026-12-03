"""Settings used by pytest only.

``pytest-django`` imports the settings module during ``pytest_load_initial_conftests``,
i.e. *before* a root ``conftest.py`` runs, so the ``DATABASE_URL`` default has to
live in the settings module itself. Tests must never touch the remote database
configured in ``.env`` (Supabase); the environment default here points them at a
throwaway SQLite file instead. An explicit ``DATABASE_URL`` still wins.
"""

import os

# saw_dss.settings reads only the process environment (no .env file), so
# tests need safe values for the required settings. Keep them obviously fake.
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret-key-not-for-production")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
os.environ.setdefault("DATABASE_URL", "sqlite:///test.sqlite3")

# Production hardening (secure cookies, HTTPS redirects) is enabled whenever
# DEBUG is false. The test client uses plain HTTP, so leaving DEBUG unset makes
# every request redirect with 301 and hides real failures. This is test-only.
os.environ.setdefault("DJANGO_DEBUG", "True")

from .settings import *  # noqa: F401,F403,E402
