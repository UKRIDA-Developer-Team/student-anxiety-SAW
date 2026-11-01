from django.conf import settings
from django.db import migrations


class Migration(migrations.Migration):
    """
    Historic migration: it used to convert the analysis primary keys from
    ``BigAutoField`` to ``UUIDField`` and add ``Project.owner``.

    That conversion is now part of ``0001_initial`` instead, because
    ``ALTER COLUMN id TYPE uuid`` cannot run on PostgreSQL (the old bigint
    values have no implicit cast to uuid), which broke ``migrate`` on every
    fresh PostgreSQL/Supabase database.

    This file is kept as an empty migration so the graph and the applied
    migration records on existing databases stay valid. New databases get
    UUID primary keys straight from ``0001_initial``; databases that already
    ran the old version of this migration are unaffected.
    """

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("analysis", "0001_initial"),
    ]

    operations = []
