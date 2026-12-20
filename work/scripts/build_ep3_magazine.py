"""
Localizes the Episode 3 magazine spread B_GR021 (ring lz77, first byte literal; tiles from 0,
40x28 map at 0x6C00; the file holds a second stream after the first, kept byte-for-byte).
  水田町古狸暗躍 / 首相退陣   -> "Mizuta-cho's Old Foxes Plot" / "PM TO QUIT"
  決意か (tilted caption box) -> "Decided?"
  渡辺対竹下 (vertical box)   -> "WATANABE" / "vs. TAKESHITA" (rotated, as magazine spines read)
Text is drawn 4x supersampled and quantized to the page's 7-step grey ramp (1 ink .. 7 paper),
then rotated to the page's slant.
"""
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from paper_maps import lz77_decomp
from cmdlz_exact import compress_exact

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\papers2")
NAME, MAP_OFF = "B_GR021", 0x6C00
SS = 4
PAPER = 7


def first_stream_len(data):
    pos = 1
    while True:
        c = data[pos]; pos += 1
        if c == 0:
            return pos
        pos += 1 if c & 0x80 else c


def decode(dec):
    ws = struct.unpack_from(">1120H", dec, MAP_OFF)
    g = [[0] * 320 for _ in range(224)]
    for i, w in enumerate(ws):
        r, c = divmod(i, 40); t = w & 0x7FF
        for y in range(8):
            sy = 7 - y if w & 0x1000 else y
            for x in range(8):
                sx = 7 - x if w & 0x800 else x
                b = dec[t * 32 + sy * 4 + sx // 2]
                g[r * 8 + y][c * 8 + x] = (b >> 4) if sx % 2 == 0 else b & 15
    return g, list(ws)


def in_poly(x, y, poly):
    inside = False
    for i in range(len(poly)):
        x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % len(poly)]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            inside = not inside
    return inside


def erase(g, poly):
    for y in range(224):
        for x in range(320):
            if in_poly(x + 0.5, y + 0.5, poly):
                g[y][x] = PAPER


def stamp(g, text, font, size, cx, cy, angle, max_w=None):
    """draw text centred at (cx, cy), rotated by angle degrees (counter-clockwise), antialiased"""
    while True:
        f = ImageFont.truetype(font, size * SS)
        b = f.getbbox(text)
        if max_w is None or (b[2] - b[0]) / SS <= max_w or size <= 6:
            break
        size -= 1
    im = Image.new("L", (b[2] - b[0] + 8 * SS, b[3] - b[1] + 8 * SS), 0)
    ImageDraw.Draw(im).text((4 * SS - b[0], 4 * SS - b[1]), text, font=f, fill=255)
    im = im.rotate(angle, resample=Image.BICUBIC, expand=True)
    im = im.resize((max(1, im.width // SS), max(1, im.height // SS)), Image.LANCZOS)
    x0, y0 = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            a = px[x, y]
            if a < 40:
                continue
            X, Y = x0 + x, y0 + y
            if 0 <= X < 320 and 0 <= Y < 224:
                level = 7 - round(a / 255 * 6)          # 255 -> 1 (ink), faint -> 6
                g[Y][X] = min(g[Y][X], level)


def draw(g):
    # headline block (two slanted lines); stay below the curved page edge (x = 70 + 3.2*(y-1))
    erase(g, [(4, 1), (66, 1), (133, 23), (138, 50), (100, 50), (100, 60), (4, 58)])
    stamp(g, "Mizuta-cho's Old Foxes Plot", r"C:\Windows\Fonts\arialbd.ttf", 12, 60, 21, -7, max_w=108)
    stamp(g, "PM TO QUIT", r"C:\Windows\Fonts\ariblk.ttf", 22, 54, 45, -7, max_w=92)
    # tilted caption box 決意か: inside of its frame only
    erase(g, [(76, 62), (117, 62), (117, 75), (77, 75)])
    stamp(g, "Decided?", r"C:\Windows\Fonts\arialbd.ttf", 10, 97, 69, -3, max_w=38)
    # leaning vertical box 渡辺対竹下 (top edge further right): parallelogram interior
    erase(g, [(255, 134), (271, 135), (263, 202), (246, 201)])
    # baseline runs down and slightly left: rotate -97 deg; glyph tops face right, so line 1 is the right one
    stamp(g, "WATANABE", r"C:\Windows\Fonts\arialbd.ttf", 9, 263, 167, -97, max_w=58)
    stamp(g, "vs. TAKESHITA", r"C:\Windows\Fonts\arialbd.ttf", 9, 254, 167, -97, max_w=58)


def changed(r, c):
    return (r <= 7 and c <= 17) or (7 <= r <= 10 and 9 <= c <= 15) or (16 <= r <= 25 and 31 <= c <= 34)


def encode(dec, g, ws):
    ntiles = MAP_OFF // 32
    pinned = {0} | {ws[i] & 0x7FF for i in range(1120) if not changed(*divmod(i, 40))}
    free = [t for t in range(1, ntiles) if t not in pinned]
    cache = {bytes(dec[t * 32:t * 32 + 32]): t for t in pinned}
    for i in range(1120):
        r, c = divmod(i, 40)
        if not changed(r, c):
            continue
        tb = bytes((g[r * 8 + y][c * 8 + x * 2] << 4) | g[r * 8 + y][c * 8 + x * 2 + 1]
                   for y in range(8) for x in range(4))
        if tb not in cache:
            assert free, f"out of tiles at row {r} col {c}"
            t = free.pop(0); dec[t * 32:t * 32 + 32] = tb; cache[tb] = t
        struct.pack_into(">H", dec, MAP_OFF + i * 2, (ws[i] & 0xE000) | cache[tb])
    for t in free:
        dec[t * 32:t * 32 + 32] = bytes(32)
    return len(free)


def main():
    raw = (EXT / NAME).read_bytes()
    dec = bytearray(lz77_decomp(raw, True))
    g, ws = decode(dec)
    draw(g)
    free = encode(dec, g, ws)
    slot = first_stream_len(raw)
    comp = compress_exact(bytes(dec), slot, init_lit1=True)
    assert lz77_decomp(comp, True) == bytes(dec)
    out = comp + raw[slot:]
    assert len(out) == len(raw)
    (ENG / NAME).write_bytes(out)
    check, _ = decode(bytearray(lz77_decomp(out, True)))
    im = Image.new("L", (320, 224)); im.putdata([v * 36 for row in check for v in row])
    OUT.mkdir(parents=True, exist_ok=True)
    im.resize((960, 672), Image.NEAREST).save(OUT / f"en_{NAME}.png")
    print(f"{NAME}: {free} tiles free, first stream re-encoded to its {slot}B slot; rest kept")


if __name__ == "__main__":
    main()
