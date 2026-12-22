"""QR code rendering (SVG), written here so the server needs no extra package.

The center prints one card per student per subject; the card carries a QR that
holds the same text the old Code 128 barcode held (``1001#G3``, or the student
code alone for an old card). The phone scanner reads it with ZXing.

Only what a card needs is implemented: byte mode, error correction level M,
versions 1 to 6 (up to 108 bytes - a card code is under 20), the standard mask
selection and the standard format information. Everything follows ISO/IEC
18004; the tables are the ones every encoder ships with.

The result is checked against a real decoder in the tests: the matrix is fed to
ZXing and the text has to come back unchanged.
"""

from django.utils.html import escape
from django.utils.safestring import mark_safe

ECC_LEVEL_M = 0  # the two format bits for level M are 00

# (version, ec codewords per block, number of blocks) for level M, versions 1-6.
# In this range every block of a version holds the same number of data codewords.
_LEVEL_M_BLOCKS = {
    1: (10, 1),
    2: (16, 1),
    3: (26, 1),
    4: (18, 2),
    5: (24, 2),
    6: (16, 4),
}

# Total codewords in the symbol, per version (data + error correction).
_TOTAL_CODEWORDS = {1: 26, 2: 44, 3: 70, 4: 100, 5: 134, 6: 172}

# Bits left over after the codewords fill the symbol.
_REMAINDER_BITS = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7}

_PAD_BYTES = (0xEC, 0x11)

# --------------------------------------------------------------------- Galois field


def _build_tables():
    exp = [0] * 512
    log = [0] * 256
    value = 1
    for index in range(255):
        exp[index] = value
        log[value] = index
        value <<= 1
        if value & 0x100:
            value ^= 0x11D
    for index in range(255, 512):
        exp[index] = exp[index - 255]
    return exp, log


_EXP, _LOG = _build_tables()


def _multiply(a, b):
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


def _rs_generator(count):
    """The generator polynomial for `count` error-correction codewords."""
    poly = [1]
    for index in range(count):
        factor = _EXP[index]
        nxt = [0] * (len(poly) + 1)
        for pos, coefficient in enumerate(poly):
            nxt[pos] ^= coefficient
            nxt[pos + 1] ^= _multiply(coefficient, factor)
        poly = nxt
    return poly


def _rs_remainder(data, count):
    """Reed-Solomon error-correction codewords for one block."""
    generator = _rs_generator(count)
    remainder = list(data) + [0] * count
    for index in range(len(data)):
        lead = remainder[index]
        if lead == 0:
            continue
        for offset, coefficient in enumerate(generator):
            remainder[index + offset] ^= _multiply(coefficient, lead)
    return remainder[-count:]


# ------------------------------------------------------------------ data encoding


def _capacity_bytes(version):
    ec_per_block, blocks = _LEVEL_M_BLOCKS[version]
    return _TOTAL_CODEWORDS[version] - ec_per_block * blocks


def _choose_version(length):
    for version in sorted(_LEVEL_M_BLOCKS):
        # 4 bits mode + 8 bits character count + the bytes themselves
        if 4 + 8 + 8 * length <= _capacity_bytes(version) * 8:
            return version
    raise ValueError("النص أطول من اللي الـ QR بيدعمه (%d بايت)" % _capacity_bytes(6))


