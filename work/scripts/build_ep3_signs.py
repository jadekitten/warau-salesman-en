"""
Episode 3 background signs (ring-LZ B_GR files; first stream re-encoded to its exact length).
  B_GR100 / B_GR130  stock board 東証ダウ / 終値 -> TSE DOW / CLOSE  (40x12 screen, tiles 0..470)
Tile limits and map extents come from the scene scripts' DMA lists (bgr_scene_info.py).
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from scene_edit import Screen
from render_all_backgrounds import decomp, tsk_layout, EXT

PREV = Path(r"H:\salesman\work\ui_audit\signs")
ARIALBD = r"C:\Windows\Fonts\arialbd.ttf"
ARIAL = r"C:\Windows\Fonts\arial.ttf"


def mask(text, font, size, ss=4):
    f = ImageFont.truetype(font, size * ss)
    b = f.getbbox(text)
    im = Image.new("L", (b[2] - b[0] + 2 * ss, b[3] - b[1] + 2 * ss), 0)
    ImageDraw.Draw(im).text((ss - b[0], ss - b[1]), text, font=f, fill=255)
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    px = im.load()
    return [[px[x, y] for x in range(im.width)] for y in range(im.height)]


def stretched(text, font, w, h):
    m = mask(text, font, 48)
    im = Image.new("L", (len(m[0]), len(m))); im.putdata([v for row in m for v in row])
    im = im.resize((w, h), Image.LANCZOS); px = im.load()
    return [[px[x, y] for x in range(w)] for y in range(h)]


def spaced(text, font, cw, h, gap):
    """each letter stretched to cw x h, separated by gap columns"""
    cols = []
    for i, ch in enumerate(text):
        m = stretched(ch, font, cw, h)
        if i:
            cols += [[0] * h for _ in range(gap)]
        cols += [[m[y][x] for y in range(h)] for x in range(cw)]
    return [[cols[x][y] for x in range(len(cols))] for y in range(h)]


def fit(text, font, w, h):
    for size in range(40, 4, -1):
        m = mask(text, font, size)
        if len(m[0]) <= w and len(m) <= h:
            return m
    raise ValueError(text)


def stamp(g, m, cx, cy, core, edge=None, hi=150, lo=60):
    h, w = len(m), len(m[0])
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    for y in range(h):
        for x in range(w):
            a = m[y][x]
            if a >= hi:
                g[y0 + y][x0 + x] = core
            elif a >= lo and edge is not None:
                g[y0 + y][x0 + x] = edge


def recolor(g, x0, y0, x1, y1, src, dst):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if g[y][x] in src:
                g[y][x] = dst


def preview(s, name):
    im = Image.new("L", (320, len(s.grid))); im.putdata([min(255, v * 17) for row in s.grid for v in row])
    PREV.mkdir(parents=True, exist_ok=True)
    im.resize((960, 3 * len(s.grid)), Image.NEAREST).save(PREV / f"{name}.png")


def ring_screen(name, rows, words, tile_limit):
    d = decomp((EXT / name).read_bytes())
    _, _, _, mo = tsk_layout(d)
    return Screen(name, "ring", mo, 0, rows=rows, region=(mo, words), tile_limit=tile_limit)


def stock_board(name):
    s = ring_screen(name, 12, 480, 471)
    g = s.grid
    recolor(g, 164, 35, 292, 59, (0xD, 4), 3)                      # 東証ダウ
    stamp(g, fit("TSE DOW", ARIALBD, 120, 18), 226, 48, 0xD, 4)
    recolor(g, 160, 66, 201, 86, (2, 4), 5)                        # 終値
    stamp(g, fit("CLOSE", ARIALBD, 36, 12), 181, 76, 2, 4)
    preview(s, name)
    return s


FONT35 = {   # 3x5 pixel capitals for very small plates
    "A": ["010", "101", "111", "101", "101"], "C": ["011", "100", "100", "100", "011"],
    "E": ["111", "100", "110", "100", "111"], "H": ["101", "101", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"], "N": ["1001", "1101", "1011", "1001", "1001"],
    "O": ["010", "101", "101", "101", "010"], "R": ["110", "101", "110", "101", "101"],
    "S": ["011", "100", "010", "001", "110"], "T": ["111", "010", "010", "010", "010"],
    "X": ["101", "101", "010", "101", "101"], "Y": ["101", "101", "010", "010", "010"],
    "(": ["01", "10", "10", "10", "01"], ")": ["10", "01", "01", "01", "10"], " ": ["00"] * 5,
}


def font35(text, gap=1):
    rows = [""] * 5
    for i, ch in enumerate(text):
        for r in range(5):
            rows[r] += FONT35[ch][r] + ("0" * gap if i < len(text) - 1 else "")
    return [[255 if c == "1" else 0 for c in row] for row in rows]


def embossed(g, m, cx, cy, ink=2, hi=7, sh=5):
    """station-sign style: ink with a light edge above/left and a shadow below/right"""
    h, w = len(m), len(m[0])
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    on = lambda x, y: 0 <= y < h and 0 <= x < w and m[y][x] >= 128
    for y in range(-1, h + 1):
        for x in range(-1, w + 1):
            X, Y = x0 + x, y0 + y
            if on(x, y):
                g[Y][X] = ink
            elif on(x + 1, y) or on(x, y + 1):
                g[Y][X] = hi
            elif on(x - 1, y) or on(x, y - 1):
                g[Y][X] = sh


def b_gr010():
    """station: 丸々駅 / MARUMARU STATION / (北口) -> MARUMARU / STATION / (NORTH EXIT);
    door plates 出口 / 入口 -> EXIT / ENTRY. Tiles 0..1371 stay resident for this map."""
    s = ring_screen("B_GR010", 28, 1511, 1372)
    g = s.grid
    for y in range(85, 116):                      # plate interior back to plain 3
        for x in range(166, 236):
            g[y][x] = 3
    embossed(g, fit("MARUMARU", ARIALBD, 64, 11), 201, 91)
    embossed(g, font35("STATION"), 201, 102)
    embossed(g, font35("(NORTH EXIT)"), 201, 110)
    for x0, bg, txt in ((128, 6, "EXIT"), (236, 6, "ENTRY")):
        for y in range(146, 153):
            for x in range(x0 + 2, x0 + 27):
                g[y][x] = bg
        stamp(g, font35(txt), x0 + 14, 149, 2)
    preview(s, "B_GR010")
    return s


FONT56 = {   # 5x6 capitals for the stacked vertical sign
    "T": ["11111", "00100", "00100", "00100", "00100", "00100"],
    "E": ["11111", "10000", "11110", "10000", "10000", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "11111"],
    "C": ["01111", "10000", "10000", "10000", "10000", "01111"],
    "U": ["10001", "10001", "10001", "10001", "10001", "01110"],
    "B": ["11110", "10001", "11110", "10001", "10001", "11110"],
}


def neon3(g, m, cx, cy, fill, ring, edge):
    """three-ring neon letters as on the street signs: body `fill`, inner rim `ring`, outline `edge`"""
    h, w = len(m), len(m[0])
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    on = lambda x, y: 0 <= y < h and 0 <= x < w and m[y][x] >= 128
    n4 = ((1, 0), (-1, 0), (0, 1), (0, -1))
    n8 = n4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))
    for y in range(-1, h + 1):
        for x in range(-1, w + 1):
            X, Y = x0 + x, y0 + y
            if on(x, y):
                g[Y][X] = ring if any(not on(x + a, y + b) for a, b in n4) else fill
            elif any(on(x + a, y + b) for a, b in n8):
                g[Y][X] = edge


STREET_REF = "B_GR150"


def street_rotation(name):
    """column rotation (cells) of this file's 64-wide street map relative to B_GR150"""
    def words(n):
        d = decomp((EXT / n).read_bytes()); w, _, _, mo = tsk_layout(d)
        return w[:1792]
    a, b = words(STREET_REF), words(name)
    best = max(range(64), key=lambda k: sum(b[r * 64 + (c - k) % 64] == a[r * 64 + c]
                                            for r in range(1, 28) for c in range(64)))
    return best


