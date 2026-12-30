"""Infrastructure settings: paths, secrets, templates, middleware."""
import os
from pathlib import Path

# Django reads INSTALLED_APPS from this module by name; the import is the definition.
from .apps import INSTALLED_APPS  # noqa: F401


BASE_DIR = Path(__file__).resolve().parent.parent.parent

# This install's own signing key: made on the first run and kept in
# instance_secret.key next to the program (gitignored). The repository is public,
# so the key that used to sit here is a placeholder nobody signs with.
from smart_center_app import instance  # noqa: E402

try:
    SECRET_KEY = instance.secret_key(BASE_DIR)
except OSError:  # a read-only folder: a key that lasts as long as this process
    import secrets as _secrets

    SECRET_KEY = _secrets.token_urlsafe(50)

# Debug pages are for local work, and they are asked for by name.
DEBUG = os.environ.get("SM_DEBUG", "0") == "1"

# The program is its own web server here, so it hands back the stylesheets even
# with DEBUG off. See smart_center_app/serving.py.
SERVE_STATIC_FILES = True


def _own_addresses():
    """This machine's own addresses, so a phone on the same wifi gets in."""
    from smart_center_app import lan_address

    return sorted(lan_address.own_addresses())


_hosts_from_env = os.environ.get("SM_ALLOWED_HOSTS", "").strip()
if _hosts_from_env:
    ALLOWED_HOSTS = [h.strip() for h in _hosts_from_env.split(",") if h.strip()]
else:
    # Named hosts, never "*": the loopback names and this machine's own
    # addresses. A stranger's domain pointed here is refused.
    ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "::1"]
    for _address in _own_addresses():
        if _address not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(_address)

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
