"""Pictures found still in Japanese by the second pass over the background art (BACKGROUND_ART_INVENTORY.md):
Moguro's card in Episodes 2 and 3, and the shop, street, station and hotel signs.

Usage: python build_second_pass_signs.py [name ...] [--save]     (without --save only previews are drawn)
Previews: work/ui_audit/second_signs/<name>.png, original above the English."""
import struct, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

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
    # the party spread, cut out of B_GR011 at (64, 48)
    for tag in [k for k, m in p.maps.items() if m[0] in (0x3DC0, 0x13EF8)]:           # rendered with other tiles loaded
        del p.maps[tag]
    p.add("house", 0x3DC0, 24, 22, 0)
    v = p.add("party", 0x13EF8, 32, 18, 0xFBB8); a = np.array(v.grid)
    old, new = (np.array(Pic("B_GR011", chain=c).add("party", 0xD780, 40, 28, 0x6A00).grid)[48:192, 64:320] for c in (False, True))
    assert (a == old).mean() > .99, "not the same picture"
    m = (old != new); a[m] = new[m]
    for y, row in enumerate(v.grid):
        row[:] = [int(c) for c in a[y]]
    show(v, (0, 0, 256, 144), 4); v.commit()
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
    for y in range(96, 104):                                             # D ディ: Dee
        for x in range(33, 50):
            g[y][x] = 0xC
    put(g, stretched("ee", ARIALBD, 15, 7), 33, 96, 0xA, hi=110)
    for y in range(201, 224):                                            # 竜ちゃ(ん), cut by the screen edge
        for x in range(69, 92):
            g[y][x] = 2
    put(g, stretched("RYU", ARIALBD, 22, 9), 69, 202, 0xC, hi=110); put(g, stretched("CHAN", ARIALBD, 23, 9), 69, 213, 0xC, hi=110)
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


# ---------------------------------------------------------------- Episode 3 printed matter
WF = "C:/Windows/Fonts/"
IMPACT, COMIC, ARIALBLK, TIMESBD, FRANKLIN = (WF + f for f in ("impact.ttf", "comicbd.ttf", "ariblk.ttf", "timesbd.ttf", "framd.ttf"))


def quad(shape, txt, font, tl, tr, br, bl, thick=0, gap=0):
    """`txt` stretched onto a quadrilateral (corners in reading order): a coverage mask, 0-255, of the whole picture"""
    H, W = shape; S = 4
    f = ImageFont.truetype(font, 120); x = 20
    im = Image.new("L", (160 * len(txt) + 80, 260)); D = ImageDraw.Draw(im)
    for ch in txt:
        D.text((x, 40), ch, 255, f, stroke_width=thick); x += f.getlength(ch) + gap
    im = im.crop(im.getbbox()); w, h = im.size
    A, b = [], []
    for (u, v), (X, Y) in zip(((0, 0), (w, 0), (w, h), (0, h)), (tl, tr, br, bl)):
        X, Y = X * S, Y * S
        A += [[X, Y, 1, 0, 0, 0, -u * X, -u * Y], [0, 0, 0, X, Y, 1, -v * X, -v * Y]]; b += [u, v]
    c = np.linalg.solve(np.array(A, float), np.array(b, float))
    im = im.transform((W * S, H * S), Image.PERSPECTIVE, tuple(c), Image.BICUBIC)
    return np.array(im.resize((W, H), Image.BOX))


def turned(x, y, w, h):
    """corners of a line of text that reads downwards in the box (x, y, w, h)"""
    return (x + w, y), (x + w, y + h), (x, y + h), (x, y)


def area(shape, pts):
    """the inside of a polygon as a boolean picture"""
    im = Image.new("L", (shape[1], shape[0])); ImageDraw.Draw(im).polygon(pts, 1, 1)
    return np.array(im, bool)


