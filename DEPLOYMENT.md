# Deployment

Target setup: Django 5.2 behind gunicorn, PostgreSQL, WhiteNoise for static
files. `render.yaml` describes the default Render blueprint; any host that can
run `build.sh` works the same way.

## What the app needs

| Variable | Required | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | yes | Long random value. Render generates one. |
| `DJANGO_DEBUG` | yes | `False` in production. Enables TLS-friendly cookie/redirect settings. |
| `DJANGO_ALLOWED_HOSTS` | yes | e.g. `.onrender.com` (leading dot allows subdomains). |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | yes | e.g. `https://*.onrender.com`. |
| `DJANGO_LOG_LEVEL` | no | Defaults to `INFO`; logs go to stdout. |
| `DATABASE_URL` | yes | PostgreSQL URL. Unset falls back to SQLite, which is lost on redeploy. |
| `DJANGO_SECURE_SSL_REDIRECT` | no | Defaults to `True` when `DEBUG=False`; set `False` only for plain-HTTP hosts. |
| `DJANGO_SECURE_HSTS_SECONDS` | no | Defaults to `0` (off). Opt in once HTTPS is confirmed working. |
| `AWS_STORAGE_BUCKET_NAME` | no | Enables S3-compatible media storage (see below). |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | no | Credentials for the bucket. |
| `AWS_S3_REGION_NAME`, `AWS_S3_ENDPOINT_URL` | no | Region and/or custom endpoint (R2, Supabase Storage, MinIO). |

`DJANGO_DEBUG=False` also turns on `Secure` session/CSRF cookies and trusts
`X-Forwarded-Proto` from the host's TLS proxy.

## Render (default)

`render.yaml` creates the web service plus a free Render Postgres and injects
`DATABASE_URL` from it. Push the repo and create a Blueprint; `build.sh` runs
`pip install`, Tailwind, `collectstatic`, then `migrate`.

Caveats:

- Render free web services sleep after inactivity (slow first request).
- Render free Postgres has a limited lifetime (currently ~30 days), after which
  the database is removed. Export data or move to Supabase before that matters.
- The filesystem is ephemeral; uploaded CSV datasets disappear on redeploy
  unless object storage is configured.

## Supabase instead of Render Postgres

1. Create a Supabase project and copy the connection string (Project Settings
   -> Database). Use the session-mode pooler on port `5432`; the transaction
   pooler on `6543` needs extra `pgbouncer` options in `DATABASES`.
2. In Render, set `DATABASE_URL` as a secret environment variable and delete
   (or ignore) the `databases:` block from `render.yaml`.
3. Deploy. `build.sh` migrates the fresh database on first boot.

Supabase does not expire databases, so it is the better choice if the app must
stay online for a demo period longer than Render's free database lifetime.

## Migration history note (important)

`apps/analysis/migrations/0001_initial.py` was rewritten so the analysis app
creates UUID primary keys from the start, and `0002_uuid_keys_and_project_owner`
is now an empty placeholder. This is what makes `migrate` work on PostgreSQL:
the old version tried `ALTER COLUMN id TYPE bigint -> uuid`, which PostgreSQL
cannot do.

Consequences:

- Databases that already ran the original `0001` *and* `0002` (the usual local
  `db.sqlite3`) are unaffected.
- A database created with the original `0001` but never migrated past it (for
  example the older Supabase database) must be reset, not migrated: drop and
  recreate the schema, or point the app at a new database.
- If a local SQLite database is behind, delete `db.sqlite3` and run
  `venv\Scripts\python.exe manage.py migrate` again.

## Media storage

By default `MiningDataset.file` is written to `media/` on local disk. On an
ephemeral host that means uploads vanish on deploy. To keep them, set the
`AWS_*` variables above; `saw_dss/settings.py` switches `default_storage` to
`storages.backends.s3.S3Storage` automatically. The storage layer is read
through Django's storage API everywhere, so no code changes are required.

## Pre-deploy checks

```powershell
# Fresh-database migration check (SQLite, no network needed)
$env:DATABASE_URL="sqlite:///./_predeploy.db"
venv\Scripts\python.exe manage.py migrate --noinput
venv\Scripts\python.exe manage.py makemigrations --check --dry-run

# Production settings review
$env:DJANGO_DEBUG="False"
venv\Scripts\python.exe manage.py check --deploy

# Static files resolve under the manifest storage used in production
venv\Scripts\python.exe manage.py collectstatic --noinput --dry-run

venv\Scripts\python.exe -m pytest apps/analysis -q
venv\Scripts\python.exe manage.py test apps.core.tests
```

`check --deploy` still reports `security.W004` (HSTS is opt-in on purpose) and
`security.W009` when a short local `DJANGO_SECRET_KEY` is used; both are
expected locally. The `drf_spectacular.W002` warnings come from plain
`APIView`s without `serializer_class` and do not affect serving.

## Post-deploy smoke test

1. Open `/` and `/assessment` (public pages render).
2. Log in at `/portal/admin/` (no `/login/` suffix); the dashboard loads.
3. Create a project via the API (`POST /api/v1/projects/`, then criteria,
   alternatives, values, `POST /api/v1/projects/<id>/analysis/run/`) and open
   `/result/<run_id>/`. Projects have no server-rendered management page yet.
4. Upload a CSV under admin data mining (only if object storage or a
   persistent disk is configured). The dataset needs a numeric
   `anxiety_score` target column plus the seven factor columns
   (`study_hours`, `academic_performance`, `sleep_hours`, `physical_activity`,
   `burnout_score`, `financial_stress`, `family_expectation`), or training is
   rejected with a 400 listing the missing columns.
