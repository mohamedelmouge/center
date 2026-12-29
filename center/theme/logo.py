"""The center's own logo: check it, publish it, and keep the screens pointing at it.

The file the manager picks only passes through this machine. It is checked and
cut into the two sizes the screens need, sent to Drive, and the link that comes
back is what the database keeps; the copy on the server is then deleted, so a
logo lives in one place and not two. When Drive is not set up, or the upload
fails, the file stays where it is and the database keeps the local link instead:
an upload never fails because a link could not be made.

One logo per center at a time. A second upload deletes the first from Drive and
from the server, so trying three logos does not leave three files behind.
"""
from __future__ import annotations

import io
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from center.theme import drive

# Pillow is a compiled package: on a Windows machine whose Application Control
# policy blocks its DLLs the import itself fails. The logo screen then says so
# in plain words instead of the app refusing to start.
try:
    from PIL import Image
except Exception:                        # ImportError, or a blocked DLL
    Image = None

MAX_BYTES = 2 * 1024 * 1024
ALLOWED = {"image/png", "image/jpeg", "image/webp"}
SMALL = 64
LARGE = 512
MIN_SIDE = 48
FOLDER = "logo"

# Every field a logo writes, so one save can name all of them.
FIELDS = [
    "logo_name",
    "logo_small_name",
    "logo_large_name",
    "logo_drive_small_id",
    "logo_drive_large_id",
    "logo_drive_small_url",
    "logo_drive_large_url",
    "logo_drive_saved_at",
    "logo_drive_error",
]


def problems(upload):
    """What is wrong with an uploaded file, as a list of readable messages.

    The name the browser sent is never used for anything: the type is read from
    the bytes, the size from the file itself, and the stored name is made here.
    """
    found = []
    if upload is None:
        return found
    if upload.size > MAX_BYTES:
        found.append("الملف كبير أوي: أقصى حجم 2 ميجا.")
    if getattr(upload, "content_type", "") not in ALLOWED:
        found.append("الملف لازم يكون صورة PNG أو JPG أو WebP.")
    if Image is None:
        found.append("معالجة الصور مش متاحة على السيرفر ده (Pillow مش بيتحمّل هنا).")
        return found
    try:
        upload.seek(0)
        probe = Image.open(upload)
        probe.verify()
        upload.seek(0)
        probe = Image.open(upload)
        width, height = probe.size
        if min(width, height) < MIN_SIDE:
            found.append("الصورة صغيرة أوي: أقل عرض وطول %d بكسل." % MIN_SIDE)
    except Exception:
        found.append("الملف مش صورة سليمة.")
    finally:
        try:
            upload.seek(0)
        except Exception:
            pass
    return found


def _path(name):
    return "%s/%s" % (FOLDER, name)


def _write(image, name):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    if default_storage.exists(_path(name)):
        default_storage.delete(_path(name))
    return default_storage.save(_path(name), ContentFile(buffer.read()))


def _bytes(name):
    """The stored file as bytes, or None when it is no longer on the server.

    The name here is the one the storage gave back, so it already carries the
    folder: it is used as it is and never prefixed a second time.
    """
    if not name:
        return None
    try:
        with default_storage.open(name, "rb") as handle:
            return handle.read()
    except (FileNotFoundError, OSError):
        return None


def _drop(name):
    if name and default_storage.exists(name):
        try:
            default_storage.delete(name)
        except Exception:
            pass


def save(center, upload):
    """Store the logo and publish it. Returns the problem list; empty means saved.

    The order matters and is the whole point of this function: the file is cut
    and kept here first, Drive is asked second, the link is written to the
    database third, and only then is the copy on this machine deleted. A failure
    at any step leaves the logo on the server, so a manager never ends up with
    nothing.
    """
    found = problems(upload)
    if found:
        return found
    upload.seek(0)
    source = Image.open(upload)
    source.load()
    if source.mode not in ("RGB", "RGBA"):
        source = source.convert("RGBA")
    stem = "center-%s" % center.pk
    previous_drive = drive_ids(center)
    large = source.copy()
    large.thumbnail((LARGE, LARGE))
    small = source.copy()
    small.thumbnail((SMALL, SMALL))
    center.logo_small_name = _write(small, "%s-small.png" % stem)
    center.logo_large_name = _write(large, "%s-large.png" % stem)
    center.logo_name = center.logo_large_name
    clear_others(center)
    publish(center)
    center.save(update_fields=FIELDS)
    if center.logo_drive_large_id:
        # The database now holds the Drive link, so the server copy has done its job.
        drop_server_copy(center)
    forget(previous_drive - set(drive_ids(center)))
    return []


