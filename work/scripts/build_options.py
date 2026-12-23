r"""
In-game options screen (Start during an episode) -> English: Load Data / Save Data / Cursor Speed /
Back to Game, its sub-menus, message bubbles and the "BAR 魔の巣" plate behind it.

One file per episode, same layout: TN_OPT0 (Episode 1), TN_OPT1 (Episode 2), TN_OPT2 (Episode 3).
Decompressed layout (ring LZ, one stream):
  0x00000  backdrop + plank tiles; 0x167E0 40x28 backdrop map (tile base 0)
  0x0B1E0  plank labels: 2-tile-tall columns (64 bytes per column), one sprite strip per label, each
           menu stored twice (dark = idle, light = selected). See LABELS for the column of each label.
  0x18120  message bubble maps, several bubbles side by side in one sheet; see BUBBLES.
Cursor speeds come in five sets (standard, then four dialect jokes: めちゃ, すげぇ, ぶち, ばり); the game
picks one at random.
Test menu: hidden by the developers. On the main menu press Left Left Left B Left Left Left B B Up Down;
SEQ_MENU.SEQ (0x3076) checks this and sets $FFC008, which adds "Test" to this screen until power-off.
"Scene 02" on its scene-select plank reuses the first 6 columns of the selected "Scene Select" label.
Every label and bubble keeps its size and place, so no code changes.
"""
import struct, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from paper_maps import lz77_decomp
from cmdlz_exact import compress_exact
from scene_edit import Screen, first_stream_len
from build_bar_signs import glyph_mask

WORK = Path(r"H:\salesman\work")
EXT, ENG, PREV = WORK / "extracted", WORK / "engine", WORK / "ui_audit" / "options"
F = "C:\\Windows\\Fonts\\"
FILES = {"TN_OPT0.TSK": "Reliable Face", "TN_OPT1.TSK": "Costly Courage", "TN_OPT2.TSK": "Man in Disguise"}

LABEL_BASE = 0xB1E0
MAIN = [(12, "Load Data"), (12, "Save Data"), (16, "Cursor Speed"), (6, "Test"), (12, "Back to Game")]
SPEEDS = ["Very", "Crazy", "Damn", "Mighty", "Wicked"]


def label_list(title):
    """(column, width, text, selected)"""
    out, c = [], 0
    def menu(items, order=(False, True)):
        nonlocal c
        for sel in order:
            for w, t in items:
                out.append((c, w, t, sel)); c += w
    menu(MAIN)
    menu([(14, f"{title} {n}") for n in (1, 2, 3)])
    for s in SPEEDS:
        menu([(10, s + " Fast"), (4, "Fast"), (4, "Normal"), (4, "Slow"), (10, s + " Slow")])
    assert c == 520
    menu([(12, "CRT Test"), (10, "Input Test"), (14, "Sound Test"), (14, "Scene Select"), (4, "")])
    assert c == 628
    menu([(4, "Yes"), (6, "No")])
    menu([(12, "Internal RAM"), (18, "RAM Cartridge")], (True, False))
    return out


def bubbles(t):
    """(map offset, sheet width, bubble width, height, tile base, tile slots, lines)"""
    S1, S2, S3, S4 = (0x9940, 104), (0xA640, 93), (0x1CC0C, 96), (0x1D80C, 100)
    out = [(0x18120, 48, 26, 7, *S1, ["Select the", "cursor speed."]),
           (0x183C0, 48, 24, 7, *S1, ["Select the save data", "to load."]),
           (0x183F0, 48, 24, 7, *S1, ["Select the slot", "to save to."])]
    for i, m in enumerate((0x18660, 0x189C4, 0x18D28)):
        out += [(m, 62, 31, 7, *S2, [f"Load {t} {i + 1}.", "Is this OK?"]),
                (m + 62, 62, 31, 7, *S2, [f"Save to {t} {i + 1}.", "Is this OK?"])]
    out += [(0x1E48C, 80, 29, 4, *S3, ["Load complete."]),
            (0x1E4C6, 80, 29, 4, *S3, ["Save complete."]),
            (0x1E70C, 80, 23, 4, *S3, ["The data is damaged."]),
            (0x1E73A, 80, 21, 4, *S3, ["No save data."]),
            (0x1E764, 80, 21, 4, *S3, ["Unable to save."]),
            (0x1E98C, 80, 26, 7, *S4, ["Failed to write to", "Internal Backup RAM."]),
            (0x1E9C0, 80, 29, 7, *S4, ["Failed to write to", "Backup RAM Cartridge."])]
    return out


