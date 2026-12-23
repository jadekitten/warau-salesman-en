"""Pictures found still in Japanese by the second pass over the background art (BACKGROUND_ART_INVENTORY.md):
Moguro's card in Episodes 2 and 3, and the shop, street, station and hotel signs.

Usage: python build_second_pass_signs.py [name ...] [--save]     (without --save only previews are drawn)
Previews: work/ui_audit/second_signs/<name>.png, original above the English."""
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from scene_patch import Pic, EXT, ENG, WORK
from paper_maps import lz77_decomp
from build_ep3_signs import (stretched, fit, stamp, recolor, neon3, spaced, font35, FONT56, ARIALBD, FONT35)
import build_bar_signs as bar

OUT = WORK / "ui_audit" / "second_signs"
SHOTS = []


def with_menus(name):
    """a file whose choice menus build_ep3_choices.py translates: rebuild that copy, then edit it"""
    import build_ep3_choices as ch
    ch.EXT_DEC[name] = lz77_decomp((EXT / name).read_bytes(), True)
    (ENG / name).write_bytes((EXT / name).read_bytes())        # build_file edits the copy in work/engine
    ch.build_file(name)
    return Pic(name, chain=True)


def show(v, box, scale=3):
    """queue a before/after crop of a view for the preview sheet"""
    x0, y0, x1, y1 = box
    old = v.old if hasattr(v, "old") else [sum((s.old[y] for s in v.vs), []) for y in range(len(v.grid))]
    for g in (old, v.grid):
        SHOTS.append(Image.fromarray((np.array(g, np.uint8)[y0:y1, x0:x1] * 17)).resize(((x1 - x0) * scale, (y1 - y0) * scale), 0))


def inpaint(g, box, ink):
    """replace `ink` nibbles in box by the nearest other pixel of the same row"""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        src = g[y][:]
        for x in range(x0, x1):
            if src[x] in ink:
                k = 1
                while True:
                    c = [src[q] for q in (x - k, x + k) if x0 <= q < x1 and src[q] not in ink]
                    if c:
                        g[y][x] = c[0]; break
                    k += 1
                    assert k < x1 - x0, (y, x)


def put(g, m, x0, y0, core, edge=None, hi=140, lo=60, ok=None):
    """draw a mask with its corner at (x0, y0); core/edge may be functions of (x, y)"""
    f = lambda c, x, y: c(x, y) if callable(c) else c
    for y, row in enumerate(m):
        for x, a in enumerate(row):
            X, Y = x0 + x, y0 + y
            if not (0 <= Y < len(g) and 0 <= X < len(g[0])) or (ok and not ok(X, Y)):
                continue
            if a >= hi:
                g[Y][X] = f(core, X, Y)
            elif a >= lo and edge is not None:
                g[Y][X] = f(edge, X, Y)


def slant(m, slope):
    """shift each column down by slope * x (negative: up)"""
    w, h = len(m[0]), len(m)
    d = [slope * x for x in range(w)]; lo = min(d)
    H = h + int(max(d) - lo) + 2
    out = [[0] * w for _ in range(H)]
    for x in range(w):
        s = d[x] - lo; k = int(s); t = s - k
        for y in range(h):
            out[y + k][x] += m[y][x] * (1 - t); out[y + k + 1][x] += m[y][x] * t
    return out


def bits(rows):
    return [[255 if c == "1" else 0 for c in r] for r in rows]