def _codewords(payload, version):
    bits = []

    def put(value, width):
        for shift in range(width - 1, -1, -1):
            bits.append((value >> shift) & 1)

    put(0b0100, 4)                 # byte mode
    put(len(payload), 8)           # character count, 8 bits for versions 1-9
    for byte in payload:
        put(byte, 8)

    capacity = _capacity_bytes(version) * 8
    bits.extend([0] * min(4, capacity - len(bits)))     # terminator
    while len(bits) % 8:
        bits.append(0)

    data = [int("".join(str(bit) for bit in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
    index = 0
    while len(data) < _capacity_bytes(version):
        data.append(_PAD_BYTES[index % 2])
        index += 1
    return data


def _interleave(data, version):
    ec_per_block, blocks = _LEVEL_M_BLOCKS[version]
    per_block = len(data) // blocks
    chunks = [data[i * per_block:(i + 1) * per_block] for i in range(blocks)]
    errors = [_rs_remainder(chunk, ec_per_block) for chunk in chunks]

    out = []
    for position in range(per_block):
        for chunk in chunks:
            out.append(chunk[position])
    for position in range(ec_per_block):
        for block in errors:
            out.append(block[position])
    return out


# ------------------------------------------------------------------- matrix build


def _blank(size):
    return [[False] * size for _ in range(size)]


def _place_finder(matrix, reserved, top, left):
    size = len(matrix)
    for dy in range(-1, 8):
        for dx in range(-1, 8):
            y, x = top + dy, left + dx
            if not (0 <= y < size and 0 <= x < size):
                continue
            reserved[y][x] = True
            inside = 0 <= dy <= 6 and 0 <= dx <= 6
            dark = inside and (
                dy in (0, 6) or dx in (0, 6) or (2 <= dy <= 4 and 2 <= dx <= 4)
            )
            matrix[y][x] = dark


def _place_alignment(matrix, reserved, cy, cx):
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            reserved[cy + dy][cx + dx] = True
            matrix[cy + dy][cx + dx] = max(abs(dy), abs(dx)) != 1


def _place_timing(matrix, reserved):
    size = len(matrix)
    for index in range(8, size - 8):
        dark = index % 2 == 0
        reserved[6][index] = True
        matrix[6][index] = dark
        reserved[index][6] = True
        matrix[index][6] = dark


def _reserve_format(reserved):
    size = len(reserved)
    for index in range(9):
        reserved[8][index] = True
        reserved[index][8] = True
    for index in range(8):
        reserved[8][size - 1 - index] = True
        reserved[size - 1 - index][8] = True


def _draw_format(matrix, mask):
    size = len(matrix)
    data = (ECC_LEVEL_M << 3) | mask
    remainder = data << 10
    generator = 0b10100110111
    for shift in range(4, -1, -1):
        if remainder & (1 << (shift + 10)):
            remainder ^= generator << shift
    bits = ((data << 10) | remainder) ^ 0b101010000010010

    def put(x, y, value):
        matrix[y][x] = bool(value)

    for index in range(6):
        put(8, index, (bits >> index) & 1)
    put(8, 7, (bits >> 6) & 1)
    put(8, 8, (bits >> 7) & 1)
    put(7, 8, (bits >> 8) & 1)
    for index in range(9, 15):
        put(14 - index, 8, (bits >> index) & 1)

    for index in range(8):
        put(size - 1 - index, 8, (bits >> index) & 1)
    for index in range(8, 15):
        put(8, size - 15 + index, (bits >> index) & 1)
    put(8, size - 8, 1)          # the always-dark module


def _place_data(matrix, reserved, codewords, version):
    size = len(matrix)
    bits = []
    for byte in codewords:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    bits.extend([0] * _REMAINDER_BITS[version])

    index = 0
    right = size - 1
    while right > 0:
        if right == 6:
            right = 5
        upward = ((right + 1) & 2) == 0
        for vert in range(size):
            y = (size - 1 - vert) if upward else vert
            for offset in range(2):
                x = right - offset
                if reserved[y][x]:
                    continue
                matrix[y][x] = bool(bits[index]) if index < len(bits) else False
                index += 1
        right -= 2


def _mask_bit(mask, x, y):
    if mask == 0:
        return (x + y) % 2 == 0
    if mask == 1:
        return y % 2 == 0
    if mask == 2:
        return x % 3 == 0
    if mask == 3:
        return (x + y) % 3 == 0
    if mask == 4:
        return (y // 2 + x // 3) % 2 == 0
    if mask == 5:
        return (x * y) % 2 + (x * y) % 3 == 0
    if mask == 6:
        return ((x * y) % 2 + (x * y) % 3) % 2 == 0
    return ((x + y) % 2 + (x * y) % 3) % 2 == 0


def _apply_mask(matrix, reserved, mask):
    size = len(matrix)
    out = [row[:] for row in matrix]
    for y in range(size):
        for x in range(size):
            if reserved[y][x]:
                continue
            if _mask_bit(mask, x, y):
                out[y][x] = not out[y][x]
    return out


def _penalty(matrix):
    size = len(matrix)
    score = 0

    # rule 1: runs of five or more
    for line in list(matrix) + [list(column) for column in zip(*matrix)]:
        run = 1
        for index in range(1, size):
            if line[index] == line[index - 1]:
                run += 1
            else:
                if run >= 5:
                    score += 3 + (run - 5)
                run = 1
        if run >= 5:
            score += 3 + (run - 5)

    # rule 2: 2x2 blocks of one colour
    for y in range(size - 1):
        for x in range(size - 1):
            block = matrix[y][x]
            if block == matrix[y][x + 1] == matrix[y + 1][x] == matrix[y + 1][x + 1]:
                score += 3

    # rule 3: finder-like patterns
    pattern_a = [True, False, True, True, True, False, True, False, False, False, False]
    pattern_b = list(reversed(pattern_a))
    for line in list(matrix) + [list(column) for column in zip(*matrix)]:
        for start in range(size - 10):
            window = line[start:start + 11]
            if window == pattern_a or window == pattern_b:
                score += 40

    # rule 4: balance of dark modules
    dark = sum(1 for row in matrix for cell in row if cell)
    percent = dark * 100 // (size * size)
    score += 10 * (abs(percent - 50) // 5)
    return score


def qr_matrix(text):
    """Return the QR matrix for `text` as a list of rows of True (dark) / False."""
    payload = str(text).encode("utf-8")
    if not payload:
        raise ValueError("مفيش نص يتعمله QR")
    version = _choose_version(len(payload))
    size = 17 + 4 * version

    matrix = _blank(size)
    reserved = [[False] * size for _ in range(size)]

    _place_finder(matrix, reserved, 0, 0)
    _place_finder(matrix, reserved, 0, size - 7)
    _place_finder(matrix, reserved, size - 7, 0)
    _place_timing(matrix, reserved)
    if version >= 2:
        _place_alignment(matrix, reserved, size - 7, size - 7)
    _reserve_format(reserved)

    codewords = _interleave(_codewords(payload, version), version)
    _place_data(matrix, reserved, codewords, version)

    best = None
    best_score = None
    for mask in range(8):
        candidate = _apply_mask(matrix, reserved, mask)
        _draw_format(candidate, mask)
        score = _penalty(candidate)
        if best_score is None or score < best_score:
            best, best_score = candidate, score
    return best


def qr_svg(text, module=3.0, quiet=4, dark="#111111"):
    """Render `text` as an inline SVG QR code, safe for direct template output.

    `module` is the size of one square in pixels, `quiet` the number of empty
    modules kept around the code (the standard asks for at least 4).
    """
    matrix = qr_matrix(text)
    size = len(matrix)
    module = float(module)
    total = (size + quiet * 2) * module
    parts = []
    for y, row in enumerate(matrix):
        run_start = None
        for x in range(size + 1):
            dark_cell = x < size and row[x]
            if dark_cell and run_start is None:
                run_start = x
            elif not dark_cell and run_start is not None:
                parts.append(
                    '<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f"/>'
                    % (
                        (run_start + quiet) * module,
                        (y + quiet) * module,
                        (x - run_start) * module,
                        module,
                    )
                )
                run_start = None
    return mark_safe(
        '<svg class="qr" xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" '
        'viewBox="0 0 %.0f %.0f" shape-rendering="crispEdges" role="img" '
        'aria-label="%s">'
        '<rect width="100%%" height="100%%" fill="#ffffff"/>'
        '<g fill="%s">%s</g></svg>'
        % (total, total, total, total, escape(str(text)), dark, "".join(parts))
    )


