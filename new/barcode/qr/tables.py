
ECC_LEVEL_M = 0  # the two format bits for level M are 00


_LEVEL_M_BLOCKS = {
    1: (10, 1),
    2: (16, 1),
    3: (26, 1),
    4: (18, 2),
    5: (24, 2),
    6: (16, 4),
}


_TOTAL_CODEWORDS = {1: 26, 2: 44, 3: 70, 4: 100, 5: 134, 6: 172}


_REMAINDER_BITS = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7}


_PAD_BYTES = (0xEC, 0x11)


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


_EXP, _LOG = _build_tables()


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


# Imported last: these modules use each other.
from barcode.qr.encoder import _multiply