def text_mask(text, w, align=0):
    """16-row mask of text centred in w pixels, or set right (1) / left (-1); 1 px is kept free for the relief"""
    for name, size in (("segoeuib.ttf", 13), ("segoeuib.ttf", 12), ("tahoma.ttf", 10)):     # Tahoma: "Normal" in 32 px
        f = ImageFont.truetype(F + name, size)
        b = f.getbbox(text)
        if b[2] - b[0] <= (w if name == "tahoma.ttf" else w - 1):
            break
    else:
        raise ValueError(f"too wide for {w}px: {text}")
    im = Image.new("1", (w, 16), 0)
    ref = f.getbbox("Hg")
    d = ImageDraw.Draw(im); d.fontmode = "1"
    room = max(0, w - 1 - (b[2] - b[0]))
    d.text(((room // 2, room - 1, 2)[align] - b[0], (15 - (ref[3] - ref[1])) // 2 - ref[1]), text, font=f, fill=1)
    px = im.load()
    return [[bool(px[x, y]) for x in range(w)] for y in range(16)]


def label_px(text, w, sel):
    if text == "Scene Select":                        # "Scene" must sit in the first 6 columns
        m = [a + b for a, b in zip(text_mask("Scene", 48, 1), text_mask("Select", w - 48, -1))]
    else:
        m = text_mask(text, w)
    on = lambda x, y: 0 <= x < w and 0 <= y < 16 and m[y][x]
    g = [[0] * w for _ in range(16)]
    for y in range(16):
        for x in range(w):
            if on(x, y):                                            # selected: lit letters, dark edge
                g[y][x] = (7 if not on(x - 1, y) or not on(x, y - 1) else 5) if sel else 1
            elif on(x - 1, y - 1) or on(x - 1, y) and sel or on(x, y - 1) and sel:
                g[y][x] = 1 if sel else 4 + (x * 3 // w)            # idle: dark letters, lit lower edge
    return g


def put_tile(dec, o, g, x0, y0):
    for y in range(8):
        for x in range(0, 8, 2):
            dec[o + y * 4 + x // 2] = g[y0 + y][x0 + x] << 4 | g[y0 + y][x0 + x + 1]


CONS = ImageFont.truetype(F + "consolab.ttf", 13)          # as in the copy / load screens


def char_tiles(ch):
    im = Image.new("1", (8, 16), 0)
    d = ImageDraw.Draw(im); d.fontmode = "1"
    b = d.textbbox((0, 0), ch, font=CONS)
    d.text((max(0, (8 - (b[2] - b[0])) // 2) - b[0], 2), ch, font=CONS, fill=1)
    px = im.load()
    g = [[15 if px[x, y] else 1 for x in range(8)] for y in range(16)]
    buf = bytearray(64)
    put_tile(buf, 0, g, 0, 0); put_tile(buf, 32, g, 0, 8)
    return bytes(buf[:32]), bytes(buf[32:])


def do_bubbles(dec, title):
    word = lambda o: struct.unpack_from(">H", dec, o)[0]
    sets = {}
    for b in bubbles(title):
        sets.setdefault((b[4], b[5]), []).append(b)
    blank = bytes([0x11]) * 32
    for (base, slots), bs in sets.items():
        frame = set()
        for m, st, w, h, *_ in bs:
            at = lambda r, c: word(m + (r * st + c) * 2)
            assert at(0, w - 1) == at(0, 0) ^ 0x800 and at(h - 1, 0) == at(0, 0) ^ 0x1000, hex(m)
            for r in range(h):
                for c in range(w):
                    assert at(r, c) & 0x7FF < slots, (hex(m), hex(at(r, c)))
                    if r in (0, h - 1) or c in (0, w - 1):
                        frame.add(at(r, c) & 0x7FF)
        tile = lambda t: bytes(dec[base + t * 32:base + t * 32 + 32])
        cache = {tile(t): t for t in frame}
        free = [t for t in range(1, slots) if t not in frame]
        def slot(b):
            if b not in cache:
                t = free.pop(0)
                dec[base + t * 32:base + t * 32 + 32] = b
                cache[b] = t
            return cache[b]
        for m, st, w, h, _, _, lines in bs:
            for r in range(1, h - 1):
                for c in range(1, w - 1):
                    struct.pack_into(">H", dec, m + (r * st + c) * 2, slot(blank))
            for i, ln in enumerate(lines):
                assert len(ln) <= w - 2, ln
                for k, ch in enumerate(ln):
                    for half, b in enumerate(char_tiles(ch)):
                        struct.pack_into(">H", dec, m + ((1 + 3 * i + half) * st + 1 + k) * 2, slot(b))
        print(f"  bubbles @{base:05X}: {len(free)} tile slots left")


def do_pages(dec):
    """help boxes on the CRT test and input test pages, which are full 40x28 maps with their own tiles"""
    for m, base, r0, c0, w, h, lines in (
            (0x1C34C, 0x1ADEC, 22, 2, 36, 4, ["Press Start to return to the menu."]),
            (0x1BA8C, 0x1908C, 19, 6, 28, 7, ["Press Start + A to return", "to the menu."])):
        inner = {(r, c) for r in range(r0 + 1, r0 + h - 1) for c in range(c0 + 1, c0 + w - 1)}
        word = {(r, c): struct.unpack_from(">H", dec, m + (r * 40 + c) * 2)[0] for r in range(28) for c in range(40)}
        for r in range(r0 + 2, r0 + h - 1):                # one right-edge tile has part of the old full stop in it
            word[r, c0 + w - 1] = word[r0 + 1, c0 + w - 1]
            struct.pack_into(">H", dec, m + (r * 40 + c0 + w - 1) * 2, word[r, c0 + w - 1])
        pinned = {v & 0x7FF for k, v in word.items() if k not in inner}
        free = sorted({word[k] & 0x7FF for k in inner} - pinned)              # only the old text's own tiles
        cache = {bytes(dec[base + t * 32:base + t * 32 + 32]): t for t in pinned}
        want = {k: bytes([0x11]) * 32 for k in inner}
        for i, ln in enumerate(lines):
            assert len(ln) <= w - 2, ln
            for k, ch in enumerate(ln):
                want[r0 + 1 + 3 * i, c0 + 1 + k], want[r0 + 2 + 3 * i, c0 + 1 + k] = char_tiles(ch)
        for (r, c), b in sorted(want.items()):
            if b not in cache:
                cache[b] = t = free.pop(0)
                dec[base + t * 32:base + t * 32 + 32] = b
            struct.pack_into(">H", dec, m + (r * 40 + c) * 2, cache[b])


def sign(name):
    """the wall plate: repaint its dithered face (nibbles 8/9, darker to the right) and engrave MA NO SU"""
    s = Screen(name, "ring", 0x167E0, 0, tile_limit=850)   # the plank maps after it use their own tile base
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    X0, X1, Y0, Y1 = 93, 160, 25, 55
    for y in range(Y0, Y1):
        for x in range(X0, X1):
            if y >= 52 and x >= 157 or y == 54 and x < 96:            # plate's inner corner cuts
                continue
            s.grid[y][x] = 9 if (x - 90) / 46 * 16 > bayer[y % 4][x % 4] else 8
    m = glyph_mask("MA NO SU", F + "segoeuib.ttf", 17, 60, 0, 0)
    on = lambda x, y: 0 <= y < len(m) and 0 <= x < len(m[0]) and m[y][x]
    for y in range(-1, len(m) + 1):
        for x in range(-1, len(m[0]) + 1):
            if on(x, y):
                s.grid[31 + y][95 + x] = 7
            elif on(x, y + 1) or on(x - 1, y) or on(x - 1, y + 1):
                s.grid[31 + y][95 + x] = 1
    s.save(" plate")


def build(name):
    title = FILES[name]
    sign(name)                                              # reads the original, writes ENG
    raw = (ENG / name).read_bytes()
    dec = bytearray(lz77_decomp(raw, True))
    for c, w, t, sel in label_list(title):
        g = label_px(t, w * 8, sel)
        for k in range(w):
            for half in (0, 1):
                put_tile(dec, LABEL_BASE + (c + k) * 64 + half * 32, g, k * 8, half * 8)
    do_bubbles(dec, title)
    do_pages(dec)
    slot = first_stream_len(raw, True)
    out = compress_exact(bytes(dec), slot, True) + raw[slot:]
    assert len(out) == len(raw) and lz77_decomp(out, True) == bytes(dec)
    (ENG / name).write_bytes(out)
    return f"{name}: {title}, stream {slot}B re-encoded exactly"


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(build, FILES):
            print(r)
