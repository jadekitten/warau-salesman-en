"""Edit any picture found by render_scenes_by_script.py and write it back into its scene file.

pic = Pic(file); v = pic.view("B_PRG04_r4e76"); v.grid[y][x] = nibble ...; v.commit(); pic.save()

Each render has a .json giving the map's address. The tiles' address is worked out by matching the
rendered cells against the decompressed file (tile offset - 32 * tile number is constant per picture).
A changed cell gets a tile slot that was used only by changed cells of this picture: slots that any
other rendered picture of the file, or any unchanged cell, points at are never touched.
The file's stream is re-encoded to its exact length (cmdlz_exact)."""
import glob, json, struct, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from paper_maps import lz77_decomp
from cmdlz_exact import compress_exact
from scene_edit import first_stream_len

WORK = Path(r"H:\salesman\work"); EXT, ENG = WORK / "extracted", WORK / "engine"
REN, PREV = WORK / "ui_audit" / "scene_renders", WORK / "ui_audit" / "scene_patch"
NIB = np.zeros(256, np.uint8)
for _n, _g in enumerate([0, 255, 238, 221, 204, 187, 170, 153, 136, 119, 102, 85, 68, 51, 34, 17]):
    NIB[_g] = _n


def flips(b):
    """the four orientations of a tile: (map flags, bytes)"""
    rows = [b[i:i + 4] for i in range(0, 32, 4)]
    h = [bytes((v >> 4 | v << 4) & 255 for v in r[::-1]) for r in rows]
    return (0, b), (0x800, b"".join(h)), (0x1000, b"".join(rows[::-1])), (0x1800, b"".join(h[::-1]))


class Pic:
    def __init__(self, name, chain=False, at=0):
        """chain: start from the copy another builder already changed in work/engine
        at: file offset of the compressed stream to edit (the first by default)"""
        self.name, self.il1 = name, not name.endswith(".CNS")
        self.path = next(p for p in (EXT / name, EXT / (name + ".")) if p.exists())
        self.raw = ((ENG / self.path.name) if chain else self.path).read_bytes()
        self.head, self.raw = self.raw[:at], self.raw[at:]
        self.dec = bytearray(lz77_decomp(self.raw, self.il1))
        self.orig = bytes(self.dec)
        self.src = bytes(lz77_decomp(self.path.read_bytes()[at:], self.il1))
        self.where = defaultdict(list)                      # tile bytes -> offsets (tiles sit on 2-byte bounds)
        for o in range(0, len(self.orig) - 31, 2):
            self.where[self.orig[o:o + 32]].append(o)
        self.maps = {}
        for j in glob.glob(str(REN / "*.json")) if not at else ():
            m = json.loads(Path(j).read_text())
            for f, a in m["at"].items():
                if f.rstrip(".") == name.rstrip("."):
                    self.locate(Path(j).stem, m, a)

    def locate(self, tag, m, at):
        off, n = m["map"] - at, m["w"] * m["h"]
        if off < 0 or off + n * 2 > len(self.dec):
            return
        words = struct.unpack_from(">%dH" % n, self.orig, off)
        im = NIB[np.array(Image.open(REN / (tag + ".png")))]
        votes = Counter(); cells = []
        for i, w in enumerate(words):
            r, c = divmod(i, m["w"])
            t = im[r * 8:r * 8 + 8, c * 8:c * 8 + 8]
            if w & 0x1000: t = t[::-1]
            if w & 0x800: t = t[:, ::-1]
            b = bytes((t[:, 0::2] << 4 | t[:, 1::2]).astype(np.uint8).tobytes())
            cells.append(b)
            if len(set(b)) > 2:
                for o in self.where.get(b, ())[:40]:
                    votes[o - (w & 0x7FF) * 32] += 1
        rich = sum(len(set(b)) > 2 for b in cells)
        if not votes or votes.most_common(1)[0][1] < max(4, rich * .1):
            return
        # tiles may be sent in several blocks: each cell takes the best-voted base that really matches it
        order = [b for b, v in votes.most_common(12) if v >= max(3, rich * .02)]
        base = []
        for w, b in zip(words, cells):
            t = (w & 0x7FF) * 32
            base.append(next((q for q in order if 0 <= q + t and self.orig[q + t:q + t + 32] == b), None))
        # plain tiles match by coincidence: a base must be backed by several patterned cells
        n = Counter(q for q, b in zip(base, cells) if len(set(b)) > 2)
        base = [q if n[q] >= 5 else None for q in base]
        self.maps[tag] = (off, m["w"], m["h"], base)

    def add(self, tag, off, w, h, base):
        """register a map the renderer did not find: one tile base for the whole map"""
        n = [base + (v & 0x7FF) * 32 for v in struct.unpack_from(">%dH" % (w * h), self.dec, off)]
        self.maps[tag] = (off, w, h, [base if o + 32 <= len(self.dec) else None for o in n])
        return View(self, tag)

    def strips(self, off, n, h, base, sw=8):
        """n maps of sw x h cells stored one after the other, each with its own tiles (also one after the
        other, the first set at `base`), edited as one picture"""
        vs = []
        for k in range(n):
            a = off + k * sw * h * 2
            vs.append(self.add(f"strip_{a:x}", a, sw, h, base))
            base += (max(v & 0x7FF for v in vs[-1].words) + 1) * 32
        return Strips(vs)

    def view(self, prefix):
        tag = next(t for t in sorted(self.maps) if t.startswith(prefix))
        return View(self, tag)

    def save(self):
        slot = first_stream_len(self.raw, self.il1)
        comp = compress_exact(bytes(self.dec), slot, self.il1)
        assert lz77_decomp(comp, self.il1) == bytes(self.dec)
        out = comp + self.raw[slot:]
        assert len(out) == len(self.raw)
        (ENG / self.path.name).write_bytes(self.head + out)
        print(f"{self.path.name}: saved, stream {slot}B re-encoded exactly")


