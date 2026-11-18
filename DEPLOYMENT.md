# Deployment

Target setup: Django 5.2 behind gunicorn, PostgreSQL, WhiteNoise for static
files. Two supported targets: **AWS EC2** (Ubuntu + Nginx + systemd; see the
EC2 section below) and **Render** (`render.yaml` blueprint + Supabase
Postgres). Any host that can run `build.sh` works the same way.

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

## AWS EC2 (current target)

Layout: Ubuntu 24.04, repo at `/opt/student-anxiety-SAW`, app user `deploy`,
gunicorn as a systemd service (`deploy/saw-dss.service`), Nginx in front
(`deploy/nginx.conf`), PostgreSQL hosted on **Supabase**. HTTP only (no
domain yet); the `deploy/` files use `/opt/student-anxiety-SAW` — if you clone
elsewhere, adjust the paths in both files.

### One-time AWS setup

1. **Launch instance**: Ubuntu Server 24.04 LTS, `t2.micro`/`t3.micro` (free
   tier), a key pair you control. Security group: inbound **22** (SSH, ideally
   restricted to your IP) and **80** (HTTP, 0.0.0.0/0).
2. **Connect** and create the app user:
   ```bash
   ssh -i <key>.pem ubuntu@<EC2_PUBLIC_IP>
   sudo adduser --disabled-password --gecos "" deploy
   sudo usermod -aG sudo deploy
   sudo usermod -aG www-data deploy
   sudo rsync -a ~/.ssh/authorized_keys /home/deploy/.ssh/  # then chown deploy
   ```
3. **Add swap** (critical on 1 GB RAM — installing pandas/scipy will OOM without it):
   ```bash
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
   sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   ```
4. **Install packages**:
   ```bash
   sudo apt update && sudo apt install -y python3.12 python3.12-venv nginx \
       nodejs npm git
   ```
   (Ubuntu 24.04 ships Python 3.12 and Node 18 — both sufficient.)

### One-time app setup

```bash
sudo mkdir -p /opt/student-anxiety-SAW
sudo chown deploy:deploy /opt/student-anxiety-SAW
sudo -iu deploy
git clone https://github.com/UKRIDA-Developer-Team/student-anxiety-SAW.git /opt/student-anxiety-SAW
cd /opt/student-anxiety-SAW

cp deploy/.env.production.example .env
# Edit .env: DJANGO_SECRET_KEY (python3 -c "import secrets; print(secrets.token_urlsafe(64))"),
# DJANGO_ALLOWED_HOSTS (EC2 public IP + public DNS), DATABASE_URL (Supabase
# session-pooler string on portJ 5432).

python3 -m venv .venv
SKIP_PULL=1 ./deploy/deploy.sh
```

### Install services

```bash
sudo cp /opt/student-anxiety-SAW/deploy/saw-dss.service /etc/systemd/system/
sudo cp /opt/student-anxiety-SAW/deploy/nginx.conf /etc/nginx/sites-available/saw-dss
sudo ln -s /etc/nginx/sites-available/saw-dss /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl daemon-reload
sudo systemctl enable --now saw-dss
sudo nginx -t && sudo systemctl reload nginx
```

Then create the admin user and smoke test:

```bash
cd /opt/student-anxiety-SAW && .venv/bin/python manage.py createsuperuser
```

Open `http://<EC2_PUBLIC_IP>/` and `/assessment`; log in at `/portal/admin/`.

### Updating

Push to GitHub, then on the server:

```bash
sudo -iu deploy && cd /opt/student-anxiety-SAW && ./deploy/deploy.sh
```

### EC2-specific caveats

- **HTTP only**: browser shows "not secure" and logins travel unencrypted —
  acceptable for a demo, not for real student data. Adding a domain + certbot
  later only requires nginx edits plus `DJANGO_CSRF_TRUSTED_ORIGINS=https://<domain>`
  and removing `DJANGO_SECURE_SSL_REDIRECT=False`.
- **1 GB RAM**: gunicorn is capped at 2 workers × 2 threads; first requests
  can be slow while the instance warms.
- **Supabase free tier pauses** after ~1 week of inactivity; restore from the
  Supabase dashboard.
- **Logs**: `journalctl -u saw-dss -f` (app) and `/var/log/nginx/error.log`.
- Uploaded CSV datasets live on the instance disk; they survive redeploys
  (unlike Render) but not instance replacement. S3 storage can be enabled via
  the `AWS_*` variables if needed.

## Render (alternative)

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
