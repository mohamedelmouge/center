"""Infrastructure settings: paths, secrets, templates, middleware."""
import os
from pathlib import Path

# Django reads INSTALLED_APPS from this module by name; the import is the definition.
from .apps import INSTALLED_APPS  # noqa: F401


BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("SM_SECRET_KEY", "dev-only-insecure-key-change-before-deploying")
DEBUG = os.environ.get("SM_DEBUG", "1") == "1"
# Who hands back the stylesheets: the program itself while he runs it on his own
# machine (DEBUG on, or the network launcher with DEBUG off), and the front
# server in production. See smart_center_app/serving.py.
SERVE_STATIC_FILES = DEBUG
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("SM_ALLOWED_HOSTS", "*").split(",") if h.strip()]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "control.middleware.CenterMiddleware",
    "api.cors.ApiCorsMiddleware",
    "api.errors.ApiErrorMiddleware",
    "api.localonly.LocalOnlyMiddleware",
]

ROOT_URLCONF = "smart_center_app.urls"
WSGI_APPLICATION = "smart_center_app.wsgi.application"
ASGI_APPLICATION = "smart_center_app.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "center.context.center_context",
            ],
        },
    },
]

# The web panel is for the machine running the server. Phones use the API.
ADMIN_ALLOWED_IPS = [ip.strip() for ip in os.environ.get("SM_ADMIN_IPS", "127.0.0.1,::1").split(",") if ip.strip()]

# Notifications: kept a day after they are read, and never longer than a month.
NOTICE_READ_GRACE_HOURS = int(os.environ.get("SM_NOTICE_GRACE_HOURS", "24"))
NOTICE_MAX_AGE_DAYS = int(os.environ.get("SM_NOTICE_MAX_DAYS", "30"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