class View:
    def __init__(self, pic, tag):
        self.p, self.tag = pic, tag
        self.off, self.w, self.h, self.base = pic.maps[tag]
        self.addr = [self.off + 2 * k for k in range(self.w * self.h)]
        self.words = [struct.unpack_from(">H", pic.dec, a)[0] for a in self.addr]
        self.known = [b is not None for b in self.base]
        self.grid = [[0] * (self.w * 8) for _ in range(self.h * 8)]
        for i, v in enumerate(self.words):
            if self.base[i] is None:
                continue
            r, c = divmod(i, self.w); o = self.base[i] + (v & 0x7FF) * 32
            for y in range(8):
                for x in range(8):
                    b = pic.dec[o + (7 - y if v & 0x1000 else y) * 4 + (7 - x if v & 0x800 else x) // 2]
                    self.grid[r * 8 + y][c * 8 + x] = b >> 4 if (x ^ (7 if v & 0x800 else 0)) % 2 == 0 else b & 15
        self.old = [row[:] for row in self.grid]

    def cell(self, g, i):
        r, c = divmod(i, self.w)
        return bytes(g[r * 8 + y][c * 8 + x] << 4 | g[r * 8 + y][c * 8 + x + 1] for y in range(8) for x in range(0, 8, 2))

    def commit(self, extra=()):
        """extra: byte offsets of tiles known to be free. Returns the slots left over"""
        d = self.p.dec
        ch = [i for i in range(self.w * self.h) if self.cell(self.grid, i) != self.cell(self.old, i)]
        assert all(self.known[i] for i in ch), "edited a cell whose tile address is unknown"
        main = Counter(self.base[i] for i in ch).most_common(1)[0][0]
        own = [self.base[i] + (v & 0x7FF) * 32 for i, v in enumerate(self.words) if self.base[i] == main]
        lo, hi = min(own), max(own)                         # inside this picture's own tile block, tiles that
        used = set()                                        # do not start on its 32-byte steps are chance matches
        chs = set(ch); cha = {self.addr[i] for i in ch}
        for tag, (off, w, h, base) in self.p.maps.items():
            ws = struct.unpack_from(">%dH" % (w * h), d, off)
            for i, v in enumerate(ws):
                if base[i] is None or off <= -1:
                    continue
                a = off + i * 2
                if a in cha:
                    continue
                o = base[i] + (v & 0x7FF) * 32
                if not (lo <= o <= hi and (o - main) % 32):
                    used.add(o)
        clash = lambda o: any(k in used for k in range(o - 30, o + 32, 2))
        free = sorted({main + (self.words[i] & 0x7FF) * 32 for i in ch if self.base[i] == main} | set(extra))
        free = [o for o in free if not clash(o) and 0 <= (o - main) // 32 < 0x800]
        cache = {}
        for i, v in enumerate(self.words):                   # unchanged cells' tiles can be reused, flipped or not
            if i not in chs and self.base[i] == main:
                for fl, b in flips(bytes(d[main + (v & 0x7FF) * 32:][:32])):
                    cache.setdefault(b, (v & 0x7FF, fl))
        total = len(free)
        need = {min(b for _, b in flips(self.cell(self.grid, i))) for i in ch if self.cell(self.grid, i) not in cache}
        print(f"  {self.p.name} {self.tag.split('_B_')[0]}: {len(ch)} cells changed, {len(need)} new tiles, {total} free")
        if len(need) > total:
            raise RuntimeError("out of tile slots")
        for i in ch:
            b = self.cell(self.grid, i)
            if b not in cache:
                o = free.pop(0); d[o:o + 32] = b
                for fl, q in flips(b):
                    cache.setdefault(q, ((o - main) // 32, fl))
            t, fl = cache[b]
            v = self.words[i] & 0xE000 | fl | t
            struct.pack_into(">H", d, self.addr[i], v); self.words[i] = v; self.base[i] = main
        self.old = [row[:] for row in self.grid]
        self.preview()
        return free

    def preview(self, scale=3):
        PREV.mkdir(parents=True, exist_ok=True)
        im = Image.new("L", (self.w * 8, self.h * 8))
        im.putdata([v * 17 for row in self.grid for v in row])
        im.resize((im.width * scale, im.height * scale), 0).save(PREV / f"{self.p.name.split('.')[0]}_{self.off:x}.png")


class Strips:
    def __init__(self, views):
        self.vs = views
        self.grid = [sum((v.grid[y] for v in views), []) for y in range(views[0].h * 8)]

    def commit(self):
        x = 0
        for v in self.vs:
            for y, row in enumerate(v.grid):
                row[:] = self.grid[y][x:x + v.w * 8]
            x += v.w * 8
            if v.grid != v.old:
                v.commit()


if __name__ == "__main__":
    for n in sys.argv[1:]:
        p = Pic(n)
        for t, (off, w, h, base) in sorted(p.maps.items()):
            print(n, t, hex(off), f"{w}x{h}", "bases", [(hex(b) if b is not None else None, c) for b, c in Counter(base).most_common(4)])
