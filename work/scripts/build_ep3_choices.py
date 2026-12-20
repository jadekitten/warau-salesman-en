r"""
Episode 3 (Man in Disguise) in-scene choice menus -> English.

The menu text is not drawn from a font at run time: every menu is a block of pre-rendered
16x16 glyph tiles (1bpp, nibbles 0/F) stored inside the scene's B_GRxxx file. The scene script
(B_PRGxx) DMAs the block to VRAM (op 0x001E vram,words,src) and shows it as 2-tile-tall
sprites, one sprite row per option, then runs the menu (op 0x0025 id). Tile order inside a line
is column-major (top tile, bottom tile, next column...), lines follow each other, and every line
is exactly (number of Japanese glyphs x 2) tile columns wide. So each option is re-rendered in
English inside its own glyph span and the sprite layout is left alone.

Some blocks start at a 2-byte offset inside the decompressed stream (B_GR052/053/081/091),
so offsets below are byte offsets, from the DMA source addresses (src - 0x200200).
B_GR103's text is copied to main RAM ($FF8000 + offset) and pieced together by op 0x0032.

Input: work/engine/<file> when another builder (e.g. build_ep3_signs.py) already changed the
file, else work/extracted/<file>. Run this AFTER the sign/poster builders. Re-running is safe.
The first LZ stream is re-encoded to its exact original length when possible (rest kept); if the
English compresses worse it may grow into the file's trailing zero padding.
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
PREV = WORK / "ui_audit" / "ep3_choices"
FONT = r"C:\Windows\Fonts\segoeuib.ttf"

# file -> list of (byte offset, [(japanese glyph count, english), ...])
MENUS = {
    "B_GR011": [
        (219008, [(6, "Ignore it."), (12, "Does someone want something?")]),
        (221312, [(16, "Embarrassing... turn the page."), (4, "Ignore it."), (8, "Want something?")]),
    ],
    "B_GR030": [
        (168832, [(8, "Turn around?"), (6, "Ignore it."), (9, "I'll tell them off!")]),
    ],
    "B_GR051": [
        (144688, [(12, "No, that's not it."), (9, "...That's right.")]),
    ],
    "B_GR052": [
        (183298, [(16, "Slip away before Mr. C sees me."), (14, "Pick a fight with Mr. C again.")]),
        (187138, [(11, "Motherly Miss A."), (12, "Miss B, the rich-girl type.")]),
        (190082, [(14, "Sing and win some applause."), (15, "Just listen quietly to the others.")]),
        (193794, [(11, "Who cares about clothes?"), (16, "Rush home and put on flashy clothes.")]),
        (197250, [(13, "Pocket the 100 yen."), (11, "Tempting, but return it.")]),
    ],
    "B_GR053": [
        (196418, [(14, "Look away and slip off."), (12, "Be brave and help the man.")]),
        (199746, [(13, "Give up. I'm no good."), (16, "Work hard and prove them wrong.")]),
        (203458, [(9, "I'd like to direct."), (10, "I want to play the prince.")]),
        (205890, [(12, "Leave the scene at once."), (14, "Help him. Call an ambulance!")]),
        (209218, [(11, "Mostly for men, of course."), (16, "No idea which there are more of.")]),
    ],
    "B_GR070": [
        (165472, [(10, "A cabaret sounds good."), (9, "Let's get yakitori.")]),
    ],
    "B_GR072": [
        (246400, [(8, "I'll have a beer."), (10, "Whiskey sounds good.")]),
    ],
    "B_GR074": [
        (115392, [(9, "I'll tell her off!"), (11, "Is this the ladies' model?")]),
        (117952, [(8, "No way, forget it!"), (16, "Sounds fun. I'll tag along.")]),
    ],
    "B_GR075": [
        (180864, [(12, "Bring it on!"), (11, "Better make a run for it.")]),
    ],
    "B_GR076": [
        (197920, [(8, "I'll have a beer."), (8, "I want some sake."), (6, "Shochu!")]),
        (200736, [(4, "Go home."), (9, "I don't want to go yet.")]),
    ],
    "B_GR077": [
        (163680, [(9, "You wanna fight?!"), (7, "Just apologize.")]),
    ],
    "B_GR081": [
        (73792, [(9, "I'll tell him off!"), (4, "Apologize."), (5, "Ignore him.")]),
        (241428, [(8, "Well, why not."), (9, "Not today.")]),
    ],
    "B_GR091": [
        (201024, [(8, "Have to fight."), (5, "Run for it.")]),
        (239476, [(7, "Who are they?"), (13, "What's this 'Daddy' stuff?")]),
    ],
    "B_GR100": [
        (157504, [(10, "A fancy club sounds good."), (10, "Let's try a fine restaurant.")]),
    ],
    "B_GR102": [
        (250048, [(9, "Can't let them see it!"), (8, "Sure, show them.")]),
    ],
    "B_GR103": [
        (10718, [(3, "Sayaka"), (2, "Mami"), (11, "I could buy it for her."), (8, "Change the subject."),
                 (7, "Give it up.")]),
    ],
    "B_GR110": [
        (240544, [(9, "Can't let them see it!"), (8, "Sure, show them.")]),
        (242720, [(3, "Yuko"), (2, "Shino"), (12, "Be bold and ask her out."), (12, "Just drinks tonight."),
                  (8, "Offer her a drink.")]),
    ],
    "B_GR120": [
        (167200, [(8, "Better run!"), (10, "Punch him, then run!"), (8, "Talk him down!")]),
    ],
    "B_GR131": [
        (188864, [(7, "Sign for them."), (9, "Shake their hands."), (9, "Better get away.")]),
        (192064, [(9, "Hide in the right shop!"), (7, "The left shop!"), (13, "Think about which way to run.")]),
    ],
    "B_GR140": [
        (29920, [(7, "Let's go in."), (8, "Try another place.")]),
    ],
    "B_GR141": [
        (227680, [(13, "Dance just one more time."), (9, "I'm tired. Take a rest.")]),
    ],
    "B_GR150": [
        (128096, [(5, "Go home."), (8, "Might as well go.")]),
    ],
    "B_GR160": [
        (126208, [(9, "I'll sign an autograph."), (8, "Shake hands, then."), (9, "Better get away.")]),
        (129536, [(9, "I'll tell them off!"), (8, "Ignore them.")]),
    ],
    "B_GR300": [
        (130848, [(6, "Talk him down!"), (8, "Just run for it!")]),
    ],
    "B_GR320": [
        (32224, [(7, "Let's go in."), (8, "Try another place.")]),
    ],
    "B_GR321": [
        (171712, [(7, "I'll complain!"), (9, "I'd better apologize.")]),
    ],
}

# Japanese glyph count of each block, as found in the data (sanity check of the line splits)
BLOCK_GLYPHS = {
    ("B_GR053", 199746): 29,     # line 2 ends with one blank glyph
}


def render_line(text, n_glyphs):
    """English text in an (n_glyphs*16) x 16 cell, 1bpp (0/15) pixel rows."""
    w, h = n_glyphs * 16, 16
    for size in (13, 12, 11, 10, 9, 8):
        font = ImageFont.truetype(FONT, size)
        bb = font.getbbox(text)
        if bb[2] - bb[0] <= w - (1 if n_glyphs <= 3 else 3):
            break
    else:
        raise ValueError(f"too long for {n_glyphs} glyphs: {text!r}")
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    asc = font.getbbox("Hg")
    ty = (h - (asc[3] - asc[1])) // 2 - asc[1]
    d.text((2 - bb[0], ty), text, font=font, fill=255)
    px = img.load()
    return [[15 if px[x, y] >= 112 else 0 for x in range(w)] for y in range(h)]


def pack_line(grid, n_glyphs):
    """column-major 2-tile-tall 4bpp tiles"""
    out = bytearray()
    for c in range(n_glyphs * 2):
        for half in range(2):
            for y in range(8):
                row = grid[half * 8 + y]
                for x in range(0, 8, 2):
                    out.append((row[c * 8 + x] << 4) | row[c * 8 + x + 1])
    return bytes(out)


def unpack(dec, off, ncols):
    g = [[0] * (ncols * 8) for _ in range(16)]
    for c in range(ncols):
        for half in range(2):
            o = off + (c * 2 + half) * 32
            for y in range(8):
                for x in range(8):
                    b = dec[o + y * 4 + x // 2]
                    g[half * 8 + y][c * 8 + x] = (b >> 4) if x % 2 == 0 else (b & 15)
    return g


def build_file(name):
    src = ENG / name if (ENG / name).exists() else EXT / name
    raw = src.read_bytes()
    dec = bytearray(lz77_decomp(raw, True))
    before = []
    after = []
    for off, lines in MENUS[name]:
        total = sum(n for n, _ in lines)
        span = BLOCK_GLYPHS.get((name, off), total)
        if span != total:                                  # give trailing blank glyphs to the last line
            lines = lines[:-1] + [(lines[-1][0] + span - total, lines[-1][1])]
        blk_len = span * 128
        assert off + blk_len <= len(dec), (name, off)
        orig = bytes(EXT_DEC[name][off:off + blk_len])
        nibs = {b >> 4 for b in orig} | {b & 15 for b in orig}
        assert nibs <= {0, 2, 15}, (name, off, nibs)      # still the original 1bpp glyph block
        before.append(unpack(EXT_DEC[name], off, span * 2))
        p = off
        for n, txt in lines:
            dec[p:p + n * 128] = pack_line(render_line(txt, n), n)
            p += n * 128
        after.append(unpack(dec, off, span * 2))
    slot = first_stream_len(raw, True)
    try:
        out = compress_exact(bytes(dec), slot, True) + raw[slot:]
    except ValueError:
        if any(raw[slot:]):                      # something else follows the stream: cannot grow
            raise
        out = compress_exact(bytes(dec), len(raw), True)   # grow into the zero padding
    assert len(out) == len(raw)
    assert lz77_decomp(out, True)[:len(dec)] == bytes(dec)
    (ENG / name).write_bytes(out)
    print(f"{name}: {len(MENUS[name])} menu block(s) from {src.parent.name}/, stream re-encoded"
          f"{'' if out[slot:] == raw[slot:] else ' (grew into padding)'}")
    return before, after


def preview(sheets):
    rows = []
    for name, (before, after) in sheets:
        for b, a in zip(before, after):
            rows.append((name, b)); rows.append((name, a))
    W = max(len(g[0]) for _, g in rows)
    img = Image.new("RGB", (W + 8, len(rows) * 20 + 4), (24, 16, 40))
    px = img.load()
    for i, (_, g) in enumerate(rows):
        for y in range(16):
            for x in range(len(g[0])):
                v = g[y][x]
                if v:
                    px[4 + x, 2 + i * 20 + y] = (255, 255, 255) if v == 15 else (255, 80, 80)
    PREV.mkdir(parents=True, exist_ok=True)
    img.resize((img.width * 2, img.height * 2), Image.NEAREST).save(PREV / "ep3_choices_before_after.png")


EXT_DEC = {}


def main():
    ENG.mkdir(parents=True, exist_ok=True)
    sheets = []
    for name in MENUS:
        EXT_DEC[name] = lz77_decomp((EXT / name).read_bytes(), True)
        sheets.append((name, build_file(name)))
    preview(sheets)
    n = sum(len(l) for v in MENUS.values() for _, l in v)
    print(f"{n} choice lines in {sum(len(v) for v in MENUS.values())} menus, {len(MENUS)} files")


if __name__ == "__main__":
    main()
