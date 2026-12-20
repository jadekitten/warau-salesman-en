r"""
Episode 1 (Reliable Face) in-scene choice menus -> English.

As in Episode 3 (build_ep3_choices.py), each menu is a pre-rendered 1bpp text block inside the
scene file (TN_SCxx.TSK), stored as 2-tile-tall columns (top tile, bottom tile, next column...).
Unlike Episode 3 the Japanese is set in a proportional font, so options are not a whole number of
glyphs wide. Each option still starts on a tile-column boundary (its sprite's first column); the
start columns below were read from the data: the column where ink resumes after the option's
closing 。/！ (a glyph may bleed 1 px into the previous column). TN_SC05/06/08/081/10/11 were
checked against the sprite table in MAME (TN_SC05's first option has no 。, so its third option
starts at column 40). The layout itself lives in the
Episode 1 engine and is left alone, so every English option is kept inside the pixel extent of its
Japanese text: it can never spill into the next option's sprite or past a sprite that ends early.

Input: work/engine/<file> if another builder changed it first, else work/extracted/<file>.
The first LZ stream is re-encoded to its exact original length (rest of the file kept).
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from paper_maps import lz77_decomp
from cmdlz_exact import compress_exact
from scene_edit import first_stream_len

WORK = Path(r"H:\salesman\work")
EXT = WORK / "extracted"
ENG = WORK / "engine"
PREV = WORK / "ui_audit" / "ep1_scene_choices"
FONT = r"C:\Windows\Fonts\segoeuib.ttf"

# file: (byte offset of the block, number of tiles, [(start column, english), ...])
MENUS = {
    "TN_SC031.TSK": (31568, 258, [
        (0, "One more drink."), (19, "I can't drink any more."), (38, "Straight is fine."),
        (55, "With water next time."), (75, "Tomato juice, please."),
        (99, "Gotta keep drinking."), (114, "Head home."),
    ]),
    "TN_SC05.TSK": (113888, 120, [
        (0, "It's nothing."), (20, "Ignore her."), (40, "Junko drank too much~"),
    ]),
    "TN_SC06.TSK": (102584, 124, [
        (0, "Not something to share."), (23, "Tell her all my troubles."), (46, "I feel like singing."),
    ]),
    "TN_SC08.TSK": (48288, 136, [
        (0, "Just pretend I understand."), (26, "This story again..."), (46, "Ooh, Junko's sooo happy!"),
    ]),
    "TN_SC081.TSK": (97696, 92, [
        (0, "I'll hang on to it for now."), (25, "Don't need this card."),
    ]),
    "TN_SC09.TSK": (103564, 60, [
        (0, "I'll meet him."), (13, "No need to meet him."),
    ]),
    "TN_SC10.TSK": (24352, 92, [
        (0, "Pretend I understand."), (21, "I'm busy. Send him away."),
    ]),
    "TN_SC11.TSK": (109256, 162, [
        (0, "I'll hear him out."), (15, "At a time like this!"), (33, "Listen a little longer."),
        (58, "Can't. Someone's waiting."),
    ]),
    "TN_SC111.TSK": (2976, 281, [
        (0, "I'll have to do it myself."), (21, "Get someone else on the car."),
        (44, "Can't someone fix the copier?"), (75, "Go to the accident."),
        (92, "I must see Mr. Makiuri."), (115, "I have to fix the copier."),
    ]),
    "TN_SC12.TSK": (13152, 111, [
        (0, "I'll apologize."), (15, "Better take a hard line."),
    ]),
}


def decomp(raw):
    a, b = lz77_decomp(raw, True), lz77_decomp(raw, False)
    return (True, a) if len(a) >= len(b) else (False, b)


def get_grid(dec, off, ncols):
    g = [[0] * (ncols * 8) for _ in range(16)]
    for c in range(ncols):
        for h in range(2):
            o = off + (c * 2 + h) * 32
            for y in range(8):
                for x in range(8):
                    b = dec[o + y * 4 + x // 2]
                    g[h * 8 + y][c * 8 + x] = (b >> 4) if x % 2 == 0 else (b & 15)
    return g


def put_grid(dec, off, g, c0, c1):
    for c in range(c0, c1):
        for h in range(2):
            o = off + (c * 2 + h) * 32
            for y in range(8):
                for x in range(0, 8, 2):
                    dec[o + y * 4 + x // 2] = (g[h * 8 + y][c * 8 + x] << 4) | g[h * 8 + y][c * 8 + x + 1]


def text_mask(text, max_w):
    for size in (13, 12, 11, 10, 9):
        font = ImageFont.truetype(FONT, size)
        bb = font.getbbox(text)
        if bb[2] - bb[0] <= max_w:
            break
    else:
        raise ValueError(f"too long for {max_w}px: {text!r}")
    img = Image.new("L", (max_w + 4, 16), 0)
    asc = font.getbbox("Hg")
    ImageDraw.Draw(img).text((1 - bb[0], (16 - (asc[3] - asc[1])) // 2 - asc[1]), text, font=font, fill=255)
    px = img.load()
    return [[15 if px[x, y] >= 112 else 0 for x in range(img.width)] for y in range(16)]


def build_file(name):
    off, ntiles, lines = MENUS[name]
    ncols = ntiles // 2
    src = ENG / name if (ENG / name).exists() else EXT / name
    raw = src.read_bytes()
    il1, dec = decomp(raw)
    dec = bytearray(dec)
    g0 = get_grid(lz77_decomp((EXT / name).read_bytes(), il1), off, ncols)
    assert all(v in (0, 2, 15) for row in g0 for v in row), name      # original 1bpp text block
    ink_cols = [x for x in range(ncols * 8) if any(g0[y][x] for y in range(16))]
    end_col = ink_cols[-1] // 8 + 1
    g = [row[:] for row in g0]
    starts = [s for s, _ in lines] + [end_col]
    for (s, txt), e in zip(lines, starts[1:]):
        xs = [x for x in ink_cols if s * 8 <= x < e * 8]
        width = xs[-1] - s * 8 + 1                          # pixel extent of the Japanese option
        m = text_mask(txt, width - 1)
        for y in range(16):
            for x in range(s * 8, e * 8):
                k = x - s * 8
                g[y][x] = m[y][k] if k < len(m[0]) and k < width else 0
    put_grid(dec, off, g, 0, end_col)
    slot = first_stream_len(raw, il1)
    out = compress_exact(bytes(dec), slot, il1) + raw[slot:]
    assert len(out) == len(raw) and lz77_decomp(out, il1)[:len(dec)] == bytes(dec)
    (ENG / name).write_bytes(out)
    print(f"{name}: {len(lines)} options, from {src.parent.name}/, stream {slot}B re-encoded exactly")
    return g0, g, end_col


def main():
    ENG.mkdir(parents=True, exist_ok=True)
    PREV.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in MENUS:
        b, a, e = build_file(name)
        rows += [[r[:e * 8] for r in b], [r[:e * 8] for r in a]]
    W = max(len(r[0]) for r in rows)
    img = Image.new("RGB", (W + 8, len(rows) * 20 + 4), (24, 16, 40))
    px = img.load()
    for i, gr in enumerate(rows):
        for y in range(16):
            for x in range(len(gr[0])):
                if gr[y][x]:
                    px[4 + x, 2 + i * 20 + y] = (255, 255, 255)
    img.resize((img.width * 2, img.height * 2), Image.NEAREST).save(PREV / "ep1_scene_choices_before_after.png")
    print(f"{sum(len(v[2]) for v in MENUS.values())} options in {len(MENUS)} menus")


if __name__ == "__main__":
    main()
