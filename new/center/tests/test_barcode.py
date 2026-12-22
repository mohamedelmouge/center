"""The barcode must be readable by a standard scanner, so these tests decode it back."""
import re

from django.test import SimpleTestCase

from barcode.code128 import CODE128_PATTERNS
from barcode.code128 import barcode_svg
from barcode.code128 import code128_values


def decode_svg(svg, module_width=1.6):
    """Read the bars back out of the rendered SVG and decode the Code 128B payload."""
    rects = [
        (float(x), float(w))
        for x, w in re.findall(r'<rect x="([\d.]+)" y="0" width="([\d.]+)"', svg)
    ]
    rects.sort()
    widths = []
    for index, (x, width) in enumerate(rects):
        widths.append(round(width / module_width))
        if index + 1 < len(rects):
            gap = rects[index + 1][0] - (x + width)
            widths.append(round(gap / module_width))
    digits = "".join(str(w) for w in widths)
    values = []
    position = 0
    while position < len(digits):
        chunk = digits[position : position + 6]
        if chunk not in CODE128_PATTERNS:
            chunk = digits[position : position + 7]
        values.append(CODE128_PATTERNS.index(chunk))
        position += len(chunk)
    # values: START, data..., checksum, STOP
    data = values[1:-2]
    text = "".join(chr(value + 32) for value in data)
    checksum = values[-2]
    expected = (values[0] + sum(value * (index + 1) for index, value in enumerate(data))) % 103
    return {"text": text, "checksum": checksum, "expected": expected, "stop": values[-1]}


class BarcodeTests(SimpleTestCase):
    def test_checksum_matches_the_standard(self):
        # "1001": start 104, then 17,16,16,17 with weights 1..4 -> 269 % 103 = 63
        values = code128_values("1001")
        self.assertEqual(values[0], 104)
        self.assertEqual(values[1:-2], [17, 16, 16, 17])
        self.assertEqual(values[-2], 63)
        self.assertEqual(values[-1], 106)

    def test_rendered_svg_decodes_back_to_the_code(self):
        for code in ("1001", "1015", "ABC123", "20260001"):
            decoded = decode_svg(barcode_svg(code))
            self.assertEqual(decoded["text"], code, code)
            self.assertEqual(decoded["checksum"], decoded["expected"], code)
            self.assertEqual(decoded["stop"], 106)

    def test_different_codes_produce_different_bars(self):
        self.assertNotEqual(barcode_svg("1001"), barcode_svg("1002"))

    def test_label_is_escaped(self):
        self.assertNotIn("<script>", barcode_svg("<script>"))