def stroke(shape, pts, width):
    """a smooth pen line as a coverage mask"""
    im = Image.new("L", (shape[1] * 4, shape[0] * 4))
    ImageDraw.Draw(im).line([(x * 4 + 2, y * 4 + 2) for x, y in pts], 255, round(width * 4), "curve")
    return np.array(im.resize((shape[1], shape[0]), Image.BOX))


def grow(m, n=1):
    for _ in range(n):
        q = m.copy(); q[1:] |= m[:-1]; q[:-1] |= m[1:]; r = q.copy(); r[:, 1:] |= q[:, :-1]; r[:, :-1] |= q[:, 1:]; m = r
    return m


def islands(m, box):
    """the connected shapes of m that lie wholly inside box (a shape may run off the picture itself)"""
    H, W = m.shape; x0, y0, x1, y1 = box; seen = np.zeros_like(m); out = np.zeros_like(m)
    for sy, sx in zip(*np.nonzero(m)):
        if seen[sy, sx] or not (y0 <= sy < y1 and x0 <= sx < x1):
            continue
        st = [(sy, sx)]; seen[sy, sx] = True; cells = []; ok = True
        while st:
            y, x = st.pop(); cells.append((y, x)); ok &= y0 <= y < y1 and x0 <= x < x1
            for Y in range(max(0, y - 1), min(H, y + 2)):
                for X in range(max(0, x - 1), min(W, x + 2)):
                    if m[Y, X] and not seen[Y, X]:
                        seen[Y, X] = True; st.append((Y, X))
        if ok:
            for c in cells:
                out[c] = True
    return out


def ramp(a, m, steps, ok=None):
    """steps: [(least coverage, colour)], strongest first"""
    done = np.zeros(a.shape, bool) if ok is None else ~ok
    for t, c in steps:
        s = (m >= t) & ~done; a[s] = c; done |= s


def heal(a, m):
    """replace the pixels of m by the nearest other pixel on their row"""
    for y in range(a.shape[0]):
        good = np.nonzero(~m[y])[0]
        for x in np.nonzero(m[y])[0]:
            a[y, x] = a[y, good[np.argmin(abs(good - x))]]


def back(v, a):
    for y, row in enumerate(v.grid):
        row[:] = [int(c) for c in a[y]]


# black print on page colour 7, the colours between them fade evenly
PRINT = [(215, 1), (170, 2), (130, 3), (90, 4), (55, 5), (25, 6)]