def street(name):
    """占い館 neon -> TAROT; vertical テレクラ -> TELE / CLUB (stacked). 64x28 panorama, tiles 0..748"""
    s = ring_screen(name, 28, 1792, 749)
    s_w = 64
    rot = street_rotation(name)
    W = 8 * s_w
    # s.grid is 40 cells wide in Screen by default -> rebuild with width 64
    d = decomp((EXT / name).read_bytes()); _, _, _, mo = tsk_layout(d)
    s = Screen(name, "ring", mo, 0, width=64, rows=28, region=(mo, 1792), tile_limit=749)
    px = (rot * 8) % W
    view = [row[-px:] + row[:-px] if px else row[:] for row in s.grid]   # view == B_GR150 layout
    v = view
    # 占い館
    for y in range(33, 55):
        for x in range(26, 78):
            v[y][x] = 1
    neon3(v, spaced("TAROT", r"C:\Windows\Fonts\arialbd.ttf", 8, 15, 2), 51, 44, 8, 9, 0xA)
    # テレクラ: rebuild the plate's two-row stripe pattern, then stack the letters
    even = v[108][232:252]; odd = v[109][232:252]
    for y in range(110, 177):
        v[y][232:252] = (even if y % 2 == 0 else odd)[:]
    y = 111
    for i, ch in enumerate("TELECLUB"):
        if i == 4:
            y += 3
        for r, row in enumerate(FONT56[ch]):
            for c, bit in enumerate(row):
                if bit == "1":
                    v[y + r][239 + c] = 4
                    if v[y + r + 1][240 + c] != 4:
                        v[y + r + 1][240 + c] = 3
        y += 8
    for yy, row in enumerate(view):
        s.grid[yy][:] = row[px:] + row[:px] if px else row
    print(name, "rotation", rot)
    preview64(s, name)
    return s


