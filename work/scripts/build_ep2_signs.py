"""
Episode 2 background signs (.CNS, map at 0, tiles at 0x8C0; first stream re-encoded exactly).
  YS_S1101.CNS  hospital: four tilted plates 町 中 外 科 -> HO SP IT AL ("HOSPITAL")
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from scene_edit import Screen
from build_bar_signs import in_poly

PREV = Path(r"H:\salesman\work\ui_audit\signs")
ARIALBD = r"C:\Windows\Fonts\arialbd.ttf"


def inset(poly, k):
    cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, y in poly:
        dx, dy = cx - x, cy - y
        d = (dx * dx + dy * dy) ** .5
        out.append((x + dx / d * k, y + dy / d * k))
    return out


def text_mask(text, size, angle, font=ARIALBD):
    SS = 4
    f = ImageFont.truetype(font, size * SS)
    b = f.getbbox(text)
    im = Image.new("L", (b[2] - b[0] + 8 * SS, b[3] - b[1] + 8 * SS), 0)
    ImageDraw.Draw(im).text((4 * SS - b[0], 4 * SS - b[1]), text, font=f, fill=255)
    im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    im = im.resize((im.width // SS, im.height // SS), Image.LANCZOS)
    px = im.load()
    return [[px[x, y] for x in range(im.width)] for y in range(im.height)]


def put(g, mask, cx, cy, core, edge=None, clip=None):
    h, w = len(mask), len(mask[0])
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    for y in range(h):
        for x in range(w):
            a = mask[y][x]; X, Y = x0 + x, y0 + y
            if clip and not in_poly(X + .5, Y + .5, clip):
                continue
            if a > 140:
                g[Y][X] = core
            elif a > 60 and edge is not None:
                g[Y][X] = edge


def preview(s, name):
    im = Image.new("L", (320, 224)); im.putdata([min(255, v * 17) for row in s.grid for v in row])
    PREV.mkdir(parents=True, exist_ok=True)
    im.resize((960, 672), Image.NEAREST).save(PREV / f"{name}.png")


def ys_s1101():
    s = Screen("YS_S1101.CNS", "cns", 0, 0x8C0, tile_limit=543)
    plates = [
        ([(130, 82), (156, 77), (160, 99), (134, 104)], "HO"),
        ([(163, 73), (190, 68), (193, 93), (166, 98)], "SP"),
        ([(199, 64), (229, 58), (233, 86), (203, 92)], "IT"),
        ([(244, 54), (279, 47), (283, 77), (248, 84)], "AL"),
    ]
    for poly, txt in plates:
        inner = inset(poly, 4)
        for y in range(224):
            for x in range(320):
                if in_poly(x + .5, y + .5, inner):
                    s.grid[y][x] = 0xC
        cx = sum(p[0] for p in poly) / 4; cy = sum(p[1] for p in poly) / 4
        put(s.grid, text_mask(txt, 12, 10), cx, cy, 1, 0xE, clip=inner)
    preview(s, "YS_S1101")
    return s


def paper_box(s, ox):
    """copy-paper box: B5 / コピー用紙 -> B5 / PAPER (box face as in YS_S0524, shifted by ox)"""
    from build_ep1_signs import word
    g = s.grid
    for y in range(213, 220):
        for x in range(264 + ox, 298 + ox):
            g[y][x] = 5 if y <= 217 else 6
    for x in range(285 + ox, 298 + ox):
        g[220][x] = 6                         # foot of 紙
    word(g, "PAPER", 281 + ox, 213, 0xF)
    preview(s, s.name[:-4])
    return s


def ys_s0524():
    return paper_box(Screen("YS_S0524.CNS", "cns", 0, 0x8C0, tile_limit=496), 0)


def ys_s0901():
    # map region is 2690 words (several maps), tiles follow it at byte 5380
    return paper_box(Screen("YS_S0901.CNS", "cns", 0, 5380, region=(0, 2690), tile_limit=496), -8)


if __name__ == "__main__":
    for fn in [globals()[a] for a in sys.argv[1:] if not a.startswith('-')] or (ys_s1101, ys_s0524, ys_s0901):
        s = fn()
        if "--save" in sys.argv:
            s.save()
