"""Static files and the folders the two Android apps are published from."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Where the built manager APK and its release.json sit on this server.
MANAGER_RELEASE_DIR = os.environ.get("MANAGER_RELEASE_DIR", str(BASE_DIR / "releases"))
# The same for the student app: its own folder, so the two never overwrite each other.
STUDENT_RELEASE_DIR = os.environ.get("STUDENT_RELEASE_DIR", str(BASE_DIR / "releases" / "student"))

# Uploaded files: the center's logo lives here. The web server serves this
# folder in production; the dev server does it from the root URLs.
MEDIA_URL = "media/"
MEDIA_ROOT = Path(os.environ.get("SM_MEDIA_ROOT", str(BASE_DIR / "media")))