def preview64(s, name):
    im = Image.new("L", (len(s.grid[0]), len(s.grid))); im.putdata([min(255, v * 17) for row in s.grid for v in row])
    im.resize((3 * im.width, 3 * im.height), Image.NEAREST).save(PREV / f"{name}.png")


def b_gr150():
    return street("B_GR150")


def b_gr160():
    return street("B_GR160")


def b_gr077():
    return street("B_GR077")


def b_gr131():
    return street("B_GR131")


HEART = ["0110110", "1111111", "1111111", "1111111", "0111110", "0011100", "0001000"]


def rings(g, core, x0, y0, colours):
    """core mask (bools) drawn with colours[0], then one-pixel rings colours[1:] grown outward"""
    h, w = len(core), len(core[0])
    pad = len(colours)
    H, W = h + 2 * pad, w + 2 * pad
    lvl = [[None] * W for _ in range(H)]
    for y in range(h):
        for x in range(w):
            if core[y][x]:
                lvl[y + pad][x + pad] = 0
    for k in range(1, len(colours)):
        prev = [row[:] for row in lvl]
        for y in range(H):
            for x in range(W):
                if prev[y][x] is None and any(0 <= y + b < H and 0 <= x + a < W and prev[y + b][x + a] is not None
                                              for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))):
                    lvl[y][x] = k
    for y in range(H):
        for x in range(W):
            if lvl[y][x] is not None:
                g[y0 + y - pad][x0 + x - pad] = colours[lvl[y][x]]