def B_GR011():
    """the magazine: party spread and night-life spread; the newspaper beside it"""
    p = with_menus("B_GR011")
    v = p.add("party", 0xD780, 40, 28, 0x6A00); a = np.array(v.grid); s = a.shape
    for box in ((152, 26, 321, 90), (217, 150, 321, 174)):
        a[grow(islands(a <= 5, box))] = 7
    old = islands(a <= 3, (66, 52, 137, 104))      # these touch their frames
    a[grow(old, 3) & ~grow((a <= 3) & ~old, 2)] = 7
    m = area(s, [(74, 198), (93, 185), (127, 174), (160, 167), (175, 165), (175, 182), (160, 185), (125, 192), (100, 201), (77, 212)])
    a[m & (a < 7)] = 6
    a[163:178, 191:205] = 6
    rim = [(75, 214), (100, 202), (125, 193), (160, 186), (176, 184)]                   # the banner's lower edge
    ramp(a, stroke(s, rim, 1.6), [(150, 1), (80, 3), (30, 5)], area(s, [(74, 190), (176, 160), (176, 190), (74, 222)]))
    for args in (("PARTY!", IMPACT, (69, 75), (131, 56), (134, 80), (72, 100)),
                 ("GO WILD", ARIALBLK, (158, 43), (316, 30), (316, 60), (158, 74)),
                 ("HERE!!", ARIALBLK, (222, 72), (308, 65), (308, 82), (222, 88)),
                 ("30 SECRET", IMPACT, (79, 198), (127, 177), (127, 190), (80, 210)),
                 ("SPOTS", IMPACT, (133, 175), (174, 168), (174, 181), (133, 188)),
                 ("HOSTS, SHOW OFF!", ARIALBD, (219, 158), (315, 154), (315, 167), (219, 171)),
                 ("!!", IMPACT, (195, 165), (203, 164), (203, 177), (195, 178))):
        ramp(a, quad(s, *args), PRINT, a >= 6)
    back(v, a); show(v, (60, 20, 320, 224), 3); v.commit()

    v = p.add("night", 0xE040, 40, 28, 0); a = np.array(v.grid)
    for box in ((44, 50, 80, 121), (268, 45, 308, 79), (243, 117, 270, 214)):
        a[grow(islands(a <= 5, box))] = 7
    m = area(s, [(274, 104), (308, 106), (314, 224), (280, 224)]); a[grow((a <= 5) & m) & m] = 6
    m = area(s, [(59, 144), (134, 129), (136, 141), (110, 146), (66, 157), (61, 159)]); heal(a, grow((a <= 3) & m) & m)
    ramp(a, quad(s, "WOO-HOO!", IMPACT, (74, 53), (57, 118), (48, 117), (64, 52)), PRINT, a >= 6)
    red = [(190, 3), (130, 4), (80, 5), (35, 6)]
    ramp(a, quad(s, "TOP", IMPACT, (275, 50), (300, 52), (299, 62), (274, 60)), red, a >= 6)
    ramp(a, quad(s, "SECRET", IMPACT, (269, 63), (306, 66), (304, 76), (268, 72)), red, a >= 6)
    ramp(a, quad(s, "TAKE YOUR PICK", COMIC, (262, 120), (265, 213), (250, 213), (247, 120)), PRINT, a >= 6)
    ramp(a, quad(s, "NIGHT SPOTS", ARIALBLK, (305, 108), (310, 221), (285, 221), (279, 107)), PRINT, a >= 6)
    ramp(a, quad(s, "BLONDES TOO!", ARIALBD, (65, 146), (131, 131), (132, 140), (67, 155)), [(170, 1), (110, 3)], (a >= 3) & (a <= 6))
    back(v, a); show(v, (30, 30, 320, 224), 3); v.commit()

    v = p.add("paper", 0x36E80, 40, 28, 0xE900); a = np.array(v.grid)
    m = area(s, [(275, 141), (304, 145), (301, 162), (276, 158), (272, 153)])
    a[m & ((a == 2) | (a == 12))] = 13
    for args in (("BIG", IMPACT, (277, 142), (301, 145), (301, 152), (276, 149)), ("TRADE", IMPACT, (275, 151), (302, 155), (301, 162), (275, 158))):
        ramp(a, quad(s, *args), [(120, 2)], m)
    back(v, a); show(v, (236, 120, 320, 180), 5); v.commit()
    return p


