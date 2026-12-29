"""Turning a document into a PDF the printer understands.

Everything here is drawn with the tenant's own colours and logo, so a printed
receipt looks like the center it came from. Arabic is shaped and reordered
before it reaches the page, because a PDF draws letters one by one and would
otherwise show them disconnected and left to right.
"""
from __future__ import annotations

import io

import arabic_reshaper

# The reordering step is optional: python-bidi ships a compiled module, and a
# Windows machine with Application Control can refuse to load it. When that
# happens our own pure-Python reordering does the same job, and BIDI_BACKEND
# says which one is running.
try:  # pragma: no cover - depends on the machine
    from bidi.algorithm import get_display as _native_display
except Exception as _error:  # ImportError, or a DLL the machine's policy blocks
    _native_display = None
    _BIDI_ERROR = f"{type(_error).__name__}: {_error}"
else:
    _BIDI_ERROR = ""

from printing.bidi import get_display as _own_display

BIDI_BACKEND = "native" if _native_display is not None else "own"

# reportlab imports Pillow unconditionally, and Pillow is a compiled package that
# a locked-down Windows machine can refuse to load. The engine is therefore
# optional at import time: the app starts without it, and only a print asks for
# it, with a plain message when it is not there.
try:  # pragma: no cover - depends on the machine
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
except Exception as _error:  # ImportError, or a DLL the machine's policy blocks
    A4 = None
    mm = 1.0
    ImageReader = None
    canvas = None
    _PDF_ERROR = f"{type(_error).__name__}: {_error}"
else:
    _PDF_ERROR = ""

PDF_BACKEND = "reportlab" if canvas is not None else "unavailable"

from center.models.center import Center
from center.theme import logo as theme_logo
from center.theme import palette as theme_palette
from printing import fonts

CARD_SIZE = (85 * mm, 54 * mm)      # the student card, credit-card shaped
RECEIPT_SIZE = (80 * mm, 200 * mm)  # the small roll printers


class PdfUnavailable(Exception):
    """The PDF engine cannot be loaded on this machine."""


def pdf_note():
    """One line about the PDF engine: empty when it is there, why when it is not."""
    if canvas is not None:
        return ""
    return (
        "الطبع مش متاح على الجهاز ده: reportlab/Pillow مش بيتحمّلوا (" + _PDF_ERROR + "). "
        "الشاشات كلها شغالة، بس مفيش PDF بيتولد."
    )


def engine():
    """The drawing engine, or a message a manager can read."""
    if canvas is None:
        raise PdfUnavailable(pdf_note())


def bidi_note():
    """Which reordering is in use, and why, in one line. Empty when native."""
    if _native_display is not None:
        return ""
    return (
        "python-bidi مش متاح على الجهاز ده (" + _BIDI_ERROR + ")، "
        "فترتيب العربي في الـPDF بيحصل بحسابنا في printing/bidi.py."
    )


def get_display(text):
    """Turn a line around for the page, with the native library or our own code."""
    if _native_display is not None:
        return _native_display(text)
    return _own_display(text)


def shaped(text):
    """Arabic as the page has to draw it: connected letters, right to left."""
    return get_display(arabic_reshaper.reshape(str(text or "")))


def _hex(value):
    value = str(value or "#000000").lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _logo_reader(center):
    """The logo as the page draws it: from this machine, or from its Drive copy."""
    if not theme_logo.urls(center):
        return None
    data = theme_logo.image_for_print(center)
    if not data:
        return None
    try:
        return ImageReader(io.BytesIO(data))
    except Exception:
        return None


def _draw_qr(page, matrix, left, bottom, box):
    """The QR as filled squares, drawn straight onto the page.

    No image library and no bitmap: the matrix is the same one the screen's SVG
    is built from, so the printed code and the scanned code are one code.
    """
    quiet = 4
    modules = len(matrix) + quiet * 2
    cell = box / float(modules)
    page.setFillColorRGB(0, 0, 0)
    for y, row in enumerate(matrix):
        for x, filled in enumerate(row):
            if not filled:
                continue
            page.rect(
                left + (x + quiet) * cell,
                bottom + box - (y + quiet + 1) * cell,
                cell,
                cell,
                stroke=0,
                fill=1,
            )