def sweet_heart_core():
    letters = []
    for ch in "SWEET#HEART":
        if ch == "#":
            letters.append([[c == "1" for c in row] + [False] for row in ["0000000"] * 3 + HEART + ["0000000"] * 3])
        else:
            m = stretched(ch, ARIALBD, 8, 13)
            letters.append([[v >= 150 for v in row] for row in m])
    h = 13; out = [[] for _ in range(h)]
    for i, L in enumerate(letters):
        for y in range(h):
            out[y] += (([False] * 4) if i else []) + L[y]
    return out


def bk_sc(name, sweet=True, ox=0):
    """daytime street: すいーと♥はーと -> SWEET♥HEART, 占い館 -> TAROT"""
    d = decomp((EXT / name).read_bytes())
    w, _, _, mo = tsk_layout(d)
    limit = max(x & 0x7FF for x in w[:1120]) + 1
    s = Screen(name, "ring", mo, 0, region=(mo, 1120), tile_limit=limit)
    g = s.grid
    if sweet:
        for y in range(48, 71):
            for x in range(16 + ox, 152 + ox):
                g[y][x] = 1
        core = sweet_heart_core()
        x0 = 16 + ox + (136 - len(core[0])) // 2
        rings(g, core, x0, 53, [2, 7, 8, 0xB])
    for y in range(33, 55):
        for x in range(186 + ox, 238 + ox):
            g[y][x] = 1
    neon3(g, spaced("TAROT", ARIALBD, 8, 15, 2), 211 + ox, 44, 8, 9, 0xA)
    preview(s, name)
    return s


def draw_daytime(g):
    """the BK_SC02-coordinate redraw, on any grid laid out like BK_SC02"""
    for y in range(48, 71):
        for x in range(16, 152):
            g[y][x] = 1
    core = sweet_heart_core()
    rings(g, core, 16 + (136 - len(core[0])) // 2, 53, [2, 7, 8, 0xB])
    for y in range(33, 55):
        for x in range(186, 238):
            g[y][x] = 1
    neon3(g, spaced("TAROT", ARIALBD, 8, 15, 2), 211, 44, 8, 9, 0xA)


def bk_sc05():
    """two camera positions in one screen: stored x < 216 shows BK_SC02 shifted (-104, +16),
    stored x >= 216 shows it shifted (+216, +8)"""
    name = "BK_SC05.TSK"
    d = decomp((EXT / name).read_bytes())
    w, _, _, mo = tsk_layout(d)
    limit = max(x & 0x7FF for x in w[:1120]) + 1
    s = Screen(name, "ring", mo, 0, region=(mo, 1120), tile_limit=limit)
    g = s.grid
    for (lo, hi), (ox, oy) in (((0, 216), (-104, 16)), ((216, 320), (216, 8))):
        canvas = [[0] * 320 for _ in range(224)]
        valid = lambda x, y: lo <= x + ox < hi and 0 <= y + oy < 224
        for y in range(224):
            for x in range(320):
                if valid(x, y):
                    canvas[y][x] = g[y + oy][x + ox]
        before = [row[:] for row in canvas]
        draw_daytime(canvas)
        for y in range(224):
            for x in range(320):
                if valid(x, y) and canvas[y][x] != before[y][x]:
                    g[y + oy][x + ox] = canvas[y][x]
    preview(s, name)
    return s


def bk_sc02():
    return bk_sc("BK_SC02.TSK")


def bk_sc03():
    return bk_sc("BK_SC03.TSK")


def bk_sc04():
    return bk_sc("BK_SC04.TSK")


def bk_sc06():
    return bk_sc("BK_SC06.TSK")


def b_gr100():
    return stock_board("B_GR100")


def b_gr130():
    return stock_board("B_GR130")


if __name__ == "__main__":
    for fn in [globals()[a] for a in sys.argv[1:] if not a.startswith("-")] or (b_gr010, b_gr100, b_gr130, b_gr150, b_gr160, b_gr077, b_gr131,
                                                                             bk_sc02, bk_sc03, bk_sc04, bk_sc05, bk_sc06):
        s = fn()
        if "--save" in sys.argv:
            s.save()
