"""Shared helpers for single-screen 40x28 .CNS newspaper pages (map first, tiles at 0x8C0).
A page may be stored as vertical strips of columns (YS_S0502: 24 + 16 columns)."""
import contextlib, io, struct
with contextlib.redirect_stdout(io.StringIO()):
    from inspect_dcopy_dload_full import lz77_decomp
TILE_OFF = 0x8C0


def cells(strips):
    """[(strip width), ...] -> list of (map word index, row, col) for a 40x28 page"""
    out, base, col0 = [], 0, 0
    for w in strips:
        for r in range(28):
            for c in range(w):
                out.append((base + r * w + c, r, col0 + c))
        base += w * 28; col0 += w
    return out


def decode(dec, strips=(40,)):
    grid = [[0] * 320 for _ in range(224)]
    for i, r, c in cells(strips):
        v = struct.unpack_from(">H", dec, i * 2)[0]
        t = v & 0x7FF
        for y in range(8):
            sy = 7 - y if v & 0x1000 else y
            for x in range(8):
                sx = 7 - x if v & 0x800 else x
                b = dec[TILE_OFF + t * 32 + sy * 4 + sx // 2]
                grid[r * 8 + y][c * 8 + x] = (b >> 4) if sx % 2 == 0 else b & 15
    return grid


def encode(dec, grid, strips, changed):
    """re-tile the cells where changed(r, c); other cells keep their tiles. Returns free tile count."""
    cl = cells(strips)
    words = {i: struct.unpack_from(">H", dec, i * 2)[0] for i, _, _ in cl}
    ntiles = (len(dec) - TILE_OFF) // 32
    pinned = {0} | {words[i] & 0x7FF for i, r, c in cl if not changed(r, c)}
    free = [t for t in range(1, ntiles) if t not in pinned]
    cache = {bytes(dec[TILE_OFF + t * 32:TILE_OFF + t * 32 + 32]): t for t in pinned}
    for i, r, c in cl:
        if not changed(r, c):
            continue
        tb = bytes((grid[r * 8 + y][c * 8 + x * 2] << 4) | grid[r * 8 + y][c * 8 + x * 2 + 1]
                   for y in range(8) for x in range(4))
        if tb not in cache:
            assert free, f"out of tiles at row {r} col {c}"
            t = free.pop(0)
            dec[TILE_OFF + t * 32:TILE_OFF + t * 32 + 32] = tb
            cache[tb] = t
        struct.pack_into(">H", dec, i * 2, (words[i] & 0xE000) | cache[tb])
    for t in free:                       # blank unused tiles: helps compression
        dec[TILE_OFF + t * 32:TILE_OFF + t * 32 + 32] = bytes(32)
    return len(free)
