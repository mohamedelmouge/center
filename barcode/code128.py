from django.utils.html import escape
from django.utils.safestring import mark_safe

CODE128_PATTERNS = [
    "212222", "222122", "222221", "121223", "121322", "131222",
    "122213", "122312", "132212", "221213", "221312", "231212",
    "112232", "122132", "122231", "113222", "123122", "123221",
    "223211", "221132", "221231", "213212", "223112", "312131",
    "311222", "321122", "321221", "312212", "322112", "322211",
    "212123", "212321", "232121", "111323", "131123", "131321",
    "112313", "132113", "132311", "211313", "231113", "231311",
    "112133", "112331", "132131", "113123", "113321", "133121",
    "313121", "211331", "231131", "213113", "213311", "213131",
    "311123", "311321", "331121", "312113", "312311", "332111",
    "314111", "221411", "431111", "111224", "111422", "121124",
    "121421", "141122", "141221", "112214", "112412", "122114",
    "122411", "142112", "142211", "241211", "221114", "413111",
    "241112", "134111", "111242", "121142", "121241", "114212",
    "124112", "124211", "411212", "421112", "421211", "212141",
    "214121", "412121", "111143", "111341", "131141", "114113",
    "114311", "411113", "411311", "113141", "114131", "311141",
    "411131", "211412", "211214", "211232", "2331112",
]


START_B = 104


STOP = 106


def code128_values(text):
    """Return the symbol values for `text` in Code 128B, with start, checksum and stop."""
    values = [START_B]
    for ch in str(text):
        code = ord(ch)
        if code < 32 or code > 126:
            continue
        values.append(code - 32)
    total = START_B
    for index in range(1, len(values)):
        total += values[index] * index
    values.append(total % 103)
    values.append(STOP)
    return values


def barcode_svg(text, module_width=1.6, height=56, quiet_modules=10):
    """Render `text` as an inline SVG barcode. Safe for direct template output."""
    module_width = float(module_width)
    height = float(height)
    quiet = quiet_modules * module_width
    x = quiet
    rects = []
    for value in code128_values(text):
        pattern = CODE128_PATTERNS[value]
        for index, digit in enumerate(pattern):
            width = int(digit) * module_width
            if index % 2 == 0:
                rects.append(
                    '<rect x="%.2f" y="0" width="%.2f" height="%.2f" />' % (x, width, height)
                )
            x += width
    total = x + quiet
    label = escape(str(text))
    return mark_safe(
        '<svg viewBox="0 0 %.2f %.2f" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg" '
        'role="img" aria-label="%s"><g fill="#101828">%s</g></svg>'
        % (total, height, label, "".join(rects))
    )