def _header(pdf, center, palette, width, height, title):
    pdf.setFillColorRGB(*_hex(palette.primary))
    pdf.rect(0, height - 26 * mm, width, 26 * mm, stroke=0, fill=1)
    logo = _logo_reader(center)
    if logo is not None:
        pdf.drawImage(logo, width - 22 * mm, height - 22 * mm, 16 * mm, 16 * mm, mask="auto")
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont(fonts.bold(), 15)
    pdf.drawRightString(width - 28 * mm if logo else width - 12 * mm, height - 15 * mm, shaped(center.name or "إدارة السنتر"))
    pdf.setFont(fonts.regular(), 10)
    pdf.drawRightString(width - 28 * mm if logo else width - 12 * mm, height - 21 * mm, shaped(title))


def document(title, lines, size=None, footer=""):
    engine()
    size = size or A4
    """A one-page document: the center's head, then lines of text."""
    center = Center.get()
    palette = theme_palette.for_center(center)
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=size)
    width, height = size
    _header(pdf, center, palette, width, height, title)
    y = height - 36 * mm
    for line in lines:
        pdf.setFillColorRGB(*_hex("#1b2430"))
        pdf.setFont(fonts.regular(), 11)
        pdf.drawRightString(width - 12 * mm, y, shaped(line))
        y -= 7 * mm
        if y < 20 * mm:
            pdf.showPage()
            _header(pdf, center, palette, width, height, title)
            y = height - 36 * mm
    if footer:
        pdf.setFillColorRGB(*_hex("#616c7a"))
        pdf.setFont(fonts.regular(), 8)
        pdf.drawRightString(width - 12 * mm, 12 * mm, shaped(footer))
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_page():
    engine()
    """The page the test button sends: says what it is, so nobody wonders."""
    center = Center.get()
    return document(
        "ورقة تجربة الطبع",
        [
            center.name or "إدارة السنتر",
            "لو الصفحة دي طلعت من الطابعة، يبقى العنوان والبورت صح.",
            "التاريخ: %s" % __import__("django.utils.timezone", fromlist=["now"]).now().strftime("%Y-%m-%d %H:%M"),
        ],
        footer="طبع تجريبي من برنامج إدارة السنتر",
    )


def card_page(student, subject, barcodes=()):
    engine()
    """The student's card: name, code, and a real QR per subject.

    The QR is the same code the scanner reads on screen (``code#group``), drawn
    as pixels here because a PDF cannot take the SVG.
    """
    from reportlab.lib.units import mm as _mm

    center = Center.get()
    palette = theme_palette.for_center(center)
    buffer = io.BytesIO()
    width, height = CARD_SIZE
    page = canvas.Canvas(buffer, pagesize=(width, height))
    page.setFillColorRGB(*_hex(palette.surface))
    page.rect(0, 0, width, height, stroke=0, fill=1)
    page.setFillColorRGB(*_hex(palette.primary))
    page.rect(width - 6 * _mm, 0, 6 * _mm, height, stroke=0, fill=1)

    from barcode.qr.encoder import qr_matrix

    slot = 0
    for entry in barcodes:
        box = 20 * _mm
        _draw_qr(page, qr_matrix(entry["code"]), 6 * _mm + slot * (box + 3 * _mm), 6 * _mm, box)
        page.setFillColorRGB(*_hex("#1b2430"))
        page.setFont(fonts.regular(), 7)
        page.drawString(6 * _mm + slot * (box + 3 * _mm), 3 * _mm, shaped(entry["label"][:18]))
        slot += 1
        if slot >= 2:
            break

    page.setFillColorRGB(*_hex("#1b2430"))
    page.setFont(fonts.bold(), 12)
    page.drawRightString(width - 10 * _mm, height - 12 * _mm, shaped(student.name))
    page.setFont(fonts.regular(), 10)
    page.drawRightString(width - 10 * _mm, height - 18 * _mm, shaped("كود %s" % student.code))
    page.setFont(fonts.regular(), 9)
    page.drawRightString(width - 10 * _mm, height - 24 * _mm, shaped(subject.name if subject else ""))
    page.setFont(fonts.regular(), 8)
    page.setFillColorRGB(*_hex(palette.primary))
    page.drawRightString(width - 10 * _mm, 6 * _mm, shaped(center.name or "إدارة السنتر"))
    page.showPage()
    page.save()
    return buffer.getvalue()
