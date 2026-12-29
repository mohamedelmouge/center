"""Production settings: the panel stays on the server machine, the API faces the LAN.

The socket is bound to every address because the phones have to reach it; what
keeps the panel private is LocalOnlyMiddleware plus a host allowlist. Set
SM_ADMIN_IPS to any other address that should be allowed to open the panel (for
example a single admin workstation).
"""
import os

from . import *  # noqa: F401,F403

from smart_center_app import instance

DEBUG = False
# The front server hands back the stylesheets and the uploads here, so the
# program's own routes for them answer 404.
SERVE_STATIC_FILES = False
SECRET_KEY = instance.secret_key(BASE_DIR)  # his own key, from the environment or the key file
if instance.refused(SECRET_KEY):
    raise RuntimeError(
        "SM_SECRET_KEY لازم يكون مفتاح حقيقي، مش المفتاح اللي في الكود."
    )

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("SM_ALLOWED_HOSTS", "").split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise RuntimeError("SM_ALLOWED_HOSTS لازم يتحدد في الإنتاج (اسم السيرفر أو IP الشبكة).")

ADMIN_ALLOWED_IPS = [ip.strip() for ip in os.environ.get("SM_ADMIN_IPS", "127.0.0.1,::1").split(",") if ip.strip()]

# The panel is reachable only from the machine itself, so its cookies never need
# to travel over plain HTTP from another box.
SESSION_COOKIE_SECURE = os.environ.get("SM_HTTPS", "0") == "1"
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get("SM_CSRF_ORIGINS", "").split(",") if o.strip()]

# Static files are collected and served by the front server, never by Django in production.
STATIC_ROOT = os.environ.get("SM_STATIC_ROOT", str(BASE_DIR / "staticfiles"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"file": {"class": "logging.FileHandler", "filename": os.environ.get("SM_LOG", str(BASE_DIR / "center.log"))}},
    "loggers": {"django": {"handlers": ["file"], "level": "INFO"}},
}
