"""Database, sign-in rules and sessions."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("SM_DB", str(BASE_DIR / "db.sqlite3")),
        # A whole class sitting an exam at once means many small writes at the
        # same moment. Without WAL one writer blocks every reader and SQLite
        # answers "database is locked"; with WAL readers keep reading and a
        # writer waits its turn instead of failing.
        "OPTIONS": {
            "timeout": 20,
            # Take the write lock at BEGIN instead of part-way through. A
            # transaction that starts by reading and then writes has to upgrade,
            # and SQLite refuses that upgrade at once rather than waiting - which
            # is the "database is locked" a class sitting at the same time hits.
            #
            # This is also what keeps two decisions on the same row apart: SQLite
            # ignores select_for_update (its has_select_for_update is False), so
            # the read-then-write in manager/accounts/views.py is serialised by
            # this mode and busy_timeout, not by the lock hint. Do not drop
            # IMMEDIATE without giving that code another way to serialise.
            "transaction_mode": "IMMEDIATE",
            "init_command": (
                "PRAGMA journal_mode=WAL;"
                "PRAGMA synchronous=NORMAL;"
                "PRAGMA busy_timeout=20000"
            ),
        },
    },
    # The control file: the requests for a center and where each center's own
    # file lives. It never holds a student, a payment or a login of a center.
    "control": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("SM_CONTROL_DB", str(BASE_DIR / "control.sqlite3")),
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
    },
}

# Where each approved center's own database file is kept.
CENTERS_DIR = os.environ.get("SM_CENTERS_DIR", str(BASE_DIR / "centers"))

DATABASE_ROUTERS = ["control.router.ControlRouter"]

# Passwords are set by the center (manager or student), so they are checked here.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 12
