"""The same QR, drawn as pixels.

The screens use the SVG version; a PDF needs a bitmap. Both take their modules
from ``qr_matrix``, so a card printed on paper carries exactly the code the
camera scanner reads on screen: the same text, the same encoding, no second
implementation that could drift.
"""
from __future__ import annotations

import io

from PIL import Image

from barcode.qr.encoder import qr_matrix

QUIET = 4


def qr_image(text, module_px=8, quiet=QUIET, dark=(17, 17, 17), light=(255, 255, 255)):
    """A PIL image of ``text`` as a QR code."""
    matrix = qr_matrix(text)
    size = len(matrix)
    side = (size + quiet * 2) * module_px
    image = Image.new("RGB", (side, side), light)
    pixels = image.load()
    for y, row in enumerate(matrix):
        for x, cell in enumerate(row):
            if not cell:
                continue
            left = (x + quiet) * module_px
            top = (y + quiet) * module_px
            for dy in range(module_px):
                for dx in range(module_px):
                    pixels[left + dx, top + dy] = dark
    return image


def qr_png(text, module_px=8):
    """The same image as PNG bytes."""
    buffer = io.BytesIO()
    qr_image(text, module_px).save(buffer, format="PNG")
    return buffer.getvalue()
