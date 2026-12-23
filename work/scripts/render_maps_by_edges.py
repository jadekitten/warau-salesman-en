"""Find and render every tilemap in the scene-graphics files without knowing the layout.

render_all_backgrounds.py guesses one map position, tile base and width per file and fails on
many files. Here each 64-word window that looks like map data is matched against every possible
tile offset: with the right offset the right edge of one tile continues in the next map cell.
Neighbouring windows with the same offset form a map; its width is the one whose rows continue
vertically. Output: work/ui_audit/bg_maps_edges/<file>_<map offset>_w<width>.png, plus
<file>_rest.png with the tiles no map uses (sprites, in 4-tile-high column order).
Usage: python render_maps_by_edges.py [glob ...]
"""
import contextlib, glob, io, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\bg_maps_edges")
GRAY = np.array([0, 255, 238, 221, 204, 187, 170, 153, 136, 119, 102, 85, 68, 51, 34, 17], np.uint8)
PATS = ["TN_SC*.TSK", "BK_SC*.TSK", "YS_*.CNS", "BA_S*.CNS", "HAIKEI*", "KOIKE*", "MOGURO?*.*", "PRO_C*", "B_GR*",
        "TN_OP*.TSK", "TN_TITLE.TSK", "WS*.CNS", "WSTITLE.TSK"]
WIN = 64


def edges(d):
    """per 16-byte step: 8x8 pixels of the tile starting there"""
    n = (len(d) - 32) // 16 + 1
    a = np.frombuffer(d, np.uint8)
    idx = np.arange(n)[:, None] * 16 + np.arange(32)[None]
    b = a[idx].reshape(n, 8, 4)
    px = np.empty((n, 8, 8), np.uint8)
    px[:, :, 0::2] = b >> 4; px[:, :, 1::2] = b & 15
    return px


def pack(e):
    return (e.astype(np.uint32) << (np.arange(8, dtype=np.uint32) * 4)).sum(1).astype(np.uint32)


def diff(a, b):
    x = a ^ b
    x = x | x >> 1; x = (x | x >> 2) & 0x11111111
    return (x * np.uint32(0x11111111)) >> 28


