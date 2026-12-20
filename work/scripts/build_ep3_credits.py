"""
Builds the English Episode 3 ("Man in Disguise", BAKETA) ending staff roll.

The roll is a scrolling plane, not sprites:
  * B_PRG39 (Main CPU program at $FF0000) loads B_GRT01 (lz77, first byte literal), which
    decompresses to Word RAM $200200: tiles 0-776 at offset 0 (tile k at k*32, tile 0 blank),
    then a 40 x 900 tilemap at 0x6120 holding two rolls of 450 rows: roll A (rows 0-449, used by
    three ending variants) and roll B (rows 450-899, one variant; it adds two programmers).
  * Its script DMAs the tiles to VRAM $0000-$611F with four `000c vram, words, src` ops at
    file 0x405C/0x4068/0x4074/0x4080, then streams map rows ($206320 / $20EFC0) as it scrolls.
  * Map entries use only tile index + H/V flip bits (palette 0); text colours are 14 (yellow
    headers) and 15 (white names).

English needs more unique tiles than the 776 kanji tiles, so this builder uses two VRAM gaps
that the roll never writes or shows ($6120-$665F, $A9A0-$B7FF; checked with the VDP shadow):
  op 1: $0000 <- tiles 0-776 (one DMA)      op 2: $6120 <- extra tiles A (after the map)
  op 3: $A9A0 <- extra tiles B              op 4: same as op 3 (keeps the script's shape)
The map stays at 0x6120 so the variants' map pointers are unchanged.
"""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from build_ep2_credits import render_text, Y, W
from lz77_ring import lz77_comp
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
PREV = Path(r"H:\salesman\work\credits\ep3_en")
MAP_OFF, MAP_W, MAP_H = 0x6120, 40, 900
ROLL_ROWS = 450
WRAM = 0x200200
DMA_OPS = (0x405C, 0x4068, 0x4074, 0x4080)
SLOTS = [(1, 777, 0x0000 // 32),            # (first index, end index, vram tile of first index)
         (777, 777 + 42, 0x6120 // 32),
         (0xA9A0 // 32, 0xB800 // 32, 0xA9A0 // 32)]
DOTS_COL = 18

HEAD = [
    (Y, "Original Work"), (W, "Fujiko Fujio \u24b6"),
    (Y, "Planning"), (W, "Katsuji Suenaga"),
    (Y, "Screenplay"), (W, "Katsuji Suenaga"), (W, "Kasumi Hakuryuho"),
    (Y, "Director"), (W, "Kasumi Hakuryuho"),
]
PROG_A = [(Y, "Programming"), (W, "TAKA")]
PROG_B = [(Y, "Programming"), (W, "TAKA"), (W, "Chicago"), (W, "Yasutoshi Akiyama")]
MID = [
    (Y, "Animation Director"), (W, "Artemis"),
    (Y, "Animation & Backgrounds"), (W, "Akemi Sakai"), (W, "RIU"), (W, "Kazuhaya Uehito"),
    (Y, "Music"), (W, "BA.M"), (W, "Imami PON"),
    (Y, "Sound Effects"), (W, "BA.M"),
    (Y, "Sampling"), (W, "Einosuke Nagao"),
    (Y, "Sound Director"), (W, "Akira Okuma"),
    (Y, "Sound Mixing"), (W, "Yoshikazu Miyashita"),
    (Y, "Package Design"), (W, "Rainbow PAPA"), (W, "Ayame Himezuki"), (W, "Kazuhaya Uehito"),
    (Y, "Voice Cast"),
    ("cast", "Fukuzo Moguro", "Toru Ohira"),
    ("cast", "Isobe", "Akira Shimada"),
    ("cast", "Wife", "Ikuko Tatsu"),
    ("cast", "Tanomo", "Hidekatsu Shibata"),
    ("cast", "Onibei", "Tetsuo Mizushima"),
    ("cast", "Mama", "Ai Sato"),
    ("cast", "Akina", "Teruhisa Tsuyuzaki"),
    ("cast", "Anna", "Chie Sato"),
    ("cast", "Sayaka", "Tamao Hayashi"),
    ("cast", "Mami", "Junko Asami"),
    ("cast", "Yuko", "Kyoko Irokawa"),
    ("cast", "Big Man", "Shinya Otaki"),
    ("cast", "Blond Man", "Naoki Bando"),
    ("cast", "Drag Queen B", "Toshihiko Nakajima"),
    ("cast", "Drag Queen C", "Issei Futamata"),
    (Y, "Production Manager"), (W, "Compile Co., Ltd."),
    (Y, "Recording Studio"), (W, "APU Studio"),
    (Y, "Recording Production"), (W, "Audio Planning U Co., Ltd."),
    (Y, "Producers"), (W, "Takao Suganuma"), (W, "Paruo Hakuraku"), (W, "Masamitsu Niitani"),
    (Y, "Produced by"), (W, "Compile Co., Ltd."),
    (Y, "Published by"), (W, "Sega Enterprises, Ltd."),
]
ROLLS = [HEAD + PROG_A + MID, HEAD + PROG_B + MID]


def tile_colours(dec, t):
    s = set()
    for b in dec[t * 32:t * 32 + 32]:
        s.add(b >> 4); s.add(b & 15)
    return s - {0}


def orig_lines(dec, m, r0, r1):
    """-> list of (row, colour) of each 2-row text line in rows r0..r1"""
    out = []
    r = r0
    while r < r1:
        if any(m[r * MAP_W + c] & 0x7FF for c in range(MAP_W)):
            cols = set()
            for x in (r, r + 1):
                for c in range(MAP_W):
                    if m[x * MAP_W + c] & 0x7FF:
                        cols |= tile_colours(dec, m[x * MAP_W + c] & 0x7FF)
            out.append((r - r0, 14 if 14 in cols else 15))
            r += 2
        else:
            r += 1
    return out


def flips(tile):
    """the 4 flipped variants of a 32B tile -> {flags: bytes}"""
    px = [[(tile[y * 4 + x // 2] >> 4) if x % 2 == 0 else tile[y * 4 + x // 2] & 15 for x in range(8)]
          for y in range(8)]

    def pack(p):
        return bytes((p[y][x * 2] << 4) | p[y][x * 2 + 1] for y in range(8) for x in range(4))
    h = [row[::-1] for row in px]
    return {0: pack(px), 0x800: pack(h), 0x1000: pack(px[::-1]), 0x1800: pack(h[::-1])}


def main():
    raw = (EXT / "B_GRT01").read_bytes()
    dec = bytearray(lz77_decomp(raw, True))
    m = list(struct.unpack_from(">%dH" % (MAP_W * MAP_H), dec, MAP_OFF))

    # --- render both rolls into a pixel plane, line rows taken from the original -----------
    plane = [[0] * (MAP_W * 8) for _ in range(MAP_H * 8)]

    def put(text, colour, x_px, row):
        cols, wpx = render_text(text, colour)
        for ci, col in enumerate(cols):
            for y in range(16):
                for x in range(8):
                    X = x_px + ci * 8 + x
                    if col[y][x] and 0 <= X < MAP_W * 8:
                        plane[row * 8 + y][X] = colour
        return wpx

    for ri, rows in enumerate(ROLLS):
        r0 = ri * ROLL_ROWS
        lines = orig_lines(dec, m, r0, r0 + ROLL_ROWS)
        assert len(lines) == len(rows), f"roll {ri}: {len(lines)} lines vs {len(rows)} English"
        for (row, colour), item in zip(lines, rows):
            R = r0 + row
            if item[0] == "cast":
                _, role, name = item
                cols, _ = render_text(role, W)
                put(role, W, (DOTS_COL - 1 - len(cols)) * 8, R)
                put("...", W, DOTS_COL * 8, R)
                put(name, W, (DOTS_COL + 3) * 8, R)
            else:
                c, text = item
                assert c == colour, f"roll {ri} row {row}: colour {c} vs original {colour} ({text})"
                cols, _ = render_text(text, c)
                put(text, c, (MAP_W - len(cols)) // 2 * 8, R)

    # --- slice to tiles, dedupe with flips, assign indices into the VRAM slots --------------
    lookup = {}          # tile bytes -> (index, flags)
    tiles = {}           # index -> bytes
    order = [i for (a, b, _) in SLOTS for i in range(a, b)]
    nxt = 0
    newmap = [0] * (MAP_W * MAP_H)
    for r in range(MAP_H):
        for c in range(MAP_W):
            px = [plane[r * 8 + y][c * 8:c * 8 + 8] for y in range(8)]
            if not any(any(p) for p in px):
                continue
            tb = bytes((px[y][x * 2] << 4) | px[y][x * 2 + 1] for y in range(8) for x in range(4))
            if tb not in lookup:
                assert nxt < len(order), f"out of tile slots ({len(order)})"
                idx = order[nxt]; nxt += 1
                tiles[idx] = tb
                for fl, v in flips(tb).items():
                    lookup.setdefault(v, (idx, fl))
            idx, fl = lookup[tb]
            newmap[r * MAP_W + c] = idx | fl
    print(f"unique tiles: {nxt} of {len(order)} slots")

    # --- decompressed image: tiles | map | extra A | extra B ----------------------------------
    out = bytearray(MAP_OFF + MAP_W * MAP_H * 2)
    for idx, tb in tiles.items():
        if idx < 777:
            out[idx * 32:idx * 32 + 32] = tb
    struct.pack_into(">%dH" % len(newmap), out, MAP_OFF, *newmap)
    extra_src = []
    for (a, b, vt) in SLOTS[1:]:
        used = [i for i in range(a, b) if i in tiles]
        n = (max(used) - a + 1) if used else 1
        extra_src.append((len(out), vt, n))
        for i in range(a, a + n):
            out += tiles.get(i, bytes(32))
    end = WRAM + len(out)
    assert end <= 0x220000, f"decompressed data reaches {end:X}"

    # --- B_PRG39 DMA ops --------------------------------------------------------------------
    prg = bytearray((EXT / "B_PRG39").read_bytes())
    for o in DMA_OPS:
        assert struct.unpack_from(">H", prg, o)[0] == 0x000C, hex(o)
    plan = [(0x0000, 777 * 16, WRAM)]
    for (off, vt, n) in extra_src:
        plan.append((vt * 32, n * 16, WRAM + off))
    plan.append(plan[-1])
    for o, (vram, words, src) in zip(DMA_OPS, plan):
        assert (src & 0xFE0000) == ((src + words * 2 - 1) & 0xFE0000), "DMA crosses a 128K boundary"
        struct.pack_into(">HHI", prg, o + 2, vram, words, src)
        print(f"  DMA @{o:04X}: VRAM {vram:04X} <- {src:06X}, {words // 16} tiles")

    comp = lz77_comp(bytes(out), True)
    assert lz77_decomp(comp, True) == bytes(out)
    print(f"B_GRT01: comp {len(comp)}B (stream originally {len(raw.rstrip(bytes(1)))}B, file {len(raw)}B)")
    assert len(comp) <= len(raw)
    comp += bytes(len(raw) - len(comp))
    ENG.mkdir(exist_ok=True)
    (ENG / "B_GRT01").write_bytes(comp)
    (ENG / "B_PRG39").write_bytes(bytes(prg))

    # --- preview from the new data, as the VDP would see it ------------------------------------
    vram_tile = {}
    for (vram, words, src) in plan:
        for i in range(words // 16):
            vram_tile[vram // 32 + i] = bytes(out[src - WRAM + i * 32: src - WRAM + i * 32 + 32])
    PREV.mkdir(parents=True, exist_ok=True)
    for ri in range(2):
        im = Image.new("RGB", (MAP_W * 8, ROLL_ROWS * 8))
        p = im.load()
        for r in range(ROLL_ROWS):
            for c in range(MAP_W):
                e = newmap[(ri * ROLL_ROWS + r) * MAP_W + c]
                if not e & 0x7FF:
                    continue
                tb = vram_tile[e & 0x7FF]
                for y in range(8):
                    for x in range(8):
                        xx = 7 - x if e & 0x800 else x
                        yy = 7 - y if e & 0x1000 else y
                        b = tb[yy * 4 + xx // 2]
                        v = (b >> 4) if xx % 2 == 0 else b & 15
                        if v:
                            p[c * 8 + x, r * 8 + y] = (255, 230, 0) if v == 14 else (255, 255, 255)
        im.save(PREV / f"roll_{'AB'[ri]}.png")
    print("wrote", ENG / "B_GRT01", ENG / "B_PRG39", PREV)


if __name__ == "__main__":
    main()
