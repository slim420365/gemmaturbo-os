"""Zero-Dependency Pure-Python QR Code SVG Generator (ISO/IEC 18004, Versions 1–4, ECC-L, Byte Mode).

Used by Gemma Bench v3.1.0 Phone Link so technicians can scan the LAN URL directly
with a phone camera—100% offline with zero external libraries.
"""
from __future__ import annotations

# (version, size, data_codewords, ec_codewords, alignment_centers)
_VERSIONS = [
    (1, 21, 19, 7, []),
    (2, 25, 34, 10, [6, 18]),
    (3, 29, 55, 15, [6, 22]),
    (4, 33, 80, 20, [6, 26]),
]

# Precomputed GF(256) log/exp tables with primitive polynomial 0x11d
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        nxt = [0] * (len(poly) + 1)
        g = _GF_EXP[i]
        for j, coeff in enumerate(poly):
            nxt[j] ^= coeff
            nxt[j + 1] ^= _gf_mul(coeff, g)
        poly = nxt
    return poly


def _rs_encode(data: list[int], ec_len: int) -> list[int]:
    gen = _rs_generator_poly(ec_len)
    res = list(data) + [0] * ec_len
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


def _format_bits(mask: int) -> int:
    # ECC Level L = 01 (2 bits) + 3-bit mask -> 5-bit data
    data = (0b01 << 3) | (mask & 0b111)
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ (0x537 if (rem >> 9) & 1 else 0)
    return ((data << 10) | rem) ^ 0x5412


def _make_matrix(text: str) -> list[list[int]]:
    raw = text.encode("utf-8")
    chosen = None
    for v, sz, dcw, ecw, align in _VERSIONS:
        if len(raw) <= dcw - 2:
            chosen = (v, sz, dcw, ecw, align)
            break
    if chosen is None:
        raw = raw[:78]
        chosen = _VERSIONS[-1]

    _, size, dcw, ecw, align = chosen

    # Build bitstream: Mode (0100 Byte) + 8-bit length + bytes + terminator + pad
    bits: list[int] = []
    def _push(val: int, n: int) -> None:
        for shift in range(n - 1, -1, -1):
            bits.append((val >> shift) & 1)

    _push(0b0100, 4)
    _push(len(raw), 8)
    for b in raw:
        _push(b, 8)
    max_bits = dcw * 8
    _push(0, min(4, max_bits - len(bits)))
    while len(bits) % 8 != 0:
        bits.append(0)
    codewords = [int("".join(str(b) for b in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
    pad_bytes = (0xEC, 0x11)
    pidx = 0
    while len(codewords) < dcw:
        codewords.append(pad_bytes[pidx & 1])
        pidx += 1

    ec = _rs_encode(codewords, ecw)
    full_cw = codewords + ec
    data_bits: list[int] = []
    for cw in full_cw:
        for shift in range(7, -1, -1):
            data_bits.append((cw >> shift) & 1)

    # Create grid: -1 = empty, 0 = white, 1 = black
    grid = [[-1] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def _set(r: int, c: int, val: int) -> None:
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = val
            reserved[r][c] = True

    def _finder(r0: int, c0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_core = 2 <= dr <= 4 and 2 <= dc <= 4
                    _set(r, c, 1 if (in_outer and (on_border or in_core)) else 0)

    _finder(0, 0)
    _finder(0, size - 7)
    _finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        _set(6, i, 1 if i % 2 == 0 else 0)
        _set(i, 6, 1 if i % 2 == 0 else 0)

    # Alignment patterns
    for r0 in align:
        for c0 in align:
            if reserved[r0][c0]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (max(abs(dr), abs(dc)) in (0, 2)) else 0
                    _set(r0 + dr, c0 + dc, val)

    # Reserve format info areas + dark module
    for i in range(9):
        if i != 6:
            reserved[8][i] = True
            reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
        reserved[size - 1 - i][8] = True
    _set(size - 8, 8, 1)

    # Place data bits in upward/downward 2-column zigzag
    bidx = 0
    col = size - 1
    up = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if up else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    bit = data_bits[bidx] if bidx < len(data_bits) else 0
                    bidx += 1
                    # Apply Mask 0: (r + c) % 2 == 0
                    if (r + c) % 2 == 0:
                        bit ^= 1
                    grid[r][c] = bit
        col -= 2
        up = not up

    # Write format info for ECC-L + Mask 0
    fbits = _format_bits(0)
    coords1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
               (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    coords2 = [(size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
               (size - 5, 8), (size - 6, 8), (size - 7, 8),
               (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
               (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1)]
    for i in range(15):
        bit = (fbits >> (14 - i)) & 1
        r1, c1 = coords1[i]
        r2, c2 = coords2[i]
        grid[r1][c1] = bit
        grid[r2][c2] = bit

    return grid


def generate_qr_svg(text: str, module_px: int = 6, quiet: int = 4) -> str:
    """Return a clean, high-contrast inline SVG QR code string."""
    grid = _make_matrix(text)
    n = len(grid)
    total = (n + quiet * 2) * module_px
    rects: list[str] = []
    for r, row in enumerate(grid):
        for c, val in enumerate(row):
            if val == 1:
                x = (c + quiet) * module_px
                y = (r + quiet) * module_px
                rects.append(f'<rect x="{x}" y="{y}" width="{module_px}" height="{module_px}"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="184" height="184" shape-rendering="crispEdges" role="img" aria-label="Phone Link QR Code">'
        f'<rect width="{total}" height="{total}" fill="#ffffff"/>'
        f'<g fill="#000000">{"".join(rects)}</g></svg>'
    )
