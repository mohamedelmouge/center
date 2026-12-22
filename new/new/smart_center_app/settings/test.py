"""Settings for the test run: the real settings, with a fast password hasher."""
from . import *  # noqa: F401,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# The suite talks to the API without a phone in hand; the device gate itself is
# tested explicitly in api/tests with this switched off.
ALLOW_UNREGISTERED_DEVICES = True