# ---------------------------------------------------------------- Moguro's card
def english_card():
    d = lz77_decomp((ENG / "HAIKEI12.CNS").read_bytes(), False)
    g = [[0] * 320 for _ in range(224)]
    for i, w in enumerate(struct.unpack_from(">1120H", d, 0)):
        o = 0x8C0 + (w & 0x7FF) * 32; r, c = divmod(i, 40)
        for y in range(8):
            for x in range(8):
                b = d[o + (7 - y if w & 0x1000 else y) * 4 + (7 - x if w & 0x800 else x) // 2]
                g[r * 8 + y][c * 8 + x] = b >> 4 if (x ^ (7 if w & 0x800 else 0)) % 2 == 0 else b & 15
    return g


def card_ep3(p):
    v = p.add("card", 0x31F9C, 40, 28, 0x300DC)
    v.grid[:] = english_card()
    show(v, (0, 0, 320, 224), 1); v.commit()


def YS_S0526():
    p = Pic("YS_S0526.CNS")                                 # two 40x14 maps, stored back to back
    v = p.add("card", 0, 40, 28, 0x8C0); v.grid[:] = english_card()
    show(v, (0, 0, 320, 224), 1); v.commit()
    return p


# ---------------------------------------------------------------- station gate, on the card's file
def B_GR041():
    p = Pic("B_GR041"); card_ep3(p)
    v = p.add("gate_far", 0x15690, 40, 28, 0xDBB0); g = v.grid       # 出口 plate, seen from the front
    for y in range(134, 151):
        for x in range(167, 183):
            g[y][x] = 0xB
    stamp(g, font35("EXIT"), 175, 142.5, 3)
    show(v, (150, 120, 210, 165), 5); v.commit()
    v = p.add("gate_near", 0x15F50, 11, 19, 0x11FD0); g = v.grid     # the same plate, closer and from the side
    for y in range(76, 103):
        for x in range(8, 19):
            if y <= 88 + (x - 7) * 1.1 + 1 and g[y][x] in (3, 0xE, 0xD, 0xB) or y < 101 and g[y][x] in (3, 0xE, 0xD) and x > 7:
                g[y][x] = 0xB
    y = 78
    for ch in "EXIT":
        put(g, bits([r[0] + r[1] * 2 + r[2] * 2 if ch != "X" else r for r in
                     (FONT35[ch] if ch != "X" else ["10001", "01010", "00100", "01010", "10001"])]), 10, y, 3)
        y += 6
    for y in range(76, 102):                                         # 入口 on the far half -> IN
        for x in range(21, 34):
            if g[y][x] in (3, 4, 5):
                g[y][x] = 7
    put(g, bits(["111111", "001100", "001100", "001100", "001100", "001100", "111111"]), 24, 80, 3)
    put(g, bits(["1000011", "1100011", "1110011", "1011011", "1001111", "1000111", "1000011"]), 24, 91, 3)
    show(v, (0, 66, 48, 112), 5); v.commit()
    v = p.add("hall", 0x21F9E, 40, 28, 0x1B71E); g = v.grid          # hanging boards 出口 / 入口, gate plate
    for x0, x1, txt in ((117, 154, "EXIT"), (192, 231, "ENTRY")):
        for y in range(24, 40):
            for x in range(x0, x1):
                g[y][x] = 5 if (x + y) % 2 == 0 else 6
        stamp(g, stretched(txt, ARIALBD, 32, 11), (x0 + x1) / 2, 31.5, 2, 4)
    for y in range(133, 148):
        for x in range(136, 149):
            g[y][x] = 0xC
    put(g, bits(["11101010111", "10101010010", "10101010010", "10101010010", "11101110010"]), 137, 138, 2)
    show(v, (100, 8, 250, 156), 3); v.commit()
    return p


# ---------------------------------------------------------------- bar, stock board, hotel
def B_GR050():
    p = Pic("B_GR050"); v = p.add("bar", 0x6E40, 40, 28, 0)
    v.orig = [r[:] for r in v.grid]
    bar.big_plate(v.grid, -8, 0, h=34, w=128); bar.hanging_plate(v.grid, -8, 0)
    print("  snapped", bar.snap_plain(v))
    show(v, (20, 0, 280, 150), 2); v.commit()
    return p


def stock(p, off, base):
    v = p.add("stock", off, 40, 28, base); g = v.grid; ox, oy = -88, 136
    recolor(g, 164 + ox, 35 + oy, 292 + ox, 59 + oy, (0xD, 4), 3)
    stamp(g, fit("TSE DOW", ARIALBD, 120, 18), 226 + ox, 48 + oy, 0xD, 4)
    recolor(g, 160 + ox, 66 + oy, 201 + ox, 86 + oy, (2, 4), 5)
    stamp(g, fit("CLOSE", ARIALBD, 36, 12), 181 + ox, 76 + oy, 2, 4)
    show(v, (50, 150, 240, 224), 2); v.commit()


def BK_OPEN():
    p = Pic("BK_OPEN.TSK"); stock(p, 0x13D20, 0); return p


HOTEL_REF = {}


def hotel(p, off, base):
    """pillars ほてる H -> HOTEL, letters stacked"""
    v = p.add("hotel", off, 40, 28, base); g = v.grid
    # the lettering is found by its big H: a row "6eeeeeeeeeeeee6"
    key = [6] + [0xE] * 13 + [6]
    hits = [(x, y) for y in range(200) for x in range(300) if g[y][x:x + 15] == key and g[y - 1][x:x + 15] != key]
    assert len(hits) == 2, hits
    for hx, hy in hits:
        top = hy - 69                                               # hy is the H's cross-bar
        for y in range(top - 1, top + 82):
            for x in range(hx - 5, hx + 23):
                g[y][x] = 0xB
        y = top
        for ch in "HOTEL":
            neon3(g, stretched(ch, ARIALBD, 12, 13), hx + 7 + .5, y + 6.5, 0xE, 0xE, 6); y += 17
    show(v, (0, 60, 320, 210), 2); v.commit()


def BA_S2120():
    p = Pic("BA_S2120.CNS"); hotel(p, 0, 0x1120); return p


def BA_S2132():
    p = Pic("BA_S2132.CNS"); hotel(p, 0, 0x8C0); return p


def B_GR290():
    p = Pic("B_GR290"); hotel(p, 0x9F60, 0); return p


# ---------------------------------------------------------------- tower 長谷川KK
def tower(v, ox, oy, y_lo=0):
    """ox, oy: position relative to B_GR020; rows above y_lo are off the picture"""
    g = v.grid; H, W = len(g), len(g[0])
    inb = lambda x, y: 0 <= x < W and 0 <= y < H
    par = None
    for y in range(134, 286):
        for x in range(196 + 6, 196 + 18):
            X, Y = x + ox, y + oy
            if inb(X, Y) and g[Y][X] in (0xC, 0xE, 6, 7):
                g[Y][X] = 0xD if (x - 196 + y) % 2 else 4
        for x in range(196 + 20, 196 + 34):
            X, Y = x + ox, y + oy
            if inb(X, Y) and g[Y][X] in (0xC, 0xE, 7):
                g[Y][X] = 0xD
    y = 137
    for i, ch in enumerate("HASEGAWAKK"):
        if i == 8:
            y += 5
        m = stretched(ch, ARIALBD, 9, 11)
        put(g, slant(m, .25), 196 + 7 + ox, y + oy, 0xE, 0xC)
        put(g, slant(stretched(ch, ARIALBD, 10, 11), -.3), 196 + 22 + ox, y - 1 + oy, 7, 0xC)
        y += 14


def B_GR020():
    p = Pic("B_GR020"); stock(p, 0x290A0, 0x17B20)
    v = p.add("tower", 0x266C0, 40, 44, 0); tower(v, 0, 0)
    show(v, (185, 110, 245, 305), 3); v.commit()
    return p


# ---------------------------------------------------------------- night street
def tarot(v, ox=0):
    for y in range(33, 55):
        for x in range(26 + ox, 78 + ox):
            v[y][x] = 1
    neon3(v, spaced("TAROT", ARIALBD, 8, 15, 2), 51 + ox, 44, 8, 9, 0xA)


def tele(v, ox=0, oy=0):
    even = v[108 + oy][232 + ox:252 + ox]; odd = v[109 + oy][232 + ox:252 + ox]
    for y in range(110, 177):
        v[y + oy][232 + ox:252 + ox] = (even if y % 2 == 0 else odd)[:]
    y = 111
    for i, ch in enumerate("TELECLUB"):
        if i == 4:
            y += 3
        for r, row in enumerate(FONT56[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    v[y + r + oy][239 + c + ox] = 4
                    if v[y + r + 1 + oy][240 + c + ox] != 4:
                        v[y + r + 1 + oy][240 + c + ox] = 3
        y += 8


def alley(p, off):
    v = p.add("alley", off, 40, 28, 0); g = v.grid                    # ホテル よこ.. (runs off the screen), wall notice
    for y in range(83, 134):
        for x in range(242 + 16, 320):
            g[y][x] = 0xD
    put(g, stretched("HOTEL", ARIALBD, 56, 15), 260, 88, 0xF, 7)
    put(g, stretched("YOKO", ARIALBD, 58, 24), 260, 107, 0xF, 7)
    for y in range(76, 101):                                          # しょんべんするな! ; dithered on the right
        for x in range(85, 114):
            g[y][x] = 0xF if x >= 95 and (x - 95) % 2 == 0 and (x >= 102 or y < 78) else 3
    put(g, stretched("NO", ARIALBD, 17, 9), 91, 78, 1, 0xC)
    put(g, stretched("PEEING", ARIALBD, 27, 10), 86, 90, 1, 0xC)
    show(v, (70, 60, 320, 155), 3); v.commit()


def B_GR120():
    p = with_menus("B_GR120"); alley(p, 0x5DE0)
    return p


def B_GR080():
    p = Pic("B_GR080"); v = p.add("street", 0x1EC00, 64, 28, 0x18E60)
    tarot(v.grid, -8); tele(v.grid, -8)
    show(v, (0, 20, 300, 190), 2); v.commit()
    alley(p, 0x185A0)
    return p


def B_GRB00():
    p = Pic("B_GRB00"); v = p.add("street", 0xB560, 40, 28, 0x2C80)
    ref = Pic("B_GR080").add("street", 0x1EC00, 64, 28, 0x18E60).grid     # the plate as in B_GR080
    ref = np.array(ref)[108:168, 222:246]; a = np.array(v.grid)
    s, x, y = max(((a[y:y + 60, x:x + 24] == ref).mean(), x, y) for y in range(0, 60) for x in range(40, 110))
    print("  plate match", round(float(s), 3), x, y)
    tele(v.grid, x - 230, y - 108)
    show(v, (50, 10, 130, 110), 4); v.commit()
    return p


def B_GRT02():
    p = Pic("B_GRT02"); v = p.add("street", 0x1C4E0, 25, 22, 0x19BA0)
    tele(v.grid, 6 - 230, 60 - 108)
    show(v, (0, 45, 60, 140), 4); v.commit()
    v = p.add("tower", 0xF740, 22, 26, 0xB920)
    ref = np.array(Pic("B_GR020").add("t", 0x266C0, 40, 44, 0).grid); a = np.array(v.grid)
    t = ref[230:280, 196:228]
    s, x, y = max(((a[y:y + 50, x:x + 32] == t).mean(), x, y) for y in range(0, 158) for x in range(100, 145))
    print("  tower match", round(float(s), 3), x, y)
    tower(v, x - 196, y - 230)
    show(v, (130, 0, 176, 120), 4); v.commit()
    return p


# ---------------------------------------------------------------- hospital pillar, apartment house
def YS_S0205():
    p = Pic("YS_S0205.CNS"); v = p.add("wall", 0x2A0, 18, 28, 0x11B0); g = v.grid
    even, odd = g[22][113:133], g[23][113:133]
    for y in range(25, 138):
        g[y][113:133] = (even if y % 2 == 0 else odd)[:]
    dark = {0xD: 0xA, 0xC: 9, 0xB: 8, 0xA: 8, 9: 8}
    y = 27
    for ch in "HOSPITAL":
        put(g, stretched(ch, ARIALBD, 14, 11), 116, y, lambda X, Y: dark.get(g[Y][X], 8)); y += 14
    show(v, (100, 8, 144, 160), 4); v.commit()
    return p


def YS_S0500():
    """日暮荘 -> HIGURE-SO (stacked)"""
    p = Pic("YS_S0500.CNS"); v = p.add("house", 0x8C0, 80, 14, 0x1180); g = v.grid
    for y in range(0, 84):
        for x in range(356 + 13, 356 + 42):
            g[y][x] = 8
    y = 2
    for ch in "HIGURESO":
        put(g, slant(stretched(ch, ARIALBD, 14 if ch != "I" else 6, 8), -.08), 356 + 25 - (7 if ch != "I" else 3), y - 1, 0xF, 9)
        y += 10
    show(v, (340, 0, 430, 112), 4); v.commit()
    return p


# ---------------------------------------------------------------- yakitori stall and cabaret
def stall(p):
    s = p.strips(0x27DA0, 5, 28, 0x20700); g = s.grid
    def clean(x0, x1, zone):
        old = [r[:] for r in g]
        near = lambda x, y: any(old[y + b][x + a] in (1, 2) for a in (-1, 0, 1) for b in (-1, 0, 1))
        for y in range(44, 77):
            for x in range(x0, x1):
                if old[y][x] in (1, 2) or old[y][x] == 4 and near(x, y):
                    g[y][x] = 4 if x < zone and (x + y) % 2 == 0 else 7
    clean(28 + 7, 28 + 44, 28 + 12); clean(28 + 50, 28 + 84, 28 + 62); clean(28 + 93, 28 + 121, 28 + 93)
    for txt, x0, w in (("YAKI", 28 + 7, 35), ("TO", 28 + 54, 28), ("RI", 28 + 97, 21)):
        put(g, stretched(txt, ARIALBD, w, 24), x0, 48, 1, 2)
    # lantern: every fourth row is a rib (4, lettering 2 there)
    for y in range(1, 56):
        for x in range(232 + 17, 232 + 49):
            rib = y % 4 == 0
            if g[y][x] in (1, 2) or not rib and g[y][x] == 4:
                g[y][x] = 4 if rib else 7
    ink = lambda x, y: 2 if y % 4 == 0 else 1
    put(g, stretched("YAKI", ARIALBD, 36, 18), 232 + 16, 5, ink, 4)
    put(g, stretched("TORI", ARIALBD, 36, 18), 232 + 16, 29, ink, 4)
    for k, txt in enumerate(("TRIPE", "LIVER", "HEART", "TONGUE")):
        x0 = 184 + 3 + 24 * k
        for y in range(134, 164):
            for x in range(x0, x0 + 13):
                g[y][x] = 7 if y > 134 and x > x0 else g[y][x]
        m = stretched(txt, ARIALBD, 28, 9)
        put(g, [[m[8 - x][y] for x in range(9)] for y in range(28)], x0 + 2, 135, 1, 4, hi=125, lo=80)
    show(s, (20, 0, 310, 180), 3); s.commit()


def cabaret(p):
    s = p.strips(0x1CD40, 5, 28, 0x15980); g = s.grid
    for y in range(22, 43):
        for x in range(28 + 12, 28 + 236):
            if g[y][x] in (0xA, 0xB):
                g[y][x] = 0xE
    put(g, stretched("CABARET JINGLE BELLS", ARIALBD, 208, 16), 28 + 20, 25, 0xB, 0xA)
    inpaint(g, (272 + 3, 131, 320, 160), (3, 0xC, 0xF, 2))
    put(g, stretched("CABARET", ARIALBD, 40, 10), 278, 133, 3, 0xC)
    put(g, stretched("JINGLE", ARIALBD, 38, 10), 282, 147, 3, 0xC)
    show(s, (30, 8, 320, 168), 3); s.commit()


def B_GR070():
    p = with_menus("B_GR070"); stock(p, 0x3AE0, 0); stall(p); cabaret(p); return p


def B_GR076():
    """the stall's curtain seen from inside: the lettering is reversed"""
    p = with_menus("B_GR076"); v = p.add("inside", 0x316A0, 40, 28, 0); g = v.grid; o = 174
    bars = [(26, 34), (98, 106), (125, 135)]
    cloth = lambda x, y: (19 <= y < 67 and x >= o + 3 and not any(o + a <= x < o + b for a, b in bars)
                          and not o + 62 <= x < o + 66 and not (44 <= y < 52 and x >= o + 26)
                          and not (y >= 52 and o + 98 <= x < o + 107))
    for y in range(19, 67):
        for x in range(o + 3, 320):
            if cloth(x, y) and g[y][x] in (1, 8, 0xA):
                g[y][x] = 0xE
    for txt, x0, w in (("RI", o + 12, 42), ("TO", o + 70, 50), ("YAKI", o + 138, 60)):
        m = [r[::-1] for r in stretched(txt, ARIALBD, w, 38)]
        put(g, m, x0, 23, 1, 8, ok=cloth)
    show(v, (165, 0, 320, 80), 4); v.commit()
    return p


# ---------------------------------------------------------------- neon signs behind the hotel
FONT57 = {"P": "11110 10001 10001 11110 10000 10000 10000", "A": "01110 10001 10001 11111 10001 10001 10001",
          "Y": "10001 10001 01010 00100 00100 00100 00100"}


def B_GR340():
    p = Pic("B_GR340"); hotel(p, 0x2BE0C, 0x1D18C)
    v = p.add("neon", 0x2B54C, 40, 28, 0xBE20); g = v.grid
    recolor(g, 50, 43, 110, 58, (2,), 8)                                 # パパイヤ, behind the pole x 59..79
    keep = [r[59:80] for r in g]
    m = spaced("PAPAYA", ARIALBD, 8, 12, 2)
    put(g, m, 51, 44, 2)
    for y in range(52, 64):
        g[y][59:80] = keep[y]
    for y in range(1, 15):                                               # スコール
        for x in range(217, 272):
            g[y][x] = 6
    put(g, stretched("SQUALL", ARIALBD, 46, 10), 222, 3, 1)
    for y in range(0, 32):                                               # (う)どん
        for x in range(194, 219):
            if x < 216 or y >= 17:
                g[y][x] = 0xF
    put(g, stretched("O", ARIALBD, 14, 12), 197, 1, 5, 6); put(g, stretched("N", ARIALBD, 14, 12), 197, 17, 5, 6)
    for y in range(113, 146):                                            # 酒
        for x in range(20, 50):
            g[y][x] = 8
    put(g, stretched("SAKE", ARIALBD, 28, 13), 21, 122, 5, 6)
    for y in range(160, 183):                                            # わい
        for x in range(220, 256 if y < 168 else 261):
            g[y][x] = 2
    put(g, stretched("WAI", ARIALBD, 32, 13), 224, 168, 0xC)
    show(v, (0, 0, 320, 224), 3); v.commit()
    return p


# ---------------------------------------------------------------- prologue: shopping street
def HAIKEI1():
    p = Pic("HAIKEI1.CNS"); v = p.add("street", 0x44C, 40, 50, 0x13EC); g = v.grid
    # カラーフル: light strokes (8, c) on the dark ribbon
    for y in range(182, 206):
        for x in range(8, 62):
            if g[y][x] in (8, 0xC) or g[y][x] == 0xB and 0 < x and g[y][x - 1] in (1, 8, 0xC) and g[y][x + 1] in (1, 8, 0xC):
                g[y][x] = 1
    put(g, slant(stretched("COLORFUL", ARIALBD, 42, 8), .25), 19, 185, 8, 0xC, lo=90)
    # (ワ)シントントン over the shop front
    for y in range(230, 260):
        for x in range(0, 87):
            if g[y][x] in (4, 5):
                g[y][x] = 8
    put(g, slant(stretched("INGTONTON", ARIALBD, 82, 13), .125), -1, 234, 4, 5)
    # vertical plate: 88 stays, ワシントントン -> WASHINGTONTON
    for y in range(251, 354):
        for x in range(99, 117):
            if g[y][x] in (4, 0xE):
                g[y][x] = 9
    y = 256                                          # one letter per tile row, so repeated letters share tiles
    for ch in "WASHINGTONTON":
        w = 4 if ch == "I" else 8
        put(g, stretched(ch, ARIALBD, w, 6), 108 - w // 2, y, 4, 0xE, hi=110, lo=70, ok=lambda X, Y: Y < 356); y += 8
    show(v, (0, 170, 125, 360), 4); left = v.commit()
    v = p.add("poster", 0, 11, 50, 0x13EC); g = v.grid                   # ローズ... -> ROSE...
    for y in range(311, 333):
        for x in range(22, 88):
            if g[y][x] in (8, 3, 0xA, 5) or g[y][x] == 0xE and x > 36:
                g[y][x] = 4 if x > 26 + (y - 310) * .55 else 0xE
    put(g, stretched("ROSE", ARIALBD, 54, 19), 31, 313, 8, 0xA)
    show(v, (0, 290, 88, 360), 5); v.commit(left)
    return p


# ---------------------------------------------------------------- Prologue alley (a 320x256 zoom picture)
def stamp_addr(x, y, across=10):
    """byte offset of pixel (x, y): 32x32 scaling stamps, each holding its 16 tiles column by column"""
    s = (y // 32 * across + x // 32) * 512
    return s + (x % 32 // 8 * 4 + y % 32 // 8) * 32 + y % 8 * 4 + x % 8 // 2


def PRO_C02():
    p = Pic("PRO_C02.CNS"); a = p.dec
    get = lambda x, y: a[stamp_addr(x, y)] >> (0 if x & 1 else 4) & 15
    old = [[get(x, y) for x in range(320)] for y in range(240)]; g = [r[:] for r in old]
    for y in range(66, 88):                                              # 魔の巣 under BAR on the hanging plate
        right = max(x for x in range(118, 168) if old[y][x] == 0xE)
        for x in range(128, right - 4):
            if g[y][x] == 0xE and 76 < y + .37 * (x - 131) < 90:
                g[y][x] = 0xD
    word = ["1000100100010010111001110101",
            "1101101010011010101001000101",
            "1010101110010110101001110101",
            "1000101010010010101000010101",
            "1000101010010010111001110111"]
    for r, row in enumerate(word):
        for c, b in enumerate(row):
            if b == "1":
                g[80 + r - round(.36 * c)][127 + c] = 0xE
    for y in range(240):
        for x in range(320):
            if g[y][x] != old[y][x]:
                o = stamp_addr(x, y); a[o] = a[o] & 0xF0 | g[y][x] if x & 1 else a[o] & 0x0F | g[y][x] << 4
    for q in (old, g):
        SHOTS.append(Image.fromarray(np.array(q, np.uint8)[50:100, 110:180] * 17).resize((560, 400), 0))
    return p


# ---------------------------------------------------------------- Episode 2 shopping street
def YS_S0701():
    """third stream: the street as five 16x28 blocks, the passers-by, then the tiles at 0x1570"""
    p = Pic("YS_S0701.CNS", at=0x5FCC); n = 80 * 28 * 2
    order = [(r * 80 + b * 16 + c) * 2 for b in range(5) for r in range(28) for c in range(16)]
    m = bytes(p.dec[:n])
    for k, o in enumerate(order):                                        # edit it as one 80x28 map
        p.dec[o:o + 2] = m[k * 2:k * 2 + 2]
    p.add("people", n, 18, 28, 0x1570); v = p.add("street", 0, 80, 28, 0x1570); g = v.grid
    for y in range(0, 17):                                               # ビデオテープ。
        for x in range(316, 520):
            g[y][x] = 2
    put(g, stretched("VIDEO TAPES", ARIALBD, 186, 14), 323, 1, 0xC, 1)
    show(v, (290, 0, 540, 60), 3); v.commit()
    m = bytes(p.dec[:n])
    for k, o in enumerate(order):
        p.dec[k * 2:k * 2 + 2] = m[o:o + 2]
    return p


ALL = [B_GR041, B_GR120, PRO_C02, YS_S0701, YS_S0526, B_GR050, BK_OPEN, B_GR020, BA_S2120, BA_S2132, B_GR290, B_GR080, B_GRB00, B_GRT02,
       YS_S0205, YS_S0500, B_GR070, B_GR076, B_GR340, HAIKEI1]


def one(name, save):
    SHOTS.clear(); print(name, flush=True)
    p = globals()[name]()
    OUT.mkdir(parents=True, exist_ok=True)
    pairs = [(SHOTS[i], SHOTS[i + 1]) for i in range(0, len(SHOTS), 2)]
    im = Image.new("L", (sum(a.width + 6 for a, _ in pairs), max(2 * a.height + 6 for a, _ in pairs)), 90); x = 0
    for a, b in pairs:
        im.paste(a, (x, 0)); im.paste(b, (x, a.height + 6)); x += a.width + 6
    im.save(OUT / f"{name}.png")
    if save:
        p.save()


if __name__ == "__main__":
    for n in [a for a in sys.argv[1:] if not a.startswith("-")] or [f.__name__ for f in ALL]:
        one(n, "--save" in sys.argv)
