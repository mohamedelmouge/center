"""Google Drive: where a center's logo lives after the manager uploads it.

The server holds its own key to Drive (a service account), so no one has to be
signed in for an upload to work: the folder is shared with the key's own email
and the program writes into it. Every file is named after the center that owns
it, which is what lets a replaced logo be found again and deleted instead of
piling up.

Nothing in this module is allowed to break a manager's upload. A missing
library, a missing key, a folder that was never shared and a call that fails
halfway all come back as a readable reason, and the caller keeps the logo on
the server instead.
"""
from __future__ import annotations

import io
import json
import urllib.request
from pathlib import Path

from django.conf import settings

# A logo has to be written into a folder that belongs to the center, so the key
# needs access to that folder and not only to files it made itself; the per-file
# scope (drive.file) refuses a parent folder the key did not create. The key's
# reach is still only what the owner shares with it.
SCOPES = ["https://www.googleapis.com/auth/drive"]

# Two links per logo: one the phone bar can draw cheaply, one for print.
SMALL_WIDTH = 128
LARGE_WIDTH = 512

# Where a Drive file id turns into an image a browser or a phone can draw.
IMAGE_LINK = "https://lh3.googleusercontent.com/d/%s=w%d"

NOT_INSTALLED = "مكتبة جوجل مش متسطبة على السيرفر (pip install -r requirements-drive.txt)."
NO_KEY = "مفتاح الدرايف مش موجود على السيرفر (drive-service-account.json)."
NO_FOLDER = "فولدر الدرايف مش متحدد (SM_DRIVE_FOLDER_ID)."
BAD_KEY = "مفتاح الدرايف مش مقروء أو ناقص."


class NotReady(Exception):
    """Drive cannot be used on this install, with the reason in the message."""


def config():
    return dict(getattr(settings, "CENTER_DRIVE", {}) or {})


def _installed():
    """Are the Google libraries on this machine? They are an optional install."""
    try:
        import google.oauth2.service_account  # noqa: F401
        import googleapiclient.discovery  # noqa: F401
        import googleapiclient.http  # noqa: F401
    except Exception:
        return False
    return True


def credentials_path():
    """The key file: the one the owner named, or the one dropped next to the program."""
    chosen = (config().get("credentials") or "").strip()
    if chosen and not chosen.lstrip().startswith("{"):
        return Path(chosen).expanduser()
    default = getattr(settings, "DEFAULT_DRIVE_KEY_FILE", None)
    if default is None:
        default = Path(settings.BASE_DIR) / "drive-service-account.json"
    path = Path(default)
    return path if path.exists() else None


def credentials_info():
    """The key itself, whether it was given as a path or as the JSON text."""
    chosen = (config().get("credentials") or "").strip()
    if chosen.startswith("{"):
        try:
            return json.loads(chosen)
        except ValueError as error:
            raise NotReady(BAD_KEY) from error
    path = credentials_path()
    if path is None:
        raise NotReady(NO_KEY)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise NotReady(BAD_KEY) from error


def folder_id():
    return (config().get("folder_id") or "").strip()


def shares():
    return bool(config().get("share", True))


def status():
    """Can this install upload? (ready, reason). Cheap: it touches no network."""
    if not _installed():
        return False, NOT_INSTALLED
    if credentials_path() is None and not (config().get("credentials") or "").strip().startswith("{"):
        return False, NO_KEY
    if not folder_id():
        return False, NO_FOLDER
    try:
        info = credentials_info()
    except NotReady as error:
        return False, str(error)
    if not info.get("client_email") or not info.get("private_key"):
        return False, BAD_KEY
    return True, ""


def account_email():
    """The address the Drive folder has to be shared with, for the setup screen."""
    try:
        return credentials_info().get("client_email", "")
    except NotReady:
        return ""


def link(file_id, width=LARGE_WIDTH):
    return IMAGE_LINK % (file_id, width)


def _service():
    ready, reason = status()
    if not ready:
        raise NotReady(reason)
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    credentials = service_account.Credentials.from_service_account_info(
        credentials_info(), scopes=SCOPES
    )
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def upload(name, data, mime="image/png"):
    """Put one file in the shared folder. Returns {id, link}; raises when it fails."""
    from googleapiclient.http import MediaIoBaseUpload

    service = _service()
    media = MediaIoBaseUpload(io.BytesIO(data), mimetype=mime, resumable=False)
    created = (
        service.files()
        .create(body={"name": name, "parents": [folder_id()]}, media_body=media, fields="id")
        .execute()
    )
    file_id = created["id"]
    if shares():
        service.permissions().create(
            fileId=file_id, body={"role": "reader", "type": "anyone"}, fields="id"
        ).execute()
    return {"id": file_id, "link": link(file_id, LARGE_WIDTH)}


def delete(file_id):
    """Remove one file this program made. A file already gone counts as removed."""
    if not file_id:
        return True
    try:
        service = _service()
    except NotReady:
        return False
    try:
        service.files().delete(fileId=file_id).execute()
        return True
    except Exception as error:
        if getattr(getattr(error, "resp", None), "status", None) == 404:
            return True
        return False


def fetch(url, timeout=None):
    """The image bytes behind a Drive link, for the one place that draws it locally."""
    seconds = timeout or config().get("timeout", 30)
    with urllib.request.urlopen(url, timeout=seconds) as answer:
        return answer.read()


def readable(error):
    """A failure as one line a manager can act on, without the library's stack."""
    text = str(error).strip().splitlines()[0] if str(error).strip() else error.__class__.__name__
    return ("الرفع على الدرايف فشل: " + text)[:300]
