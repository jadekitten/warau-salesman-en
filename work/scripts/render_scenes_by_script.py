"""Rebuild the background scenes of Episodes 2, 3 and the prologue exactly as the game does, by
walking the scene scripts instead of guessing map layouts, to check the art for Japanese text.

SEQ_*.SEQ (Episode 2, prologue; loaded at $FF5400): ops used here
  08/09 name.l dst.l | 0A bank name.l dst.l   load+decompress file; dst $080000-$0BFFFF = word RAM $200000+
  B2/A2 src.l vram flag words | B0 n (src.l vram words)*n   tiles to VRAM
  54 src.l count-1 add                                    add a tile base to map words
  50 src.l count-1 bits                                   OR attribute bits
  B3/A1/45 src.l vram plane w-1 h-1 | B1/A7 n (src.l vram)... draw a map
B_PRGxx (Episode 3; loaded at $FF0000):
  0B file 2 | 0C vram words src.l | 1E vram words src.l | 0D n = draw map record n;
  record: src.l flags(800C/8004) w.b h.b vram [add]; graphics start at $200200.
Files come from work/engine when a builder changed them. Output: work/ui_audit/scene_renders/*.png
Each image has a .json beside it (files, map address, size, tile add) for scene_patch.py.
"""
import contextlib, glob, io, json, os, re, struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
WORK = Path(r"H:\salesman\work"); EXT, ENG = WORK / "extracted", WORK / "engine"
OUT = WORK / "ui_audit" / "scene_renders"
GRAY = np.array([0, 255, 238, 221, 204, 187, 170, 153, 136, 119, 102, 85, 68, 51, 34, 17], np.uint8)
CACHE = {}


def load(name):
    if name not in CACHE:
        from paper_maps import lz77_decomp
        p = next((q for b in (ENG, EXT) for q in (b / name, b / name.rstrip(".")) if q.exists()), None)
        best = b""
        if p:
            raw = p.read_bytes()
            for il in ((False,) if name.endswith((".CNS", ".DAT")) else (True,)):
                with contextlib.suppress(Exception):
                    best = lz77_decomp(raw, il)
        CACHE[name] = best
    return CACHE[name]


def pixels(vram, t):
    b = np.frombuffer(bytes(vram[t * 32:t * 32 + 32]), np.uint8).reshape(8, 4)
    px = np.empty((8, 8), np.uint8); px[:, 0::2] = b >> 4; px[:, 1::2] = b & 15
    return px


