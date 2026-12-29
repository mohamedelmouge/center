"""The settings the network launcher runs with: phones get the API, nobody gets a traceback.

`run_lan_windows.bat` and `run_lan.sh` start the program on the local network so
the phone app can reach it. That is the one case where the socket is open to
other devices, so this module is stricter than the local one:

* DEBUG is off: a failure on an API path answers with a plain error page, never
  a technical traceback on a student's phone;
* the stylesheets and the center's logo are served by the program itself, since
  turning DEBUG off also turns off Django's own static handling;
* the secret key is this install's own, made on first run and kept in a file
  next to the program - never the placeholder that is printed in this public
  repository;
* the hosts the server answers for are named, not "*": the loopback names, this
  machine's own addresses, and anything in SM_ALLOWED_HOSTS.
"""
import os

from . import *  # noqa: F401,F403
from smart_center_app import instance
from smart_center_app import lan_address

DEBUG = False

# DEBUG off also turns off Django's own static handling, and this program is the
# web server here: without this the panel arrives without its stylesheet.
SERVE_STATIC_FILES = True

SECRET_KEY = instance.secret_key(BASE_DIR)
if instance.refused(SECRET_KEY):
    raise RuntimeError(
        "مفتاح التشفير اللي في الكود مينفعش يشتغل على الشبكة. "
        "امسح الملف instance_secret.key لو عايز البرنامج يعمل مفتاح جديد، "
        "أو حط مفتاحك في SM_SECRET_KEY."
    )


def _own_addresses():
    """This machine's own addresses on its networks, without sending anything."""
    return set(lan_address.own_addresses())


ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "::1"]
for _address in sorted(_own_addresses()):
    ALLOWED_HOSTS.append(_address)
for _host in os.environ.get("SM_ALLOWED_HOSTS", "").split(","):
    _host = _host.strip()
    if _host and _host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_host)

# The panel is the browser side, and it stays on this machine. A request that
# came through a proxy looks local from here, so one that carries a forwarding
# header is not treated as local unless he says a proxy in front is his.
PANEL_TRUST_FORWARDED = os.environ.get("SM_PANEL_TRUST_PROXY", "0") == "1"
PANEL_ALLOWED_IPS = ADMIN_ALLOWED_IPS

SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
