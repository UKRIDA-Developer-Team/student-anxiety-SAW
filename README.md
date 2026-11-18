# student-anxiety-SAW
Sistem Rekomendasi Penanganan Kecemasan Siswa SMA Menggunakan Metode Simple Additive Weighting (SAW)

## Project File Structure
```
saw-dss-django/
├── saw_dss/          # Project settings & config
├── apps/
│   ├── core/         # Auth, dashboard
│   ├── projects/     # Project CRUD + API
│   └── analysis/     # SAW algorithm + results
├── templates/        # Tailwind HTML templates
├── static/           # CSS, JS, images
├── tests/            # Pytest suite
├── docs/             # API & setup guides
├── requirements.txt  # 20+ dependencies
└── DEPLOYMENT.md     # Render guide
```

## Setup
### clone / cd into project
1. `python -m venv .venv`
2. `source .venv/bin/activate`        
For Windows: `.venv\Scripts\activate`

3. `pip install -r requirements.txt`

### environment variables
`cp .env.example .env` — the template holds local-dev values (`DEBUG=True`,
empty `DATABASE_URL` → SQLite). The real `.env` is gitignored.

### database (local development)
1. `./dev.sh migrate`
2. `./dev.sh createsuperuser`

`dev.sh` sets `DJANGO_SETTINGS_MODULE=saw_dss.settings_local`, which loads
`.env` and leaves the production settings module untouched.

### static assets (Tailwind)
`npm install --prefix theme/static_src`   # only if a Tailwind theme app exists
`./dev.sh tailwind build`                 # or `npm run build` in the theme dir

`./dev.sh collectstatic --noinput`

### run server (local development)
`./dev.sh runserver` — then open http://127.0.0.1:8000

### tests
`pytest` (uses a throwaway test.sqlite3, never the remote database)

## Deployment
Production (`main` on the Debian box) reads configuration from the process
environment via systemd's `EnvironmentFile`; `saw_dss/settings.py` never reads
`.env` itself. See DEPLOYMENT.md for server setup and `./deploy/deploy.sh` for
updates. Develop on `dev`, merge to `main`, then run the deploy script.