def draw(vram, words, w, h):
    im = np.zeros((h * 8, w * 8), np.uint8)
    for i, v in enumerate(words):
        px = pixels(vram, v & 0x7FF)
        if v & 0x1000: px = px[::-1]
        if v & 0x800: px = px[:, ::-1]
        r, c = divmod(i, w)
        im[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = px
    return im


def continuity(im):
    a = im[:, 7:-1:8], im[:, 8::8]; b = im[7:-1:8], im[8::8]
    n = e = 0
    for p, q in (a, b):
        n += p.size; e += (p == q).sum()
    return e / max(n, 1)


def rescue(wram, words, w, h):
    """tiles were loaded by a subroutine the walk skips: the map's rectangle is known, so find the
    tile base in word RAM where every shared cell edge continues best. Returns (score, image)."""
    a = np.frombuffer(bytes(wram), np.uint8)
    px = np.empty((len(a) // 32 * 2 - 1, 8, 8), np.uint8)               # tiles at every 16 bytes
    b = np.lib.stride_tricks.sliding_window_view(a, 32)[::16][:len(px)].reshape(-1, 8, 4)
    px = px[:len(b)]; px[:, :, 0::2] = b >> 4; px[:, :, 1::2] = b & 15
    W = np.array(words).reshape(h, w); I = W & 0x7FF; hf = (W >> 11 & 1).astype(bool); vf = (W >> 12 & 1).astype(bool)
    rng = np.random.default_rng(1)
    P = [((r, c), (r, c + 1), 0) for r in range(h) for c in range(w - 1)] + [((r, c), (r + 1, c), 1) for r in range(h - 1) for c in range(w)]
    P = [q for q in P if I[q[0]] != I[q[1]]]
    if len(P) < 20:
        return 0, None
    P = [P[k] for k in rng.permutation(len(P))[:90]]
    n = len(px); offs = np.arange(-2 * int(I.min()), n - 2 * int(I.max()))
    if len(offs) < 1:
        return 0, None
    tot = np.zeros(len(offs)); cnt = np.zeros(len(offs))
    E = {}
    for side, v in (("R", px[:, :, 7]), ("L", px[:, :, 0]), ("B", px[:, 7]), ("T", px[:, 0])):
        E[side] = v
    def edge(cell, side):
        t = offs + 2 * int(I[cell])
        if hf[cell]: side = {"R": "L", "L": "R"}.get(side, side)
        if vf[cell]: side = {"T": "B", "B": "T"}.get(side, side)
        e = E[side][t]
        return e[:, ::-1] if (vf[cell] and side in "RL") or (hf[cell] and side in "TB") else e
    for p0, p1, d in P:
        x, y = (edge(p0, "R"), edge(p1, "L")) if d == 0 else (edge(p0, "B"), edge(p1, "T"))
        use = ~((x == x[:, :1]).all(1) & (y == x[:, :1]).all(1))
        tot += (x == y).sum(1) * use; cnt += 8 * use
    sc = np.where(cnt >= 8 * 12, tot / np.maximum(cnt, 1), 0); k = int(sc.argmax())
    im = np.zeros((h * 8, w * 8), np.uint8)
    for r in range(h):
        for c in range(w):
            t = px[offs[k] + 2 * int(I[r, c])]
            if vf[r, c]: t = t[::-1]
            if hf[r, c]: t = t[:, ::-1]
            im[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = t
    return float(sc[k]), im


class Scene:
    def __init__(self, tag):
        self.tag, self.wram, self.vram, self.pend, self.seen, self.n = tag, bytearray(0x40000), bytearray(0x10000), [], set(), 0
        self.files, self.at = [], {}                # at: file -> word RAM offset it was loaded to

    def save(self, name, im, files, s, w, h, add):
        Image.fromarray(GRAY[im]).save(OUT / (name + ".png"))
        (OUT / (name + ".json")).write_text(json.dumps(dict(at={f: self.at[f] for f in files[-6:]}, map=s, w=w, h=h, add=add)))

    def tiles(self, src, vram, words):
        s = src - 0x200000; n = min(words * 2, 0x10000 - vram, 0x40000 - s)
        if s >= 0 and n > 0:
            self.vram[vram:vram + n] = self.wram[s:s + n]

    def map(self, src, w, h, add, where):
        s = src - 0x200000
        if not (0 <= s and s + w * h * 2 <= 0x40000) or w * h < 12:
            return
        words = [(v + add) & 0xFFFF for v in struct.unpack_from(">%dH" % (w * h), self.wram, s)]
        self.pend.append((words, w, h, where, draw(self.vram, words, w, h), list(self.files), s, add))
        self.cur = None

    def flush(self):
        """tiles may be sent after the map: keep whichever moment fits together better"""
        for words, w, h, where, im0, files, s, add in self.pend:
            im1 = draw(self.vram, words, w, h)
            im = max((im0, im1), key=lambda q: (q.any() and continuity(q), 0))
            if (not im.any() or continuity(im) < .72) and w * h >= 48:
                sc, im2 = rescue(self.wram, words, w, h)
                if im2 is not None and sc > .45:
                    im = im2; where |= 0x100000
            key = im.tobytes()
            if not im.any() or key in self.seen:
                continue
            self.seen.add(key)
            f = "+".join(x.split(".")[0] for x in files[-2:])
            self.save(f"{self.tag}_{where:05x}_{f}_{w}x{h}_{int(continuity(im) * 100)}", im, files, s, w, h, add)
            self.n += 1
        self.pend = []


def seq(path):
    d = Path(path).read_bytes(); w = struct.unpack(">%dH" % (len(d) // 2), d); sc = Scene(Path(path).stem)
    L = lambda i: w[i] << 16 | w[i + 1]
    gfx = lambda i: 0x20 <= w[i] <= 0x23
    i = 0
    while i < len(w) - 40:
        op = w[i]; k = i + 1 if op in (8, 9) else i + 2 if op == 0xA and w[i + 1] < 8 else 0
        if k and w[k] == 0xFF and 0 <= w[k + 1] - 0x5400 < len(d) and 8 <= w[k + 2] <= 0xB:
            o = w[k + 1] - 0x5400; m = re.match(rb"[A-Z][A-Z0-9_]*\.(CNS|DAT)", d[o:o + 12])
            if m:
                sc.flush(); nm = m.group().decode(); g = load(nm); a = L(k + 2) - 0x80000
                g = g[:0x40000 - a]; sc.wram[a:a + len(g)] = g
                if nm.endswith("CNS"): sc.files.append(nm); sc.at[nm] = a
                i = k + 4; continue
        if op in (0xB2, 0xA2) and gfx(i + 1):
            sc.tiles(L(i + 1), w[i + 3], w[i + 5]); i += 6; continue
        if op == 0xB0 and 1 <= w[i + 1] <= 8 and gfx(i + 2):
            for q in range(w[i + 1]):
                j = i + 2 + q * 4
                if q == 0 : src, n = L(j), w[j + 3]
                sc.tiles(src + q * n * 2, w[j + 2] if q == 0 else (w[i + 4] + q * n * 2) & 0xFFFF, n)
                if q == 0 and not gfx(j + 4): pass
            i += 6; continue
        if op == 0x54 and gfx(i + 1):
            s = L(i + 1) - 0x200000
            for q in range(w[i + 3] + 1):
                if s + q * 2 + 2 <= 0x40000:
                    v = struct.unpack_from(">H", sc.wram, s + q * 2)[0]
                    struct.pack_into(">H", sc.wram, s + q * 2, (v + w[i + 4]) & 0xFFFF)
            i += 5; continue
        if op in (0xB3, 0xA1, 0x45) and gfx(i + 1):
            p = i + 5 if w[i + 4] < 8 and w[i + 6] < 64 and op != 0x45 else i + 5
            if w[p] < 128 and w[p + 1] < 64:
                sc.map(L(i + 1), w[p] + 1, w[p + 1] + 1, 0, i * 2)
            i += 7; continue
        if op in (0xB1, 0xA7) and 1 <= w[i + 1] <= 8 and gfx(i + 2):
            if w[i + 6] < 128 and w[i + 7] < 64:
                a, b = w[i + 6] + 1, w[i + 7] + 1
                for q in range(w[i + 1]):
                    sc.map(L(i + 2) + q * a * b * 2, a, b, 0, i * 2 + q)
            i += 8; continue
        i += 1
    sc.flush()
    return f"{sc.tag}: {sc.n} maps, files {len(set(sc.files))}: " + " ".join(sorted(set(sc.files)))


def prg(path):
    from bgr_scene_info import names
    nm = names(); d = Path(path).read_bytes(); w = struct.unpack(">%dH" % (len(d) // 2), d); sc = Scene(Path(path).name.rstrip("."))
    rec = {}
    for i in range(len(w) - 8):
        if 0x20 <= w[i] <= 0x23 and w[i + 2] in (0x800C, 0x8004) and w[i + 3] >> 8 and w[i + 3] & 255:
            rec[i * 2] = (w[i] << 16 | w[i + 1], w[i + 3] >> 8, w[i + 3] & 255, w[i + 5] if w[i + 2] == 0x800C else 0)
    # pointer table to the records
    tab, cur = [], []
    for i in range(0, len(w) - 1):
        pass
    j = 0
    while j < len(w) - 1:
        run = []
        while j < len(w) - 1 and w[j] == 0xFF and w[j + 1] < 0x8000 and (w[j + 1] in rec or run and (w[j + 1] & 1) == 0 and abs(w[j + 1] - run[-1]) < 0x400):
            run.append(w[j + 1]); j += 2
        if sum(r in rec for r in run) > sum(r in rec for r in tab): tab = run
        j += 1 if not run else 0
    unused = set(rec); bad = 0; snaps = []
    snap = lambda: snaps.append((bytes(sc.wram), bytes(sc.vram), list(sc.files)))
    i = 0
    while i < len(w) - 8:
        op = w[i]
        if op == 0xB and w[i + 1] < len(nm) and w[i + 2] in (1, 2) and nm[w[i + 1]].startswith(("B_GR", "BK_")):
            sc.flush(); snap(); g = load(nm[w[i + 1]]); sc.wram[:0x200] = bytes(0x200)
            sc.wram[0x200:0x200 + len(g)] = g[:0x3FE00]; sc.files.append(nm[w[i + 1]]); sc.at[nm[w[i + 1]]] = 0x200; i += 3; continue
        if op in (0xC, 0x1E) and 0x20 <= w[i + 3] <= 0x23:
            sc.tiles(w[i + 3] << 16 | w[i + 4], w[i + 1], w[i + 2]); i += 5; continue
        if op == 0xD and w[i + 1] < len(tab) and sc.files:
            if not snaps or snaps[-1][1] != sc.vram: snap()
            r = rec.get(tab[w[i + 1]])
            if r:
                sc.map(r[0], r[1], r[2], r[3], i * 2); unused.discard(tab[w[i + 1]])
            else: bad += 1
            i += 2; continue
        i += 1
    sc.flush(); snap()
    # records the straight walk never reaches (drawn by subroutines): use the scene state that fits best
    lost = 0
    for o in sorted(unused):
        src, a, b, add = rec[o]; k = src - 0x200000; best = None
        for wr, vr, files in snaps:
            if not files or k < 0 or k + a * b * 2 > 0x40000 or a * b < 12:
                continue
            words = [(v + add) & 0xFFFF for v in struct.unpack_from(">%dH" % (a * b), wr, k)]
            if len({v & 0x6000 for v in words}) > 2 or sum(abs((x & 0x7FF) - (y & 0x7FF)) <= 1 for x, y in zip(words, words[1:])) < a * b / 5:
                continue
            im = draw(vr, words, a, b)
            if im.any() and (best is None or continuity(im) > best[0]):
                best = (continuity(im), im, files, k)
        if not best:
            lost += 1; continue
        if best[0] < .72 and a * b >= 48:
            r = max((rescue(wr, [(v + add) & 0xFFFF for v in struct.unpack_from(">%dH" % (a * b), wr, k)], a, b)
                     for wr in {q[0] for q in snaps if q[2]}), key=lambda q: q[0])
            if r[0] > .45: best = (continuity(r[1]), r[1], best[2], k)
        key = best[1].tobytes()
        if key not in sc.seen:
            sc.seen.add(key); sc.n += 1
            f = "+".join(x.rstrip(".") for x in best[2][-2:])
            sc.save(f"{sc.tag}_r{o:04x}_{f}_{a}x{b}_{int(best[0] * 100)}", best[1], best[2], k, a, b, add)
    return f"{sc.tag}: {sc.n} maps, table {len(tab)}, records {len(rec)} ({len(unused)} by best fit, {lost} unresolved), files " + " ".join(sorted(set(sc.files)))


def run(f):
    with contextlib.redirect_stdout(io.StringIO()):
        return (seq if "SEQ_" in f else prg)(f)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fs = [f for p in (sys.argv[1:] or ["SEQ_*.SEQ", "B_PRG*"]) for f in sorted(glob.glob(str(EXT / p)))]
    with ProcessPoolExecutor(min(16, os.cpu_count() or 1)) as ex:
        for r in ex.map(run, fs):
            print(r, flush=True)