def B_GR053():
    """the pile of magazines (two layers) and the desk plate"""
    p = with_menus("B_GR053")
    v = p.add("pile", 0x2EDC2, 40, 28, 0x24842); o = p.add("pile over", 0x2F682, 40, 28, 0x2C2A2)
    a, q = np.array(v.grid), np.array(o.grid); s = a.shape
    # LONDON COLLECTION: the letters are holes in the upper layer that show colour 10 of the lower one
    m = area(s, [(18, 92), (30, 74), (72, 48), (92, 62), (70, 82), (36, 104), (14, 98)])
    skin = area(s, [(0, 70), (26, 74), (20, 100), (0, 100)])
    old = m & (a == 10); hole = m & grow(old) & (q < 4)
    arm = np.zeros(s, bool); arm[80:98, 10:28] = True; arm &= a == 10                  # the last letters run over the arm
    heal(a, old & skin | arm); a[old & ~skin & ~arm] = 0
    q[hole & ~grow(skin)] = 4
    for args in (("LONDON", ARIALBD, (28, 85), (70, 53), (76, 62), (34, 94)), ("COLLECTION", ARIALBD, (32, 97), (80, 60), (85, 68), (37, 105))):
        k = quad(s, *args); ok = q > 0
        ramp(a, k, [(120, 10)], ok); ramp(q, k, [(120, 0), (50, 2)], ok)
    # WOMAN
    m = area(s, [(84, 0), (142, 0), (146, 27), (123, 38), (123, 58), (106, 62), (92, 50), (82, 20)])
    a[m & (a < 14)] = 14
    lim = m & (a == 14)
    ramp(a, quad(s, "WOMAN", ARIALBD, (83, 17), (133, 2), (139, 24), (91, 40)), [(120, 5)], lim)
    ramp(a, quad(s, "MAGAZINE", ARIALBD, (82, 49), (121, 37), (123, 45), (84, 57)), [(110, 2)], a >= 13)
    m = area(s, [(42, 3), (60, 3), (78, 44), (74, 49), (62, 42)]); heal(a, grow(m & (a <= 12)))
    ramp(a, quad(s, "DIET", ARIALBD, (45, 14), (72, 6), (77, 19), (50, 28)), [(150, 10), (70, 12)], a >= 13)
    # FLOWER & BUTTERFLY
    m = area(s, [(146, 38), (222, 19), (248, 19), (256, 40), (232, 46), (180, 58), (152, 66), (146, 50)])
    a[grow(m & (a >= 5) & (a <= 8)) & (a != 9)] = 9
    ramp(a, quad(s, "FLOWER &", ARIALBLK, (150, 38), (230, 20), (232, 33), (154, 51)), [(120, 5), (55, 8)], a == 9)
    ramp(a, quad(s, "BUTTERFLY", ARIALBLK, (156, 53), (247, 32), (249, 44), (160, 66)), [(120, 5), (55, 8)], a == 9)
    # HEIRESS
    m = area(s, [(262, 124), (296, 111), (308, 111), (314, 123), (270, 137), (262, 134)]); heal(a, m & ((a == 11) | (a == 3)))
    ramp(a, quad(s, "HEIRESS", ARIALBD, (264, 126), (307, 113), (309, 122), (267, 135)), [(105, 11)], (a == 8) | (a == 9))
    # ACCESSORIES
    m = area(s, [(278, 0), (296, 0), (294, 40), (288, 62), (290, 88), (272, 88), (274, 40)]); a[m & ((a == 10) | (a == 11))] = 12
    ramp(a, quad(s, "ACCESSORIES", ARIALBD, (294, 2), (288, 87), (276, 86), (282, 1)), [(150, 10), (70, 11)], a == 12)
    # COOL GUY
    m = area(s, [(70, 106), (92, 108), (97, 109), (103, 111), (101, 125), (98, 126), (80, 124), (67, 122)]); a[m] = 12
    m = area(s, [(109, 109), (150, 112), (168, 117), (176, 132), (109, 127)]); a[m & (a <= 11)] = 12
    a[grow(islands((a <= 11), (56, 126, 178, 166)))] = 12
    lim = a == 12
    x = 69                                                  # too narrow for a font: drawn by hand, sloping with the cover
    for g in (("10001", "11011", "11111", "10101", "10101", "10001"), ("0110", "1001", "1001", "1001", "1001", "0110"),
              ("1001", "1101", "1111", "1011", "1001", "1001"), ("111", "010", "010", "010", "010", "010"), ("1001", "1001", "1111", "1001", "1001", "1001"),
              ("100", "100", "100", "100", "100", "111"), ("101", "101", "101", "010", "010", "010")):
        for y, row in enumerate([g[0], g[0], g[1], g[2], g[2], g[3], g[3], g[4], g[5], g[5]]):
            for k, c in enumerate(row):
                if c == "1":
                    a[111 + y + (x + k - 69) // 9, x + k - y // 9] = 1
        x += len(g[0]) + 1
    ramp(a, quad(s, "SPECIAL ISSUE", ARIALBD, (109, 114), (166, 120), (166, 129), (108, 123)), [(110, 2)], lim)
    k = ("COOL GUY", ARIALBLK, (62, 131), (172, 143), (170, 160), (60, 149))
    k = quad(s, *k) >= 120; a[grow(k) & lim] = 1; a[k & lim] = 5
    # MIRAGE, FEATURES
    m = area(s, [(0, 131), (11, 130), (22, 133), (37, 163), (39, 178), (41, 186), (44, 196), (44, 204), (30, 209), (20, 212), (0, 216)]); a[m] = 14
    k = quad(s, "MIRAGE", ARIALBLK, (21, 136), (42, 200), (30, 205), (8, 141)) >= 120; a[grow(k) & m] = 1; a[k & m] = 9
    ramp(a, quad(s, "FEATURES", ARIALBD, (8, 160), (24, 208), (16, 210), (0, 163)), [(110, 2)], a == 14)
    # BOYS, GAMES
    m = area(s, [(178, 194), (212, 174), (246, 174), (266, 196), (264, 206), (222, 224), (180, 224)])
    a[m & (a != 4)] = 4
    a[area(s, [(250, 207), (264, 203), (276, 201), (293, 211), (298, 224), (250, 224)]) & (a != 4)] = 4
    a[area(s, [(274, 198), (284, 198), (294, 206), (290, 212), (274, 206)]) & (a > 9) & (q == 0)] = 4
    a[208:219, 245:254] = 4
    k = ("BOYS", ARIALBLK, (184, 194), (250, 177), (257, 203), (191, 220))
    lim = a == 4
    big = grow(quad(s, *k, thick=6) > 110, 2)
    a[big & lim] = 2; ramp(a, quad(s, *k), [(130, 12)], big & lim)
    ramp(a, quad(s, "GAMES", ARIALBD, (257, 212), (294, 207), (296, 217), (259, 223)), [(110, 11)], a == 4)
    # SPECIAL (over LADY)
    m = area(s, [(242, 138), (250, 139), (287, 156), (285, 166), (276, 164), (242, 149)])
    a[m] = 0; f = m & (q != 9) & (q != 7); q[f] = 9
    k = quad(s, "SPECIAL", ARIALBD, (245, 140), (282, 156), (279, 164), (242, 148))
    ramp(a, k, [(110, 1)], q == 9); ramp(q, k, [(110, 0), (55, 8)], q == 9)
    back(v, a); back(o, q)
    show(v, (0, 0, 320, 224), 3)
    old = [np.array(x.old) for x in (v, o)]
    for u, w in (old, (a, q)):
        SHOTS.append(Image.fromarray((np.where(w > 0, w, u) * 17).astype(np.uint8)).resize((960, 672), 0))
    v.commit(); o.commit()

    v = p.add("desk", 0x12430, 40, 28, 0xA850); a = np.array(v.grid); s = a.shape
    a[area(s, [(251, 187), (299, 187), (301, 205), (251, 205)]) & (a != 11)] = 11
    ramp(a, quad(s, "CHIEF", ARIALBD, (254, 189), (297, 189), (297, 203), (253, 203)), [(150, 1), (90, 9), (45, 10)], a == 11)
    back(v, a); show(v, (236, 176, 320, 216), 5); v.commit()
    return p


def B_GR082():
    """the hand-drawn map card; the bar sign of build_bar_signs.py is in the same file"""
    s0 = bar.variant("B_GR082", 28, 1152, 882, -8, 0, rot=128); s0.save()
    p = Pic("B_GR082", chain=True); v = p.add("card", 0x35A18, 40, 28, 0x2FF60)
    a = np.array(v.grid); s = a.shape
    dark = a <= 5
    for box in ((110, 68, 156, 87), (147, 110, 176, 128), (100, 124, 129, 142)):
        a[islands(dark, box)] = 15
    for poly in ([(112, 74), (136, 74), (140, 69), (155, 76), (155, 84), (137, 84), (137, 85), (125, 85), (125, 88), (112, 88)],
                 [(149, 112), (175, 112), (175, 127), (148, 127), (147, 122), (150, 120)], [(104, 127), (112, 123), (128, 123), (128, 139), (104, 140)],
                 [(124, 176), (149, 176), (149, 184), (146, 184), (140, 183), (124, 183)]):
        a[area(s, poly) & (a <= 5)] = 15
    a[area(s, [(198, 103), (225, 103), (225, 118), (198, 118)])] = 15
    lim = a == 15
    for args, pen in ((("MARKET", COMIC, (112, 72), (151, 72), (151, 82), (112, 82)), 2), (("RICE", COMIC, (152, 112), (175, 112), (175, 120), (152, 120)), 2),
                      (("PARK", COMIC, (107, 128), (129, 128), (129, 136), (107, 136)), 2), (("POLICE", COMIC, (112, 168), (144, 168), (144, 176), (112, 176)), 2),
                      (("HERE!", COMIC, (201, 105), (230, 105), (230, 116), (201, 116)), 10)):
        ramp(a, quad(s, *args), [(165, 2), (110, 3), (70, 4), (35, 5)] if pen == 2 else [(130, 10), (80, 11), (35, 12)], lim)
    ramp(a, stroke(s, [(98, 130), (107, 144)], 3.2), [(220, 2), (150, 3), (90, 4), (35, 5)], a == 15)        # the edge of the park
    back(v, a); show(v, (64, 40, 240, 200), 5); v.commit()
    # 北風荘, the name plate of the apartment house
    v = p.add("plate", 0x35158, 40, 28, 0x2ABE0); a = np.array(v.grid); s = a.shape
    m = area(s, [(177, 74), (200, 74), (200, 123), (195, 128), (195, 133), (182, 133), (177, 128)]); heal(a, m & (a <= 4)); a[120:128, 184:200] = 5
    for txt, y in (("KITA", 77), ("KAZE", 92), ("SO", 107)):
        w = 11 if len(txt) == 2 else 22
        ramp(a, quad(s, txt, ARIALBD, (189 - w / 2, y), (189 + w / 2, y), (189 + w / 2, y + 11), (189 - w / 2, y + 11)), [(125, 1), (75, 4)], a >= 5)
    back(v, a); show(v, (160, 56, 220, 150), 6); v.commit()
    return p


def B_GR075():
    """the heel comes down: the drawn sound effect"""
    p = with_menus("B_GR075"); v = p.add("sound", 0x2EC8A, 33, 12, 0x15420); a = np.array(v.grid); s = a.shape
    keep = np.zeros(s, bool); keep[4:33, 111:141] = True; keep[32:61, 229:264] = True       # the white impact marks
    keep &= grow(((a >= 6) & (a <= 8)) | (a == 15)); a[~keep] = 0
    for ch, x, y, w, h in (("C", 2, 40, 38, 50), ("R", 40, 35, 38, 50), ("U", 78, 41, 36, 49), ("N", 116, 36, 37, 50), ("C", 154, 41, 36, 50), ("H", 190, 36, 37, 50)):
        m = quad(s, ch, IMPACT, (x + 6, y), (x + w, y - 3), (x + w - 6, y + h - 5), (x, y + h)) >= 120; ok = a == 0
        a[grow(m, 2) & ok] = 1; a[grow(m) & ok] = 5; a[m & ok] = 12
    back(v, a); show(v, (0, 0, 264, 96), 4); v.commit()
    return p


def B_GR052():
    """おでん on the box behind the shopkeeper"""
    p = with_menus("B_GR052"); v = p.add("shop", 0x2BA82, 40, 28, 0x228C2); a = np.array(v.grid); s = a.shape
    cover = area(s, [(22, 31), (59, 31), (47, 72), (10, 72)])
    a[cover & grow(a == 7, 2) & (a >= 7) & (a <= 13) & ~area(s, [(46, 28), (60, 28), (60, 42), (50, 42)])] = 14
    ramp(a, quad(s, "ODEN", ARIALBD, (21, 41), (55, 42), (52, 52), (18, 51)), [(140, 7), (85, 11), (45, 13)], cover)
    back(v, a); show(v, (0, 16, 90, 90), 6); v.commit()
    return p


def B_GR090():
    """the name plate beside the apartment door, one for each borrowed life: 富山宗吉, 田辺潤吉. Two sets of ten
    tiles (2 across), which the game swaps; the surnames read downwards"""
    p = Pic("B_GR090")
    font = dict(T="11111 00100 00100 00100 00100 00100 00100", O="01110 10001 10001 10001 10001 10001 01110",
                Y="10001 10001 01010 00100 00100 00100 00100", A="01110 10001 10001 11111 10001 10001 10001",
                M="10001 11011 10101 10101 10001 10001 10001", N="10001 11001 11001 10101 10011 10011 10001",
                B="11110 10001 10001 11110 10001 10001 11110", E="11111 10000 10000 11110 10000 10000 11111")
    for off, name in ((0x2A80, "TOYAMA"), (0x2BC0, "TANABE")):
        at = lambda x, y: off + (y // 8 * 2 + x // 8) * 32 + y % 8 * 4 + x % 8 // 2
        a = np.array([[p.dec[at(x, y)] >> (0 if x & 1 else 4) & 15 for x in range(16)] for y in range(40)]); old = a.copy()
        assert (a[:36, :3] == (3, 4, 0)).all() and (a[36] == 15).sum() == 13
        a[:36, 3:] = 15
        for k, ch in enumerate(name):
            for v, row in enumerate(font[ch].split()):
                for u, bit in enumerate(row):
                    if bit == "1":
                        a[1 + k * 6 + u, 12 - v] = 1
        for y in range(40):
            for x in range(0, 16, 2):
                p.dec[at(x, y)] = int(a[y, x]) << 4 | int(a[y, x + 1])
        for q in (old, a):
            SHOTS.append(Image.fromarray(q.astype(np.uint8) * 17).resize((160, 400), 0))
    return p


def B_GR150():
    """night street: ほてる H pillar and うまい.. board (its other signs and menus: build_ep3_signs.py, build_ep3_choices.py)"""
    p = Pic("B_GR150", chain=True); v = p.add("street", 0xDA20, 40, 28, 0x5DA0); g = v.grid
    for y in range(2, 53):
        for x in range(186, 195):
            g[y][x] = 5
    for i, ch in enumerate("HOTEL"):
        put(g, stretched(ch, ARIALBD, 9, 8), 186, 3 + i * 10, 0xF, hi=120)
    for y in range(112, 124):
        for x in range(252, 280):
            g[y][x] = 9
    put(g, stretched("YUM!", ARIALBD, 25, 10), 253, 113, 1, 0xB, 130, 70)
    show(v, (170, 0, 300, 150), 5); v.commit()
    return p


ALL = [B_GR011, B_GR041, B_GR120, PRO_C02, YS_S0701, YS_S0526, B_GR050, BK_OPEN, B_GR020, BA_S2120, BA_S2132, B_GR290, B_GR080, B_GRB00, B_GRT02,
       YS_S0205, YS_S0500, B_GR070, B_GR076, B_GR340, B_GR150, HAIKEI1, B_GR052, B_GR053, B_GR082, B_GR075, B_GR090]


def one(name, save):
    SHOTS.clear(); print(name, flush=True)
    try:
        p = globals()[name]()
    finally:                                                # the preview also helps when the tiles did not fit
        OUT.mkdir(parents=True, exist_ok=True)
        pairs = [(SHOTS[i], SHOTS[i + 1]) for i in range(0, len(SHOTS), 2)]
        if pairs:
            im = Image.new("L", (sum(a.width + 6 for a, _ in pairs), max(2 * a.height + 6 for a, _ in pairs)), 90); x = 0
            for a, b in pairs:
                im.paste(a, (x, 0)); im.paste(b, (x, a.height + 6)); x += a.width + 6
            im.save(OUT / f"{name}.png")
    if save:
        p.save()


if __name__ == "__main__":
    for n in [a for a in sys.argv[1:] if not a.startswith("-")] or [f.__name__ for f in ALL]:
        one(n, "--save" in sys.argv)
