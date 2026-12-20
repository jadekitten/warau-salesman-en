"""
Episode 1 background signs.
  TN_SC02.TSK  night city backdrop (cmd-lz, tiles at 0, 40-column map that wraps, 51 rows, tiles 0..500)
               パレス -> PALACE (stacked), みちのく -> MICHINOKU
Coordinates below are in the view rotated left by 160 px (the wrap seam moved off the signs).
"""
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from scene_edit import Screen, EXT
from paper_maps import lz77_decomp
from render_all_backgrounds import tsk_layout

PREV = Path(r"H:\salesman\work\ui_audit\signs")

F34 = {"P": ["111", "101", "111", "100"], "A": ["010", "101", "111", "101"], "L": ["100", "100", "100", "111"],
       "C": ["111", "100", "100", "111"], "E": ["111", "110", "100", "111"]}
F35 = {"M": ["101", "111", "111", "101", "101"], "I": ["1", "1", "1", "1", "1"],
       "C": ["011", "100", "100", "100", "011"], "H": ["101", "101", "111", "101", "101"],
       "N": ["101", "111", "111", "111", "101"], "O": ["010", "101", "101", "101", "010"],
       "K": ["101", "110", "100", "110", "101"], "U": ["101", "101", "101", "101", "111"]}


def put_rows(g, rows, x0, y0, ink, xscale=1):
    for r, row in enumerate(rows):
        for c, bit in enumerate(row):
            if bit == "1":
                for k in range(xscale):
                    g[y0 + r][x0 + c * xscale + k] = ink


def tn_sc02():
    raw = (EXT / "TN_SC02.TSK").read_bytes()
    d = lz77_decomp(raw, False)
    _, _, _, mo = tsk_layout(d)
    s = Screen("TN_SC02.TSK", "cns", mo, 0, rows=51, region=(mo, 2040), tile_limit=501)
    ROT = 160
    v = [row[ROT:] + row[:ROT] for row in s.grid]
    # パレス: interior 2, letters 8; keep the heart (rows 199..210)
    for y in range(211, 242):
        for x in range(8, 26):
            v[y][x] = 2
    y = 212
    for ch in "PALACE":
        put_rows(v, F34[ch], 14, y, 8, xscale=2)
        y += 5
    # みちのく: plate 7, ink 1
    for y in range(79, 89):
        for x in range(10, 43):
            v[y][x] = 7
    x = 11
    for ch in "MICHINOKU":
        put_rows(v, F35[ch], x, 82, 1)
        x += len(F35[ch][0]) + 1
    for yy, row in enumerate(v):
        s.grid[yy][:] = row[-ROT:] + row[:-ROT]
    im = Image.new("L", (320, len(v))); im.putdata([min(255, p * 17) for row in v for p in row])
    im.crop((0, 60, 200, 260)).resize((800, 800), Image.NEAREST).save(PREV / "TN_SC02.png")
    return s


F35B = {"N": ["1001", "1101", "1011", "1001", "1001"], "O": ["010", "101", "101", "101", "010"],
        "W": ["10001", "10001", "10101", "10101", "01010"], "A": ["010", "101", "111", "101", "101"],
        "S": ["011", "100", "010", "001", "110"], "T": ["111", "010", "010", "010", "010"],
        "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
        "U": ["101", "101", "101", "101", "111"], "L": ["100", "100", "100", "100", "111"],
        "C": ["011", "100", "100", "100", "011"], "P": ["110", "101", "110", "100", "100"],
        "Y": ["101", "101", "010", "010", "010"], "I": ["111", "010", "010", "010", "111"],
        "G": ["011", "100", "101", "101", "011"], "R": ["110", "101", "110", "101", "101"]}


def word(g, text, cx, y0, ink, scale=1):
    w = sum(len(F35B[c][0]) + 1 for c in text) - 1
    x = cx - (w * scale) // 2
    for c in text:
        for r, row in enumerate(F35B[c]):
            for k, bit in enumerate(row):
                if bit == "1":
                    for a in range(scale):
                        for b in range(scale):
                            g[y0 + r * scale + a][x + k * scale + b] = ink
        x += (len(F35B[c][0]) + 1) * scale


def tn_sc14():
    """office poster 無駄なコピーは厳禁 -> NO / WASTEFUL / COPYING (pin and signature kept)"""
    raw = (EXT / "TN_SC14.TSK").read_bytes()
    d = lz77_decomp(raw, True)
    _, _, _, mo = tsk_layout(d)
    s = Screen("TN_SC14.TSK", "ring", mo, 0, rows=28, region=(mo, 1200), tile_limit=205)
    g = s.grid
    for y in range(32, 73):
        for x in range(232 if y < 65 else 237, 268):
            g[y][x] = 0xF
    word(g, "NO", 249, 35, 2, scale=2)
    word(g, "WASTEFUL", 249, 50, 2)
    word(g, "COPYING", 249, 58, 2)
    im = Image.new("L", (320, 224)); im.putdata([min(255, p * 17) for row in g for p in row])
    im.crop((200, 10, 300, 100)).resize((400, 360), Image.NEAREST).save(PREV / "TN_SC14.png")
    return s


if __name__ == "__main__":
    for fn in [globals()[a] for a in sys.argv[1:] if not a.startswith("-")] or (tn_sc02, tn_sc14):
        s = fn()
        if "--save" in sys.argv:
            s.save()
