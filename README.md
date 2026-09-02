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
1. `python -m venv venv`
2. `source venv/bin/activate`        
For Windows: `venv\Scripts\activate`

3. `pip install -r requirements.txt`

### environment variables
`cp .env.example .env`

### database
1. `python manage.py makemigrations`
2. `python manage.py migrate`
3. `python manage.py createsuperuser`

### static assets (Tailwind)
### if using django-tailwind or a node build step:
`npm install --prefix theme/static_src`   # only if a Tailwind theme app exists
`python manage.py tailwind build`         # or `npm run build` in the theme dir


`python manage.py collectstatic --noinput`

### run server
`python manage.py runserver`
