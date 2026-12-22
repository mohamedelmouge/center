"""The center's own logo: check it, keep it, and cut the sizes the screens need.

One upload replaces the last one, so a manager who tries three logos does not
leave three files behind. Two sizes come out of it: a small one for the app bar
and the phone screens, and a larger one for printed receipts and invoices, so a
phone never downloads the print-sized file.
"""
from __future__ import annotations

import io
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

try:
    from PIL import Image
except ImportError:                      # pragma: no cover - Pillow is a requirement
    Image = None

MAX_BYTES = 2 * 1024 * 1024
ALLOWED = {"image/png", "image/jpeg", "image/webp"}
SMALL = 64
LARGE = 512
MIN_SIDE = 48
FOLDER = "logo"


def problems(upload):
    """What is wrong with an uploaded file, as a list of readable messages."""
    found = []
    if upload is None:
        return found
    if upload.size > MAX_BYTES:
        found.append("الملف كبير أوي: أقصى حجم 2 ميجا.")
    if getattr(upload, "content_type", "") not in ALLOWED:
        found.append("الملف لازم يكون صورة PNG أو JPG أو WebP.")
    if Image is None:
        found.append("معالجة الصور مش متاحة على السيرفر ده.")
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


def save(center, upload):
    """Store the logo and its two sizes on the tenant. Returns the problem list."""
    found = problems(upload)
    if found:
        return found
    upload.seek(0)
    source = Image.open(upload)
    source.load()
    if source.mode not in ("RGB", "RGBA"):
        source = source.convert("RGBA")
    stem = "center-%s" % center.pk
    large = source.copy()
    large.thumbnail((LARGE, LARGE))
    small = source.copy()
    small.thumbnail((SMALL, SMALL))
    center.logo_large_name = _write(large, "%s-large.png" % stem)
    center.logo_small_name = _write(small, "%s-small.png" % stem)
    center.logo_name = center.logo_large_name
    clear_others(center)
    center.save(update_fields=["logo_name", "logo_small_name", "logo_large_name"])
    return []


def clear_others(center):
    """Drop any logo file this center no longer points at."""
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
    """Take the logo off the tenant and delete its files."""
    center.logo_name = center.logo_small_name = center.logo_large_name = ""
    center.save(update_fields=["logo_name", "logo_small_name", "logo_large_name"])
    clear_others(center)


def urls(center):
    """Where the screens find the logo, or None when the default mark is used."""
    if not center.logo_small_name:
        return None
    return {
        "small": settings.MEDIA_URL + center.logo_small_name,
        "large": settings.MEDIA_URL + (center.logo_large_name or center.logo_small_name),
    }
