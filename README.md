# student-anxiety-SAW

Sistem Rekomendasi Penanganan Kecemasan Siswa SMA Menggunakan Metode Simple
Additive Weighting (SAW).

## Project structure

```
student-anxiety-SAW/
├── saw_dss/              # Django project settings, URLs, WSGI/ASGI
├── apps/
│   ├── core/             # Public pages, admin portal, questions, feedback
│   ├── projects/         # Project/criteria/alternative API
│   └── analysis/         # SAW, mining, scoring, decision logic, results
│       ├── services/     # Pure scoring/mining services
│       └── tests/        # Analysis test modules
├── templates/ static/ theme/
├── docs/                 # Contract, design, audit and data notes
├── deploy/               # systemd, nginx and deploy script
├── raw_data/             # Example/cleaned datasets
├── manage.py
├── dev.sh                # Local management-command wrapper
├── DEPLOYMENT.md         # Laptop/EC2/Render deployment guide
└── requirements.txt
```

Tests live next to the app they cover (`apps/*/tests.py` and
`apps/analysis/tests/`). There is no top-level `tests/` package.

## Local setup

1. `python -m venv .venv`
2. `source .venv/bin/activate` — on Windows: `.venv\Scripts\activate`
3. `pip install -r requirements.txt`
4. `cp .env.example .env` — the template holds local values (`DEBUG=True`,
   empty `DATABASE_URL` → SQLite). The real `.env` is gitignored.

`.env` is the local development configuration. Never commit it, and never
copy development values onto the deployment server.

### Database

```bash
./dev.sh migrate
./dev.sh createsuperuser
```

`dev.sh` selects the virtualenv's Python. On `main` it uses
`saw_dss.settings_local`, which loads the root `.env` and then imports the
production settings unchanged; the `dev` branch reads the root `.env` directly.
Both branches keep the server settings free of local values.

### Static assets (Tailwind)

```bash
npm install --prefix theme/static_src
./dev.sh tailwind build
./dev.sh collectstatic --noinput
```

### Run the development server

```bash
./dev.sh runserver      # http://127.0.0.1:8000
```

## Tests

```bash
pytest                  # all app tests; uses the throwaway test.sqlite3
```

`pytest.ini` points at `saw_dss.test_settings`, which never touches the
database configured in `.env`. Django-style tests can also be run directly:

```bash
./dev.sh test apps.core.tests apps.projects apps.analysis
```

## Branches and deployment

- **`main` is the deployment branch.** Production configuration is supplied by
  systemd's `EnvironmentFile` on the server; `saw_dss/settings.py` reads only
  the process environment. Do not commit server settings, URLs, or `.env`
  values.
- **`dev` is the local testing branch.** It runs against local SQLite with the
  gitignored root `.env`.

Promote application code from `dev` to `main`, but keep each branch's settings
module intact — never merge development settings into production.

See [DEPLOYMENT.md](DEPLOYMENT.md) for server setup, updates, and
`./deploy/deploy.sh`.
