"""
Django settings for saw_dss project.

SAW DSS - Student Anxiety Decision Support System.

Configuration follows project rules:
- deployment-specific config and secrets come from environment variables
- no real credentials are committed
"""

from pathlib import Path

import dj_database_url
import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# Reads a .env file at the project root if present. Safe to call even when
# the file doesn't exist (e.g. in production where real env vars are set).
environ.Env.read_env(BASE_DIR / ".env")


# -----------------------------------------------------------------------
# Core / security
# -----------------------------------------------------------------------

SECRET_KEY = env(
    "DJANGO_SECRET_KEY"
)

DEBUG = env.bool("DJANGO_DEBUG", default=False)

ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])


# -----------------------------------------------------------------------
# Applications
# -----------------------------------------------------------------------

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
    "tailwind",
    "theme",
]

TAILWIND_APP_NAME = "theme"

import shutil

NPM_BIN_PATH = env("NPM_BIN_PATH", default=shutil.which("npm") or "npm")

# Project apps.
# - core: authentication and shared application logic
# - projects: project management and project APIs
# - analysis: data processing, SAW calculation, and analysis results
LOCAL_APPS = [
    "apps.core",
    "apps.projects",
    "apps.analysis",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "saw_dss.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "saw_dss.wsgi.application"


# -----------------------------------------------------------------------
# Database
# -----------------------------------------------------------------------
# Defaults to local SQLite for development.
# Set DATABASE_URL for PostgreSQL / Supabase in staging and production, e.g.:

#   postgres://USER:PASSWORD@HOST:PORT/DBNAME

DATABASE_URL = env("DATABASE_URL") or ""
if DATABASE_URL:
    DATABASES = {"default": dj_database_url.parse(str(DATABASE_URL), conn_max_age=600)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# -----------------------------------------------------------------------
# Password validation
# -----------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# -----------------------------------------------------------------------
# Internationalization
# -----------------------------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True


# -----------------------------------------------------------------------
# Static and media files
# -----------------------------------------------------------------------

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# -----------------------------------------------------------------------
# Django REST Framework
# -----------------------------------------------------------------------
# Sensible, explicit defaults. Authentication/permission requirements for
# specific endpoints belong in each app, not invented broadly here.

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Student Anxiety SAW DSS API",
    "DESCRIPTION": "Versioned API for project setup and SAW analysis.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}


# -----------------------------------------------------------------------
# Logging
# -----------------------------------------------------------------------
# Kept intentionally basic. Do not log sensitive student data (see ruleset §5).

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "root": {
        "handlers": ["console"],
        "level": env("DJANGO_LOG_LEVEL", default="INFO"),
    },
}
# -----------------------------------------------------------------------
# Portal admin (apps/core/views.admin_login)
# -----------------------------------------------------------------------
ADMIN_DASHBOARD_URL = "/portal/admin/dashboard/"
LOGIN_URL = "core:admin_login"
QUESTION_SUBMIT_URL = "/api/v1/core/questions/"