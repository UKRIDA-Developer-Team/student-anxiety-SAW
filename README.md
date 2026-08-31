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
├── requirements.txt  # 40+ dependencies
└── DEPLOYMENT.md     # Render guide
```

## Setup
### clone / cd into project
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

### environment variables
cp .env.example .env

### database
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser

### static assets (Tailwind)
### if using django-tailwind or a node build step:
npm install --prefix theme/static_src   # only if a Tailwind theme app exists
python manage.py tailwind build         # or `npm run build` in the theme dir

python manage.py collectstatic --noinput

### run
python manage.py runserver