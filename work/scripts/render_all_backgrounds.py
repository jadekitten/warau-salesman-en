"""Inventory helper: decompress every scene-graphics file and render its tilemap(s) to PNG,
so backgrounds that still carry Japanese text can be found by eye.

Two layouts occur:
  * .CNS (cmd-lz): one or more tilemaps first, then 4bpp tiles.
  * .TSK / B_GR* (lz77 ring, first byte literal): tiles first (tile 0 blank), tilemaps after.
Map width is not stored, so it is guessed by vertical smoothness of the rendered image.
Output: work/ui_audit/bg_inventory/<file>_<n>.png (grayscale; colour is not needed to spot text).
Usage: python render_all_backgrounds.py [glob ...]
"""
import contextlib, glob, io, struct, sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
with contextlib.redirect_stdout(io.StringIO()):
    from inspect_dcopy_dload_full import lz77_decomp
    from build_ws_menu1 import decomp_lz

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\bg_maps")
GRAY = [0, 255, 238, 221, 204, 187, 170, 153, 136, 119, 102, 85, 68, 51, 34, 17]


def decomp(raw):
    d = b""
    with contextlib.suppress(Exception):
        d = decomp_lz(raw)
    if len(d) < 2048:
        with contextlib.suppress(Exception):
            d = lz77_decomp(raw, True)
    return d


def tile_px(d, off):
    return [[(d[off + y * 4 + x // 2] >> (4 if x % 2 == 0 else 0)) & 15 for x in range(8)] for y in range(8)]


def render_map(d, words, w, tile_off, base, ntiles):
    h = len(words) // w
    im = Image.new("L", (w * 8, h * 8))
    p = im.load()
    for i, v in enumerate(words[:w * h]):
        t = (v & 0x7FF) - base
        if t <= 0 or t >= ntiles:
            continue
        px = tile_px(d, tile_off + t * 32)
        hf, vf = v & 0x800, v & 0x1000
        r, c = divmod(i, w)
        for y in range(8):
            for x in range(8):
                p[c * 8 + x, r * 8 + y] = GRAY[px[7 - y if vf else y][7 - x if hf else x]]
    return im


def smooth_score(d, words, w, tile_off, base, ntiles):
    """mean abs difference between the bottom row of a tile and the top row of the one below"""
    h = len(words) // w
    if h < 2:
        return 1e9
    tot = n = 0
    for r in range(h - 1):
        for c in range(w):
            a, b = (words[r * w + c] & 0x7FF) - base, (words[(r + 1) * w + c] & 0x7FF) - base
            if not (0 < a < ntiles and 0 < b < ntiles):
                continue
            va, vb = words[r * w + c], words[(r + 1) * w + c]
            pa = tile_px(d, tile_off + a * 32); pb = tile_px(d, tile_off + b * 32)
            ra = pa[0 if va & 0x1000 else 7]; rb = pb[7 if vb & 0x1000 else 0]
            if va & 0x800: ra = ra[::-1]
            if vb & 0x800: rb = rb[::-1]
            tot += sum(x != y for x, y in zip(ra, rb)); n += 8
    return tot / n if n > 50 else 1e9


def best_width(d, words, tile_off, base, ntiles):
    cands = [w for w in range(16, 65) if len(words) >= 3 * w]
    if not cands:
        return None
    return min(cands, key=lambda w: (smooth_score(d, words, w, tile_off, base, ntiles), -(w in (32, 40, 64))))


def cns_layout(d):
    """map words from 0 until a word could not be a map entry; tiles follow"""
    n = len(d) // 2
    ws = struct.unpack_from(">%dH" % n, d)
    nz = [v & 0x7FF for v in ws[:64] if v & 0x7FF]
    base = (min(nz) - 1) if nz and min(nz) > 0x100 else 0
    for i, v in enumerate(ws):
        idx = (v & 0x7FF) - base
        if v & 0x6000 or idx < 0 or idx * 32 >= len(d) - i * 2:
            return list(ws[:i]), i * 2, base
    return [], 0, 0


def tsk_layout(d):
    """tiles from 0; the map is the longest run of map-like words in the second half"""
    n = len(d) // 2
    ws = struct.unpack_from(">%dH" % n, d)
    best = (0, 0)
    i = 0
    while i < n:
        j = i
        while j < n and not ws[j] & 0x6000 and (ws[j] & 0x7FF) * 32 < i * 2:
            j += 1
        if j - i > best[1] - best[0] and any(ws[i:j]):
            best = (i, j)
        i = j + 1
    a, b = best
    return list(ws[a:b]), 0, 0, a * 2


def split_maps(words):
    """maps follow each other; each one numbers its own tiles from 1 in first-use order.
    Returns [(words, tile_base)] where tile_base = tiles used by the earlier maps."""
    out = []
    start, mx, base = 0, 0, 0
    n = len(words)
    for i in range(n):
        v = words[i] & 0x7FF
        if v == 1 and mx > 64 and i - start >= 640 and ((i - start) % 40 == 0 or (i - start) % 32 == 0):
            nxt = [w & 0x7FF for w in words[i:i + 48]]
            if 2 in nxt and max(nxt) < 48:
                out.append((words[start:i], base)); base += mx; start, mx = i, 0
        mx = max(mx, v)
    out.append((words[start:], base))
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pats = sys.argv[1:] or ["TN_SC*", "BK_SC*", "YS_S*", "BA_S*", "HAIKEI*", "KOIKE*", "MOGURO*", "YS_END*",
                            "YS_BTL*", "PRO_C*", "PROS*", "B_GR*", "OPEN*", "BBBB*", "TN_OPT*", "YS_*.CNS"]
    seen = set()
    for pat in pats:
        for f in sorted(glob.glob(str(EXT / pat))):
            name = Path(f).name
            if name in seen:
                continue
            seen.add(name)
            d = decomp(Path(f).read_bytes())
            if len(d) < 2048:
                print(f"{name}: not compressed graphics"); continue
            if name.endswith(".CNS"):
                words, tile_off, base = cns_layout(d)
                ntiles = (len(d) - tile_off) // 32
            else:
                words, tile_off, base, map_off = tsk_layout(d)
                ntiles = map_off // 32
            if len(words) < 64:
                print(f"{name}: no map found ({len(d)}B)"); continue
            for k, (mw, mbase) in enumerate(split_maps(words)):
                if len(mw) < 64:
                    continue
                w = best_width(d, mw, tile_off, base - mbase, ntiles)
                if not w:
                    continue
                im = render_map(d, mw, w, tile_off, base - mbase, ntiles)
                im.save(OUT / f"{name.rstrip('.')}_{k}.png")
                print(f"{name}#{k}: {len(mw)} words, width {w}, tile base {mbase}")


if __name__ == "__main__":
    main()
