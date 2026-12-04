# Deployment

Target setup: Django 5.2 behind gunicorn, **SQLite**, WhiteNoise for static
files. Primary target: **Debian laptop** (Nginx + systemd, plain HTTP on the
LAN). AWS EC2 (Ubuntu) works identically except for the Postgres note below,
and Render (`render.yaml` blueprint) remains available as a hosted
alternative — see the sections at the end.

## What the app needs

| Variable | Required | Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | yes | Long random value (`python3 -c "import secrets; print(secrets.token_urlsafe(64))"`). |
| `DJANGO_DEBUG` | yes | `False` in production. Enables TLS-friendly cookie/redirect settings. |
| `DJANGO_ALLOWED_HOSTS` | yes | Comma-separated: the laptop's LAN IP(s)/hostname, e.g. `192.168.1.50,saw-laptop.local`. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | only over HTTPS | e.g. `https://*.onrender.com`. Leave empty for plain HTTP. |
| `DJANGO_SECURE_SSL_REDIRECT` | yes (laptop) | Set `False` — the laptop serves plain HTTP. Defaults to `True` when `DEBUG=False`. |
| `DJANGO_LOG_LEVEL` | no | Defaults to `INFO`; logs go to stdout/journald. |
| `DATABASE_URL` | no | **Unset → SQLite at `db.sqlite3`** (the supported laptop setup). Set only for a Postgres target. |
| `DJANGO_SECURE_HSTS_SECONDS` | no | Defaults to `0` (off). Opt in once HTTPS is confirmed working. |
| `AWS_STORAGE_BUCKET_NAME` | no | Enables S3-compatible media storage (see below). |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | no | Credentials for the bucket. |
| `AWS_S3_REGION_NAME`, `AWS_S3_ENDPOINT_URL` | no | Region and/or custom endpoint (R2, Supabase Storage, MinIO). |

`DJANGO_DEBUG=False` also turns on `Secure` session/CSRF cookies and trusts
`X-Forwarded-Proto` from the host's TLS proxy.

A ready-made template lives at `deploy/.env.production.example` — copy it to
the repo root as `.env` and fill in the values.

## Debian laptop (primary target)

Layout: Debian 12 (bookworm, Python 3.11) or 13 (trixie, Python 3.13), repo
at `/opt/student-anxiety-SAW`, app user `deploy`, gunicorn as a systemd
service (`deploy/saw-dss.service`), Nginx in front (`deploy/nginx.conf`),
SQLite database (`db.sqlite3` in the repo root). HTTP only — suitable for a
demo/class LAN, not for real student data. If you clone elsewhere, adjust the
paths in both `deploy/` files.

### One-time server setup

Run as root or via `su -` (Debian minimal installs don't ship `sudo` until
you install it):

```bash
apt update && apt install -y sudo
adduser --disabled-password --gecos "" deploy
usermod -aG sudo deploy
usermod -aG www-data deploy
rsync -a /root/.ssh/authorized_keys /home/deploy/.ssh/   # then chown deploy
```

Install packages:

```bash
sudo apt update && sudo apt install -y python3 python3-venv nginx \
    nodejs npm git
```

