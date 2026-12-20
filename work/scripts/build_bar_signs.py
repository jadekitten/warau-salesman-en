"""
Redraws the "BAR 魔の巣" signboard (the bar is "Bar Ma no Su" in the English menus) as
"MA NO SU" in the same hollow neon-tube style, in every screen that shows it.

Big wall plate: the kanji are neon outlines (1 = dark edge, 15/7 = white / light tube) on a grey
plate dithered 8/9. The kanji are erased (plate rebuilt from same-parity neighbours so the dither
continues), then the English is drawn as a filled glyph mask turned into the same three rings
and sheared to the plate's perspective.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from scene_edit import Screen
from render_all_backgrounds import decomp, tsk_layout, EXT

PREV = Path(r"H:\salesman\work\ui_audit\signs")



def in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % len(poly)]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            inside = not inside
    return inside


def erase_neon(g, poly, plate=(8, 9)):
    """replace neon pixels inside poly by the plate pattern continued from the nearest plate pixel
    of the same x parity in the same row (keeps the 8/9 checker dither and its gradient)"""
    H, W = len(g), len(g[0])
    for y in range(H):
        row = g[y]
        todo = [x for x in range(W) if in_poly(x + .5, y + .5, poly) and row[x] not in plate]
        src = row[:]
        for x in todo:
            for k in range(2, 80, 2):
                for xx in (x - k, x + k):
                    if 0 <= xx < W and src[xx] in plate and xx not in todo:
                        row[x] = src[xx]; break
                else:
                    continue
                break


def glyph_mask(text, font, height, width, shear_x, slope):
    """filled text mask: fitted to (width, height), then x += shear_x * y, y += slope * x"""
    SS = 4
    f = ImageFont.truetype(font, height * SS * 2)
    b = f.getbbox(text)
    im = Image.new("L", (b[2] - b[0] + 8, b[3] - b[1] + 8), 0)
    ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), text, font=f, fill=255)
    im = im.resize((width, height), Image.LANCZOS)
    # shear with an affine map (PIL wants the inverse): out(x, y) = in(x - sx*y', y - slope*x)
    W2 = width + int(abs(shear_x) * height) + 2
    H2 = height + int(abs(slope) * width) + 2
    ox = -shear_x * height if shear_x < 0 else 0
    im = im.transform((W2, H2), Image.AFFINE,
                      (1, -shear_x, -ox - 0, -slope, 1 + slope * shear_x, slope * ox),
                      resample=Image.BICUBIC)
    px = im.load()
    return [[px[x, y] > 110 for x in range(W2)] for y in range(H2)]


def morph(m, grow):
    H, W = len(m), len(m[0])
    out = [[False] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            vals = [m[yy][xx] for yy in (y - 1, y, y + 1) for xx in (x - 1, x, x + 1) if 0 <= yy < H and 0 <= xx < W]
            out[y][x] = any(vals) if grow else (len(vals) == 9 and all(vals))
    return out


def draw_neon(g, mask, x0, y0):
    """nibble 1 is the light tube colour and 15 the dark edge in this palette (7 = mid grey)"""
    e1 = morph(mask, False); e2 = morph(e1, False); e3 = morph(e2, False); d1 = morph(mask, True)
    for y in range(len(mask)):
        for x in range(len(mask[0])):
            X, Y = x0 + x, y0 + y
            if not (0 <= Y < len(g) and 0 <= X < len(g[0])):
                continue
            if d1[y][x] and not mask[y][x]:
                g[Y][X] = 15                    # dark outer edge
            elif mask[y][x] and not e2[y][x]:
                g[Y][X] = 1                     # 2px light tube
            elif e2[y][x] and not e3[y][x]:
                g[Y][X] = 7                     # inner edge


def preview(scr, path):
    im = Image.new("L", (320, len(scr.grid)))
    im.putdata([255 - min(255, v * 16) for row in scr.grid for v in row])   # 1 = light, 15 = dark
    PREV.mkdir(parents=True, exist_ok=True)
    im.resize((960, 3 * len(scr.grid)), Image.NEAREST).save(path)


def big_plate(g, ox=0, oy=0, h=42, w=146):
    """the wall plate as seen in B_GR161 at offset (0, 0); other screens pass their offset"""
    poly = [(110 + ox, 36 + oy), (266 + ox, 52 + oy), (266 + ox, 128 + oy), (106 + ox, 120 + oy)]
    erase_neon(g, poly)
    m = glyph_mask("MA NO SU", r"C:\Windows\Fonts\DejaVuSerifCondensed-Bold.ttf", h, w, -0.14, 0.16)
    draw_neon(g, m, 118 + ox + (146 - w) // 2, 50 + oy + (42 - h) // 2)


def flat_text(text, font, size, angle):
    """antialias-free rotated text mask (for small plate lettering)"""
    SS = 4
    f = ImageFont.truetype(font, size * SS)
    b = f.getbbox(text)
    im = Image.new("L", (b[2] - b[0] + 8 * SS, b[3] - b[1] + 8 * SS), 0)
    ImageDraw.Draw(im).text((4 * SS - b[0], 4 * SS - b[1]), text, font=f, fill=255)
    im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    im = im.resize((im.width // SS, im.height // SS), Image.LANCZOS)
    px = im.load()
    return [[px[x, y] > 100 for x in range(im.width)] for y in range(im.height)]


def hanging_plate(g, ox=0, oy=0):
    """small slanted plate: fill 13, lettering 14; keep "BAR", replace 魔の巣 with MA NO SU"""
    plate = [(41 + ox, 80 + oy), (88 + ox, 36 + oy), (88 + ox, 93 + oy), (41 + ox, 130 + oy)]
    bar = [(36 + ox, 72 + oy), (68 + ox, 42 + oy), (79 + ox, 57 + oy), (39 + ox, 93 + oy)]
    for y in range(len(g)):
        for x in range(len(g[0])):
            if g[y][x] == 14 and in_poly(x + .5, y + .5, plate) and not in_poly(x + .5, y + .5, bar):
                g[y][x] = 13
    m = flat_text("MA NO SU", r"C:\Windows\Fonts\arialbd.ttf", 10, 40)
    cx, cy = 66 + ox, 96 + oy
    x0, y0 = cx - len(m[0]) // 2, cy - len(m) // 2
    for y, row in enumerate(m):
        for x, on in enumerate(row):
            X, Y = x0 + x, y0 + y
            if on and in_poly(X + .5, Y + .5, plate):
                g[Y][X] = 14


def snap_plain(scr, plate=(8, 9), tol=3):
    """changed cells that ended up plain plate: replace by the untouched plain-plate cell (any row)
    with the closest dither density, if within tol pixels, so they reuse an existing tile"""
    g, o = scr.grid, scr.orig
    cell = lambda G, r, c: [G[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)]
    plain = lambda px: all(v in plate for row in px for v in row)
    dens = lambda px: sum(v == plate[1] for row in px for v in row)
    refs = [(dens(cell(o, r, c)), r, c) for r in range(len(g) // 8) for c in range(40)
            if cell(g, r, c) == cell(o, r, c) and plain(cell(o, r, c))]
    n = 0
    for r in range(len(g) // 8):
        for c in range(40):
            cur = cell(g, r, c)
            if cur != cell(o, r, c) and plain(cur) and refs:
                d = dens(cur)
                dd, rr, rc = min(refs, key=lambda t: (abs(t[0] - d), abs(t[1] - r) + abs(t[2] - c)))
                if abs(dd - d) <= tol:
                    for y in range(8):
                        g[r * 8 + y][c * 8:c * 8 + 8] = o[rr * 8 + y][rc * 8:rc * 8 + 8]
                    n += 1
    return n


def b_gr161():
    raw = (EXT / "B_GR161").read_bytes()
    d = decomp(raw)
    words, _, _, mo = tsk_layout(d)
    s = Screen("B_GR161", "ring", mo, 0, region=(mo, 5504), tile_limit=882)
    big_plate(s.grid, h=34, w=128)          # full size does not fit this scene's tile budget
    hanging_plate(s.grid)
    print("snapped", snap_plain(s))
    preview(s, PREV / "B_GR161.png")
    return s


def variant(name, rows, map_words, tile_limit, ox, oy, rot=0):
    """the same sign artwork panned to (ox, oy); text size matches B_GR161 for consistency.
    rot: the stored map is the screen rotated left by this many pixels (plane scroll)"""
    raw = (EXT / name).read_bytes()
    d = decomp(raw)
    _, _, _, mo = tsk_layout(d)
    s = Screen(name, "ring", mo, 0, rows=rows, region=(mo, map_words), tile_limit=tile_limit)
    view = [row[rot:] + row[:rot] for row in s.grid]
    big_plate(view, ox, oy, h=34, w=128)
    hanging_plate(view, ox, oy)
    for y, row in enumerate(view):
        s.grid[y][:] = row[-rot:] + row[:-rot] if rot else row
    print(name, "snapped", snap_plain(s))
    preview(s, PREV / f"{name}.png")
    return s


def b_gr144():
    return variant("B_GR144", 33, 1344, 882, 56, 40)


def b_gr082():
    return variant("B_GR082", 28, 1152, 882, -8, 0, rot=128)


def haikei3():
    """Prologue: the same artwork, 8 px further left (single stream, map at 0, tiles at 0x8C0)"""
    s = Screen("HAIKEI3.CNS", "cns", 0, 0x8C0)
    big_plate(s.grid, -8, 0)
    hanging_plate(s.grid, -8, 0)
    preview(s, PREV / "HAIKEI3.png")
    return s


if __name__ == "__main__":
    for fn in [globals()[a] for a in sys.argv[1:] if not a.startswith("-")] or (haikei3, b_gr161, b_gr144, b_gr082):
        s = fn()
        if "--save" in sys.argv:
            s.save()
