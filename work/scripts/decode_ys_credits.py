"""Decode Episode 2 staff-roll sprite definitions from SEQ_YSOP.SEQ (loaded at $FF5400)
and render each one from the YS_MOJI.CNS ribbon atlas (sprite tiles start at VRAM tile $400)."""
import json, re, struct, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from build_prologue_cards import decomp_lz

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\credits\ys_defs")
BASE = 0xFF5400
TILE0 = 0x400

def load():
    seq = (EXT / "SEQ_YSOP.SEQ").read_bytes()
    atlas = decomp_lz((EXT / "YS_MOJI.CNS").read_bytes())
    return seq, atlas

def find_spawns(seq):
    """op c1: W kind, W x, W y, L def, L mover, W a, W b"""
    out = []
    for m in re.finditer(rb"\x00\xc1\x00[\x01\x02]", seq[0x2180:0x2EA0]):
        o = 0x2180 + m.start()
        if o % 2: continue
        kind, x, y, dptr, mover, a, b = struct.unpack_from(">HHHIIHH", seq, o + 2)
        if dptr >> 16 != 0xFF: continue
        out.append(dict(op_off=o, kind=kind, x=x, y=y, def_off=dptr - BASE, mover=mover, a=a, b=b))
    return out

def parse_def(seq, off):
    n, ptr = struct.unpack_from(">HI", seq, off)
    p = ptr - BASE
    pieces = []
    for i in range(n + 1):
        y, size, attr, x = struct.unpack_from(">hHHh", seq, p + i * 8)
        pieces.append(dict(y=y, size=size, attr=attr, x=x))
    return dict(off=off, n=n, ptr_off=p, end=p + (n + 1) * 8, pieces=pieces)

def tile_px(atlas, t):
    b = atlas[t * 32:(t + 1) * 32]
    return [[(b[y * 4 + x // 2] >> 4) if x % 2 == 0 else b[y * 4 + x // 2] & 15 for x in range(8)] for y in range(8)]

def render(atlas, d, scale=2):
    xs = [p["x"] for p in d["pieces"]]; ys = [p["y"] for p in d["pieces"]]
    W = max(p["x"] + (((p["size"] >> 10) & 3) + 1) * 8 for p in d["pieces"]) - min(xs)
    H = max(p["y"] + (((p["size"] >> 8) & 3) + 1) * 8 for p in d["pieces"]) - min(ys)
    im = Image.new("RGB", (W, H)); px = im.load()
    for p in d["pieces"]:
        w = ((p["size"] >> 10) & 3) + 1; h = ((p["size"] >> 8) & 3) + 1
        t0 = (p["attr"] & 0x7FF) - TILE0
        for cx in range(w):
            for cy in range(h):
                tl = tile_px(atlas, t0 + cx * h + cy)
                for yy in range(8):
                    for xx in range(8):
                        v = tl[yy][xx]
                        if v:
                            px[p["x"] - min(xs) + cx * 8 + xx, p["y"] - min(ys) + cy * 8 + yy] = (255, 230, 0) if v == 14 else (v * 17,) * 3
    return im.resize((W * scale, H * scale), Image.NEAREST)

if __name__ == "__main__":
    seq, atlas = load()
    OUT.mkdir(parents=True, exist_ok=True)
    spawns = find_spawns(seq)
    defs = {}
    for s in spawns:
        if s["def_off"] not in defs:
            defs[s["def_off"]] = parse_def(seq, s["def_off"])
    for off, d in sorted(defs.items()):
        tiles = sorted(set((p["attr"] & 0x7FF) for p in d["pieces"]))
        print(f"def {off:04X}: {d['n']+1} pieces, pieces@{d['ptr_off']:04X}-{d['end']:04X}, tiles {tiles[0]:03X}..{tiles[-1]:03X}")
        render(atlas, d).save(OUT / f"def_{off:04X}.png")
    json.dump(dict(spawns=spawns, defs={f"{k:04X}": v for k, v in defs.items()}), open(OUT / "defs.json", "w"), indent=1)
    print(len(spawns), "spawns", len(defs), "defs")