(Debian's Python 3.11/3.13 and Node are sufficient; Django 5.2 supports both.
No database server package is needed — SQLite is in Python's stdlib.)

### One-time app setup

```bash
sudo mkdir -p /opt/student-anxiety-SAW
sudo chown deploy:deploy /opt/student-anxiety-SAW
sudo -iu deploy
git clone https://github.com/UKRIDA-Developer-Team/student-anxiety-SAW.git /opt/student-anxiety-SAW
cd /opt/student-anxiety-SAW

cp deploy/.env.production.example .env
chmod 600 .env
# Edit .env: DJANGO_SECRET_KEY (python3 -c "import secrets; print(secrets.token_urlsafe(64))"),
# DJANGO_ALLOWED_HOSTS (the laptop's LAN IP + hostname).
# Leave DATABASE_URL unset -> SQLite is used.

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

Open `http://<LAPTOP_LAN_IP>/` and `/assessment`; log in at `/portal/admin/`.

### Laptop-specific caveats

- **Plain HTTP**: browser shows "not secure" and logins travel unencrypted —
  acceptable for a demo on a trusted LAN, not for real student data. Adding a
  reverse proxy + certificate later only requires nginx edits plus
  `DJANGO_CSRF_TRUSTED_ORIGINS=https://<domain>` and switching
  `DJANGO_SECURE_SSL_REDIRECT=True`.
- **SQLite concurrency**: settings enable WAL mode and a 20s busy timeout so
  the 2 gunicorn workers × 2 threads don't trip over each other. Don't run a
  second gunicorn checkout against the same `db.sqlite3`, and don't hold
  long-running `db.sqlite3` shell sessions while the app is live.
- **Single machine, no redundancy**: everything (DB, uploaded CSVs, code)
  lives on the laptop's disk. Back it up (next section) and expect downtime
  whenever the laptop sleeps, reboots, or moves networks.
- **IP can change**: re-check `DJANGO_ALLOWED_HOSTS` after the laptop gets a
  different DHCP address; a static lease or hostname (mDNS, e.g.
  `saw-laptop.local`) makes life easier.
- **Logs**: `journalctl -u saw-dss -f` (app) and `/var/log/nginx/error.log`.

### Backing up the SQLite database

Unlike Postgres there is no separate DB server; the database is a file, so
back up the file — but copy it the SQLite-safe way, not with plain `cp`:

```bash
cd /opt/student-anxiety-SAW
.venv/bin/python -c \
  "import sqlite3; sqlite3.connect('backup.db').backup(sqlite3.connect('db.sqlite3'))"
```

(Or simply stop the service first: `sudo systemctl stop saw-dss`, copy
`db.sqlite3` plus the `media/` directory, restart.) Uploaded CSV datasets
under `media/` and `db.sqlite3` are the only stateful data; both live on the
laptop disk and survive redeploys.

### Updating

Push to GitHub, then on the server:

```bash
sudo -iu deploy && cd /opt/student-anxiety-SAW && ./deploy/deploy.sh
```

`deploy.sh` pulls, rebuilds the venv and Tailwind CSS, runs `collectstatic`
and `migrate`, and restarts the service. SQLite migrations run in place; the
file is never recreated.

### Updating the `turudulu` server

That host uses `turudulu.service` with its environment in
`/etc/turudulu.env`, so use the dedicated variant instead of `deploy.sh`:

```bash
sudo ./deploy/deploy-turudulu.sh
```

It loads `/etc/turudulu.env` before running Django management commands, runs
them as the service user, collects static files, and restarts
`turudulu.service`. Override `SERVICE_NAME`, `ENV_FILE`, `SKIP_PULL`, or
`SKIP_INSTALL` when needed. If `CF_ZONE_ID` and `CF_API_TOKEN` are set, it
also purges the Cloudflare cache after the restart.

## AWS EC2 (alternative)

Same layout as the laptop (systemd + nginx + `deploy.sh`), except the
instance is Ubuntu 24.04 with Supabase Postgres behind `DATABASE_URL`
instead of SQLite. The old setup steps remain valid:

1. **Launch instance**: Ubuntu Server 24.04 LTS, `t2.micro`/`t3.micro` (free
   tier), a key pair you control. Security group: inbound **22** (SSH, ideally
   restricted to your IP) and **80** (HTTP, 0.0.0.0/0).
2. **Connect** and create the app user (see the Debian steps above — Ubuntu
   already ships `sudo`; use `ssh -i <key>.pem ubuntu@<EC2_PUBLIC_IP>`).
3. **Add swap** (critical on 1 GB RAM — installing pandas/scipy will OOM
   without it):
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
5. Clone the repo to `/opt/student-anxiety-SAW`, copy
   `deploy/.env.production.example` to `.env`, and set `DATABASE_URL` to the
   Supabase session-pooler string on port `5432`, then run
   `SKIP_PULL=1 ./deploy/deploy.sh` and install the services as above.
   (Re-add `psycopg2-binary` to `requirements.txt` first — see the Supabase
   section below.)

EC2 caveats:

- **Supabase free tier pauses** after ~1 week of inactivity; restore from the
  Supabase dashboard.
- **1 GB RAM**: gunicorn is capped at 2 workers × 2 threads; first requests
  can be slow while the instance warms.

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

> **Note:** `psycopg2-binary` is no longer in `requirements.txt` (the laptop
> target runs SQLite). Before deploying any PostgreSQL/Supabase target,
> uncomment it in `requirements.txt` or `pip install psycopg2-binary==2.9.12`.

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
  `./.venv/bin/python manage.py migrate` again.

## Media storage

By default `MiningDataset.file` is written to `media/` on local disk — on the
laptop (persistent disk) uploads survive redeploys, which is what you want.
To keep them on an ephemeral host instead, set the `AWS_*` variables above;
`saw_dss/settings.py` switches `default_storage` to
`storages.backends.s3.S3Storage` automatically. The storage layer is read
through Django's storage API everywhere, so no code changes are required.

## Pre-deploy checks

Run these on the server (bash) before switching traffic over:

```bash
# Fresh-database migration check (SQLite, no network needed)
DATABASE_URL="sqlite:///./_predeploy.db" ./.venv/bin/python manage.py migrate --noinput
./.venv/bin/python manage.py makemigrations --check --dry-run

# Production settings review
DJANGO_DEBUG=False ./.venv/bin/python manage.py check --deploy

# Static files resolve under the manifest storage used in production
./.venv/bin/python manage.py collectstatic --noinput --dry-run

# Full test suite (test_settings + throwaway SQLite, includes all apps)
./.venv/bin/python -m pytest -q
```

On a Windows dev machine the same checks run with `venv\Scripts\python.exe`
and `$env:DATABASE_URL="sqlite:///./_predeploy.db"` style env vars.

`check --deploy` still reports `security.W004` (HSTS is opt-in on purpose) and
`security.W009` when a short local `DJANGO_SECRET_KEY` is used; both are
expected locally. The `drf_spectacular.W002` warnings come from plain
`APIView`s without `serializer_class` and do not affect serving. On the laptop
target, `check --deploy` also reports `security.W008`/`W012`-style plain-HTTP
warnings — expected while `DJANGO_SECURE_SSL_REDIRECT=False`.

## Post-deploy smoke test

1. Open `/` and `/assessment` (public pages render).
2. Log in at `/portal/admin/` (no `/login/` suffix); the dashboard loads.
3. Create a project via the API (`POST /api/v1/projects/`, then criteria,
   alternatives, values, `POST /api/v1/projects/<id>/analysis/run/`) and open
   `/result/<run_id>/`. Projects have no server-rendered management page yet.
4. Upload a CSV under admin data mining (on the laptop this persists on
   disk). The dataset needs a numeric `anxiety_score` target column plus the
   seven factor columns (`study_hours`, `academic_performance`,
   `sleep_hours`, `physical_activity`, `burnout_score`, `financial_stress`,
   `family_expectation`), or training is rejected with a 400 listing the
   missing columns.

## Local development

`dev` is the working branch; `main` is production. Both share the same
`saw_dss/settings.py` (environment variables only). Local runs use a thin
wrapper module instead, so nothing in production configuration changes:

```bash
cp .env.example .env            # local-dev values; gitignored
./dev.sh migrate                # creates/updates local db.sqlite3
./dev.sh createsuperuser
./dev.sh runserver              # http://127.0.0.1:8000
pytest                          # uses throwaway test.sqlite3
```

`dev.sh` sets `DJANGO_SETTINGS_MODULE=saw_dss.settings_local`. That module
loads the root `.env` via django-environ as the authoritative source in dev
(it overwrites inherited shell values), then imports the production settings
unchanged. The dev values (`DJANGO_DEBUG=True`,
`DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1`, empty `DATABASE_URL` → SQLite)
live only in `.env`. On the server, keep using `deploy/deploy.sh` — Django
there never reads `.env`; systemd's `EnvironmentFile` supplies the real
values.

### Promotion flow

1. Commit and test on `dev` only.
2. Merge `dev` into `main` (`git checkout main && git merge dev`, or a PR).
   The branches intentionally have **different** `saw_dss/settings.py` files:
   `dev` reads the root `.env` directly, `main` reads only the process
   environment. Resolve that file in favour of main's version
   (`git checkout main -- saw_dss/settings.py`) — never let dev's
   `.env`-reading settings reach production.
3. On the Debian box: `cd /opt/student-anxiety-SAW && ./deploy/deploy.sh`.

Only application code should be promoted; the settings module and ignored
`.env` values stay environment-specific.