def work(path):
    with contextlib.redirect_stdout(io.StringIO()):
        from paper_maps import lz77_decomp
    name = os.path.basename(path); p2 = ENG / name
    raw = open(p2 if p2.exists() else path, "rb").read(); name = os.path.basename(path).rstrip(".")
    ds = []
    for il in (True, False):
        with contextlib.suppress(Exception):
            ds.append(lz77_decomp(raw, il))
    d = max(ds, key=len, default=b"")
    if len(d) < 2048:
        return f"{name}: not graphics"
    px = edges(d); n = len(px)
    # edge tables by flip: side seen on the left / right / top / bottom of the drawn cell
    F = {}
    for hf in (0, 1):
        for vf in (0, 1):
            q = px[:, ::-1] if vf else px
            q = q[:, :, ::-1] if hf else q
            F[hf | vf << 1] = (pack(q[:, :, 0]), pack(q[:, :, 7]), pack(q[:, 0]), pack(q[:, 7]))
    T = [np.stack([F[k][s] for k in range(4)]) for s in range(4)]
    W = np.frombuffer(d[:len(d) // 2 * 2], ">u2").astype(np.int64)
    I = W & 0x7FF; K = (W >> 11) & 3
    solid = np.uint32(0x11111111)

    def score(i0, i1, offs, sa, sb):
        ok = I[i0] != I[i1]
        i0, i1 = i0[ok], i1[ok]
        if len(i0) < 12:
            return np.zeros(len(offs))
        pa = offs[:, None] + I[i0][None] * 2; pb = offs[:, None] + I[i1][None] * 2
        good = (pa >= 0) & (pb >= 0) & (pa < n) & (pb < n)
        ea = T[sa][K[i0][None], np.clip(pa, 0, n - 1)]; eb = T[sb][K[i1][None], np.clip(pb, 0, n - 1)]
        flat = (ea == eb) & (ea == (ea & 15) * solid)
        use = good & ~flat
        eq = ((8 - diff(ea, eb)) * use).sum(1)
        cnt = use.sum(1)
        return np.where((good.mean(1) > .9) & (cnt >= 8), eq / np.maximum(cnt, 1) / 8, 0)

    found = []
    for s in range(0, len(W) - WIN, WIN):
        i = I[s:s + WIN]
        st = np.abs(np.diff(i))
        if (st <= 1).sum() < 14 or len(set(i.tolist())) < 12 or len(set((W[s:s + WIN] >> 13).tolist())) > 3:
            continue
        lo = -2 * int(i.min()); hi = n - 2 * int(i.max())
        if hi <= lo:
            continue
        offs = np.arange(lo + lo % 2, hi, 2); a = np.arange(s, s + WIN - 1)
        sc = score(a, a + 1, offs, 1, 0)
        k = int(sc.argmax())
        if sc[k] > .42:
            found.append((s, int(offs[k]), float(sc[k])))
    # merge neighbours whose offsets differ by a few tiles (runs of consecutive tile numbers fit
    # nearly as well one tile off), then re-fit the offset over the whole piece, rows and columns
    segs = []
    for w0, o, c in found:
        g = segs[-1] if segs else None
        if g and w0 - g[1] <= WIN * 2 and min(abs(o - q) for q in g[2]) <= 16:
            g[1] = w0 + WIN; g[2].append(o)
        else:
            segs.append([w0, w0 + WIN, [o]])
    widths = [w for w in range(8, 129)]

    def fit(a, b, offs):
        i0 = np.arange(a, b - 1)
        h = score(i0, i0 + 1, offs, 1, 0)
        best = (-1, 40, int(offs[0]))
        for w in widths:
            if b - a < 2 * w:
                break
            ii = np.arange(a, b - w)
            v = score(ii, ii + w, offs, 3, 2) + (.04 if w in (32, 40, 64) else 0)
            k = int((v + h * .5).argmax())
            best = max(best, (float(v[k] + h[k] * .5), w, int(offs[k])))
        return best

    segs = [[a, b] + list(fit(a, b, np.array(sorted({q + e for q in o for e in range(-4, 5, 2)})))) + [len(o)]
            for a, b, o in segs]
    segs = [(a, b, o, c, (v, w)) for a, b, v, w, o, c in segs]
    used = np.zeros(n + 4096, bool); log = []
    for a, b, o, c, best in segs:
        if c < 2:
            continue
        a2 = max(0, a - WIN); b2 = min(len(W), b + WIN)
        w = best[1]; a2 = max(a - (-(-(a - a2) // w)) * w, a % w)
        cells = np.arange(a2, b2); rows = -(-len(cells) // w)
        im = np.zeros((rows * 8, w * 8), np.uint8)
        for j, c0 in enumerate(cells):
            p = o + int(I[c0]) * 2
            if not 0 <= p < n:
                continue
            if a <= c0 < b:
                used[p] = used[p + 1] = True
            t = px[p]
            if K[c0] & 2: t = t[::-1]
            if K[c0] & 1: t = t[:, ::-1]
            r, q = divmod(j, w)
            im[r * 8:r * 8 + 8, q * 8:q * 8 + 8] = GRAY[t]
        used[a // 8:b // 8] = True
        Image.fromarray(im).save(OUT / f"{name}_{a2 * 2:06x}_w{w}.png")
        log.append(f"{a2 * 2:x}:w{w}/o{o * 16:x}/{best[0]:.2f}")
    rest = [t for t in range(0, n, 2) if not used[t] and px[t].any()]
    if len(rest) > 16:
        cols = 128; H = 4
        rows = -(-len(rest) // (cols * H))
        im = np.zeros((rows * H * 8, cols * 8), np.uint8)
        for j, t in enumerate(rest):
            c, r = divmod(j, H); R, c = divmod(c, cols)
            im[(R * H + r) * 8:(R * H + r) * 8 + 8, c * 8:c * 8 + 8] = GRAY[px[t]]
        Image.fromarray(im).save(OUT / f"{name}_rest.png")
    return f"{name}: rest {len(rest)}; " + " ".join(log)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fs = sorted({f for p in (sys.argv[1:] or PATS) for f in glob.glob(str(EXT / p)) if not f.endswith((".PCM", ".COM"))},
                key=os.path.getsize, reverse=True)
    with ProcessPoolExecutor(min(10, os.cpu_count() or 1)) as ex:
        for r in ex.map(work, fs):
            print(r, flush=True)
