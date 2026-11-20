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
import os
# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# Reads a .env file at the project root if present. Safe to call even when
# the file doesn't exist (e.g. in production where real env vars are set).

#environ.Env.read_env(BASE_DIR / ".env")


# -----------------------------------------------------------------------
# Core / security
# -----------------------------------------------------------------------


#SECRET_KEY = env(
#    "DJANGO_SECRET_KEY"
#)

#DEBUG = env.bool("DJANGO_DEBUG", default=False)

#ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

#CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]
# Managed hosts (Render, Heroku, Fly, ...) terminate TLS at their proxy and
# forward the original scheme here. Without this Django treats every request
# as plain HTTP behind the proxy, which breaks request.is_secure(), secure
# redirects and HTTPS origin checks.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

if not DEBUG:
    # Opt out with DJANGO_SECURE_SSL_REDIRECT=False when the app is genuinely
    # served over plain HTTP (e.g. an internal demo host).
    SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    # HSTS stays opt-in: a wrong value is hard to undo for repeat visitors.
    SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=0)
    if SECURE_HSTS_SECONDS:
        SECURE_HSTS_INCLUDE_SUBDOMAINS = True
        SECURE_HSTS_PRELOAD = True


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
# Defaults to local SQLite, which is the production backend on the Debian
# laptop server. Set DATABASE_URL only for PostgreSQL / Supabase targets:

#   postgres://USER:PASSWORD@HOST:PORT/DBNAME

DATABASE_URL = env("DATABASE_URL") or ""
if DATABASE_URL:
    DATABASES = {"default": dj_database_url.parse(str(DATABASE_URL), conn_max_age=600)}
else:
    # SQLite is the supported production backend on the Debian laptop server.
    # gunicorn runs 2 workers x 2 threads against this one file, so enable WAL
    # (readers don't block the writer) and raise the busy timeout above the
    # default 5s to absorb lock contention between workers.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {
                "timeout": 20,
                "init_command": "PRAGMA journal_mode = WAL",
            },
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

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    # Django drops its built-in defaults when STORAGES is assigned, so the
    # "default" alias has to be declared explicitly. Without it every
    # FileField upload (e.g. MiningDataset.file) raises InvalidStorageError.
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# Uploaded CSV datasets (MiningDataset.file) land on local disk by default.
# Hosts with an ephemeral filesystem lose those files on every deploy, so
# production can point the same field at S3-compatible storage instead:
#
#   AWS_STORAGE_BUCKET_NAME=my-bucket
#   AWS_ACCESS_KEY_ID=...
#   AWS_SECRET_ACCESS_KEY=...
#   AWS_S3_REGION_NAME=ap-southeast-1        # optional
#   AWS_S3_ENDPOINT_URL=https://...          # optional (R2, Supabase, MinIO)
#
# When AWS_STORAGE_BUCKET_NAME is unset nothing changes: local disk is used.
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME", default="")
if AWS_STORAGE_BUCKET_NAME:
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID", default=None)
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY", default=None)
    _s3_options = {
        "bucket_name": AWS_STORAGE_BUCKET_NAME,
        "default_acl": None,
        "file_overwrite": False,
        "querystring_auth": True,
    }
    _s3_region = env("AWS_S3_REGION_NAME", default="")
    if _s3_region:
        _s3_options["region_name"] = _s3_region
    _s3_endpoint = env("AWS_S3_ENDPOINT_URL", default="")
    if _s3_endpoint:
        _s3_options["endpoint_url"] = _s3_endpoint
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": _s3_options,
    }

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
