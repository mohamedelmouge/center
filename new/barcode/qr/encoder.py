
def _multiply(a, b):
    if a == 0 or b == 0:
        return 0
    return _EXP[_LOG[a] + _LOG[b]]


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


# Imported last: these modules use each other.
from barcode.qr.tables import ECC_LEVEL_M
from barcode.qr.tables import _EXP
from barcode.qr.tables import _LOG
from barcode.qr.tables import _REMAINDER_BITS
from barcode.qr.tables import _choose_version
from barcode.qr.tables import _codewords
from barcode.qr.tables import _interleave
