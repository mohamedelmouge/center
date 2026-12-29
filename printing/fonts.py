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

# The font table lives in reportlab, which is optional at import time on a
# machine that blocks its compiled dependency. Without it, printing reports a
# plain message instead of the app refusing to start.
try:  # pragma: no cover - depends on the machine
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except Exception as _error:  # ImportError, or a DLL the machine's policy blocks
    pdfmetrics = None
    TTFont = None
    _FONT_ERROR = f"{type(_error).__name__}: {_error}"
else:
    _FONT_ERROR = ""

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


def available():
    """Whether the font table can be used at all on this machine."""
    return pdfmetrics is not None


def note():
    if pdfmetrics is not None:
        return ""
    return "خط الطبع مش متاح: reportlab مش بيتحمّل (" + _FONT_ERROR + ")."


def regular():
    """The name of the registered Arabic-capable font."""
    global _registered
    if pdfmetrics is None:
        raise RuntimeError(note())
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
