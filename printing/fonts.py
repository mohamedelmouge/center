"""The font the printed pages draw Arabic with.

reportlab's built-in Helvetica has no Arabic letters, so text comes out as
empty boxes. A real font has to be registered once and used everywhere the PDF
writes text. The order below tries the font shipped with the project first, so
every machine prints the same page, then the fonts that Windows and Linux
already have.
"""
from __future__ import annotations

import os
from pathlib import Path

from django.conf import settings

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

REGULAR = "CenterArabic"
BOLD = "CenterArabic-Bold"
_registered = None

CANDIDATES = [
    ("assets/fonts/NotoNaskhArabic-Regular.ttf", "assets/fonts/NotoNaskhArabic-Bold.ttf"),
    ("assets/fonts/DejaVuSans.ttf", "assets/fonts/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf"),
    (r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\tahomabd.ttf"),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]


def _resolve(path):
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate if candidate.exists() else None
    from_project = Path(settings.BASE_DIR) / candidate
    return from_project if from_project.exists() else None


def regular():
    """The name of the registered Arabic-capable font."""
    global _registered
    if _registered is not None:
        return _registered
    override = os.environ.get("SM_PDF_FONT", "")
    pairs = ([(override, override)] if override else []) + CANDIDATES
    for regular_path, bold_path in pairs:
        found = _resolve(regular_path)
        if found is None:
            continue
        pdfmetrics.registerFont(TTFont(REGULAR, str(found)))
        bold_found = _resolve(bold_path)
        try:
            pdfmetrics.registerFont(TTFont(BOLD, str(bold_found or found)))
        except Exception:
            pdfmetrics.registerFont(TTFont(BOLD, str(found)))
        _registered = REGULAR
        return REGULAR
    raise RuntimeError(
        "مفيش خط عربي للطبع. حط ملف خط في assets/fonts/ أو حدد SM_PDF_FONT بمساره."
    )


def bold():
    regular()
    return BOLD
