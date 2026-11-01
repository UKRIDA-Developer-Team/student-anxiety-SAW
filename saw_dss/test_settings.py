"""Settings used by pytest only.

``pytest-django`` imports the settings module during ``pytest_load_initial_conftests``,
i.e. *before* a root ``conftest.py`` runs, so the ``DATABASE_URL`` default has to
live in the settings module itself. Tests must never touch the remote database
configured in ``.env`` (Supabase); the environment default here points them at a
throwaway SQLite file instead. An explicit ``DATABASE_URL`` still wins.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///test.sqlite3")

from .settings import *  # noqa: F401,F403,E402