def publish(center):
    """Send the files on this server to Drive and keep the link. Never raises.

    Anything half-uploaded is taken back off Drive, so Drive never keeps a logo
    the database does not point at.
    """
    center.logo_drive_small_id = center.logo_drive_large_id = ""
    center.logo_drive_small_url = center.logo_drive_large_url = ""
    center.logo_drive_error = ""
    center.logo_drive_saved_at = None
    ready, reason = drive.status()
    if not ready:
        center.logo_drive_error = reason
        return center.logo_drive_error
    uploaded = {}
    try:
        for size, name in (("small", center.logo_small_name), ("large", center.logo_large_name)):
            data = _bytes(name)
            if data is None:
                raise ValueError("ملف اللوجو مش موجود على السيرفر.")
            uploaded[size] = drive.upload(drive_name(center, size), data)
    except Exception as error:
        for got in uploaded.values():
            drive.delete(got["id"])
        center.logo_drive_error = drive.readable(error)
        return center.logo_drive_error
    center.logo_drive_small_id = uploaded["small"]["id"]
    center.logo_drive_large_id = uploaded["large"]["id"]
    center.logo_drive_small_url = drive.link(uploaded["small"]["id"], drive.SMALL_WIDTH)
    center.logo_drive_large_url = drive.link(uploaded["large"]["id"], drive.LARGE_WIDTH)
    center.logo_drive_saved_at = timezone.now()
    return ""


def drive_name(center, size):
    """The name a file gets on Drive: the center it belongs to, nothing from the upload."""
    return "center-%s-%s.png" % (center.pk, size)


def drive_ids(center):
    return {value for value in (center.logo_drive_small_id, center.logo_drive_large_id) if value}


def forget(file_ids):
    """Delete Drive files nothing points at any more."""
    for file_id in file_ids:
        drive.delete(file_id)


def drop_server_copy(center):
    """Delete the logo files on this machine once Drive holds them."""
    for name in (center.logo_small_name, center.logo_large_name):
        _drop(name)
    center.logo_name = center.logo_small_name = center.logo_large_name = ""
    center.save(update_fields=["logo_name", "logo_small_name", "logo_large_name"])


def clear_others(center):
    """Drop any logo file on this machine that this center no longer points at."""
    keep = {center.logo_name, center.logo_small_name, center.logo_large_name}
    folder = Path(settings.MEDIA_ROOT) / FOLDER
    if not folder.exists():
        return
    for path in folder.glob("center-%s*" % center.pk):
        relative = "%s/%s" % (FOLDER, path.name)
        if relative not in keep:
            try:
                default_storage.delete(relative)
            except Exception:
                pass


def remove(center):
    """Take the logo off the center: from the database, from Drive and from here."""
    for file_id in drive_ids(center):
        drive.delete(file_id)
    center.logo_name = center.logo_small_name = center.logo_large_name = ""
    center.logo_drive_small_id = center.logo_drive_large_id = ""
    center.logo_drive_small_url = center.logo_drive_large_url = ""
    center.logo_drive_saved_at = None
    center.logo_drive_error = ""
    center.save(update_fields=FIELDS)
    clear_others(center)


def urls(center):
    """Where the screens find the logo, or None when the default mark is used.

    Drive first: that is the copy that survives this machine. The server's own
    file is the answer only when Drive did not take it.
    """
    if center.logo_drive_small_url or center.logo_drive_large_url:
        return {
            "small": center.logo_drive_small_url or center.logo_drive_large_url,
            "large": center.logo_drive_large_url or center.logo_drive_small_url,
        }
    if not center.logo_small_name:
        return None
    return {
        "small": settings.MEDIA_URL + center.logo_small_name,
        "large": settings.MEDIA_URL + (center.logo_large_name or center.logo_small_name),
    }


def stored(center):
    """Where this center's logo is right now, and what to tell the manager about it.

    The manager screen shows this, so a logo kept on the server instead of Drive
    is something he sees rather than something he finds out later.
    """
    if center.logo_drive_small_url or center.logo_drive_large_url:
        return {
            "where": "drive",
            "ok": True,
            "message": "اللوجو متحفظ على الدرايف، والشاشات بتقراه من اللينك اللي في الداتابيز.",
            "error": "",
        }
    if center.logo_small_name:
        reason = center.logo_drive_error or "الدرايف مش متظبط على السيرفر ده."
        return {
            "where": "server",
            "ok": False,
            "message": "اللوجو متحفظ على السيرفر بس، والشاشات بتقراه من هنا.",
            "error": reason,
        }
    ready, reason = drive.status()
    return {
        "where": "none",
        "ok": ready,
        "message": "مفيش لوجو لسه." if ready else "مفيش لوجو لسه، والدرايف مش متظبط.",
        "error": "" if ready else reason,
    }


def image_for_print(center):
    """The logo as bytes a PDF can draw: the file here, or the Drive copy of it."""
    data = _bytes(center.logo_large_name or center.logo_small_name)
    if data:
        return data
    file_id = center.logo_drive_large_id or center.logo_drive_small_id
    if not file_id:
        return None
    url = center.logo_drive_large_url or center.logo_drive_small_url or drive.link(file_id, drive.LARGE_WIDTH)
    try:
        return drive.fetch(url)
    except Exception:
        # No link right now: the receipt prints without a logo, it does not fail.
        return None
