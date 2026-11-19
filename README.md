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

The `dev` branch's `saw_dss/settings.py` reads the root `.env` directly via
django-environ. `dev.sh` only picks the venv's Python; plain
`python manage.py ...` works too once the venv is active.

### static assets (Tailwind)
`npm install --prefix theme/static_src`   # only if a Tailwind theme app exists
`./dev.sh tailwind build`                 # or `npm run build` in the theme dir

`./dev.sh collectstatic --noinput`

### run server (local development)
`./dev.sh runserver` — then open http://127.0.0.1:8000

### tests
`pytest` (uses a throwaway test.sqlite3, never the remote database)

## Deployment
`dev` and `main` intentionally have different `saw_dss/settings.py` files:
`dev` reads the root `.env` directly, while `main` reads only the process
environment supplied by systemd's `EnvironmentFile`. See DEPLOYMENT.md for
server setup and `./deploy/deploy.sh` for updates. Develop on `dev`, promote
features to `main` (keeping main's settings.py), then run the deploy script.
