"""
Localizes the three Episode 2 newspaper pages that build_ep2_newspapers.py did not cover:
  YS_S0401.CNS (SEQ_YS10)  暴漢犯捕まる!! / 若いイラストレーター、余罪を追及 / 熊井勇
  YS_S0502.CNS (SEQ_YS20)  タッグマッチの暴行犯!! / 若いイラストレーターと中年男 / 熊井勇, 喪黒福造
                           (stored as two column strips: 24 + 16 columns)
  YS_S1102.CNS (SEQ_YS50)  ヒッタクリにストライク!! ... (same story and layout as YS_KIJI8; same English)
Single 40x28 screens, map first, tiles at 0x8C0, cmd-lz (lz77 init_lit1=False).
The tiny body-text columns are left as newsprint texture.
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from paper_maps import lz77_decomp, decode, encode
from cmdlz_exact import compress_exact

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\papers2")
IMPACT = r"C:\Windows\Fonts\impact.ttf"
ARIALBD = r"C:\Windows\Fonts\arialbd.ttf"


def fit_font(path, text, max_w, size):
    while size > 8:
        f = ImageFont.truetype(path, size)
        b = f.getbbox(text)
        if b[2] - b[0] <= max_w:
            return f
        size -= 1
    return ImageFont.truetype(path, size)


def box(grid, x0, y0, x1, y1, text, font_path, size, fg, bg, fill=True):
    if fill:
        for y in range(y0, y1):
            for x in range(x0, x1):
                grid[y][x] = bg
    if not text:
        return
    w, h = x1 - x0, y1 - y0
    f = fit_font(font_path, text, w - 4, size)
    im = Image.new("1", (w, h), 0)
    dr = ImageDraw.Draw(im)
    b = dr.textbbox((0, 0), text, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    # vertical position: of the placements that fit, touch the fewest 8px tile rows, then stay centred
    centre = (h - th) // 2
    ty = min(range(0, max(1, h - th + 1)),
             key=lambda t: (((y0 + t) % 8 + th + 7) // 8, abs(t - centre)))
    dr.text(((w - tw) // 2 - b[0], ty - b[1]), text, fill=1, font=f)
    px = im.load()
    for y in range(h):
        for x in range(w):
            if px[x, y]:
                grid[y0 + y][x0 + x] = fg


def first_stream_len(data):
    pos = 0
    while True:
        cmd = data[pos]; pos += 1
        if cmd == 0:
            return pos
        pos += 1 if cmd & 0x80 else cmd


def build(name, strips, draw, changed):
    raw = (EXT / name).read_bytes()
    dec = bytearray(lz77_decomp(raw, False))
    grid = decode(dec, strips)
    draw(grid)
    free = encode(dec, grid, strips, changed)
    # the file holds several streams back to back: re-encode only the first, to its exact length
    slot = first_stream_len(raw)
    comp = compress_exact(bytes(dec), slot)
    assert lz77_decomp(comp, False) == bytes(dec)
    out = comp + raw[slot:]
    assert len(out) == len(raw)
    print(f"{name}: {free} tiles free, first stream re-encoded to its {slot}B slot; rest kept")
    (ENG / name).write_bytes(out)
    check = decode(bytearray(lz77_decomp((ENG / name).read_bytes(), False)), strips)
    im = Image.new("L", (320, 224))
    im.putdata([v * 36 for row in check for v in row])
    im.resize((640, 448), Image.NEAREST).save(OUT / f"en_{name[:-4]}.png")


PAPER, INK, BAR = 7, 1, 6


def p0401(g):
    box(g, 28, 9, 297, 40, "THUG ARRESTED!!", IMPACT, 28, INK, BAR)
    box(g, 8, 46, 312, 65, "Young Illustrator Probed for Other Crimes", ARIALBD, 15, INK, PAPER)
    box(g, 232, 176, 304, 192, "Isamu Kumai", ARIALBD, 12, INK, PAPER)


def p0502(g):
    box(g, 28, 9, 297, 40, "TAG-TEAM ASSAILANTS!!", IMPACT, 28, INK, BAR)
    box(g, 8, 46, 312, 65, "Young Illustrator & Middle-Aged Man", ARIALBD, 14, INK, PAPER)
    box(g, 158, 176, 222, 192, "Isamu Kumai", ARIALBD, 10, INK, PAPER)
    box(g, 228, 176, 304, 192, "Fukuzo Moguro", ARIALBD, 10, INK, PAPER)


def p1102(g):
    box(g, 8, 8, 305, 48, "STRIKE OUT ON THIEF!!", IMPACT, 30, 7, 3)
    box(g, 136, 58, 306, 79, '"I just threw it!"', ARIALBD, 16, INK, PAPER)
    box(g, 136, 79, 306, 100, "Young Ace's Big Catch", ARIALBD, 16, INK, PAPER)
    box(g, 60, 56, 114, 224, "", ARIALBD, 13, INK, PAPER)
    for k, word in enumerate(("Unlucky", "Artist", "Caught", "in the", "Middle!")):
        box(g, 60, 60 + k * 26, 114, 86 + k * 26, word, ARIALBD, 13, INK, PAPER, fill=False)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    build("YS_S0401.CNS", (40,), p0401, lambda r, c: r < 9 or (22 <= r <= 23 and c >= 28))
    build("YS_S0502.CNS", (24, 16), p0502, lambda r, c: r < 9 or (22 <= r <= 23 and c >= 19))
    build("YS_S1102.CNS", (40,), p1102, lambda r, c: r < 13 or 7 <= c <= 14)
