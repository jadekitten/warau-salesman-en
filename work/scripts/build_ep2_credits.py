"""
Builds the English Episode 2 (Costly Courage) ending staff roll.

The roll lives in SEQ_YSOP.SEQ (bytecode, loaded at $FF5400) from $FF7580 on:
  * op a2 (L src, L VDP cmd, W words) / op 47 (L src, L VDP cmd, W tiles-1) stream slices of the
    decompressed YS_MOJI.CNS atlas ($230000 in Word RAM) into sprite VRAM tiles $400-$5FF;
  * op c1 (W kind, W x, W y, L def, L mover, ...) spawns a credit sprite object below the screen;
    a def is  W count-1, L ptr, then count pieces of (W y, W size, W attr|tile, W x).
The atlas is a 16px-tall "ribbon": sprite tiles are column-major, 2 tiles per 8px column.

This builder keeps every DMA op at its original position, VRAM destination and timing (so tile
lifetimes are exactly the original ones), and only changes:
  * the atlas contents (English rendered with Arial Bold 12, 1-bit, yellow=14 / white=15),
  * each DMA's source offset and length,
  * the sprite definitions (rewritten into the unused $FF padding at file 0x3768) and the
    c1 spawn x / def pointers.
Each spawn may only use VRAM tiles of the DMA group it originally drew from, except the shared
"..." of the cast list, which stays in the 4 tiles the original loads to $400 for that purpose.
"""
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from build_prologue_cards import decomp_lz
from build_bram_screen import comp_lz
from sim_ys_credits import sim
from decode_ys_credits import parse_def

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
PREV = Path(r"H:\salesman\work\credits\ep2_en")
BASE = 0xFF5400
ATLAS_SRC = 0x230000
DEF_AREA = (0x3768, 0x4680)
FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 12)
Y, W = 14, 15  # palette indices: yellow header, white name

# Rows: (y offset, colour, text). Cast lines: ("cast", role, name).
CREDITS = {
    0x305C: [(0, Y, "Original Work"), (32, W, "Fujiko Fujio \u24b6")],
    0x3082: [(0, Y, "Planning"), (32, W, "Katsuji Suenaga")],
    0x30A0: [(0, Y, "Screenplay"), (32, W, "Uemizo"), (64, W, "Kasumi Hakuryuho")],
    0x30D6: [(0, Y, "Director"), (32, W, "Kasumi Hakuryuho")],
    0x30FC: [(0, Y, "Programming"), (32, W, "Yasutoshi Akiyama")],
    0x312A: [(0, Y, "Animation Director"), (32, W, "Artemis")],
    0x3158: [(0, Y, "Key & In-Between Animation"), (32, W, "Akemi Sakai")],
    0x3186: [(0, Y, "Backgrounds"), (32, W, "Akemi Sakai"), (64, W, "Video LV21")],
    0x31C4: [(0, Y, "Music"), (32, W, "BA.M"), (64, W, "Imami PON")],
    0x31FA: [(0, Y, "Sound Effects"), (32, W, "BA.M")],
    0x3220: [(0, Y, "Sampling"), (32, W, "Einosuke Nagao")],
    0x3256: [(0, Y, "Sound Director"), (32, W, "Akira Okuma")],
    0x327C: [(0, Y, "Sound Mixing"), (32, W, "Yoshikazu Miyashita")],
    0x329A: [(0, Y, "Package Design"), (32, W, "Rainbow PAPA"), (64, W, "Ayame Himezuki"), (96, W, "Kazuhaya Uehito")],
    0x3308: [(0, Y, "Voice Cast")],
    0x331E: [("cast", "Fukuzo Moguro", "Toru Ohira")],
    0x334C: [("cast", "Kumai", "Teruhisa Tsuyuzaki")],
    0x3372: [("cast", "Editor-in-Chief", "Tetsuo Mizushima")],
    0x33A0: [("cast", "Daughter", "Chie Sato")],
    0x33C6: [("cast", "Mother", "Ikuko Tatsu")],
    0x33F4: [("cast", "Groper", "Shinya Otaki")],
    0x341A: [("cast", "Police Officer", "Naoki Bando")],
    0x3440: [("cast", "Thief", "Toshihiko Nakajima")],
    0x3466: [("cast", "Hospital Director", "Hidekatsu Shibata")],
    0x348C: [("cast", "Man", "Akira Shimada")],
    0x34B2: [("cast", "Older Woman", "Ai Sato")],
    0x34E8: [("cast", "Woman", "Tamao Hayashi")],
    0x350E: [("cast", "Woman", "Kyoko Irokawa")],
    0x3534: [("cast", "Woman", "Junko Asami")],
    0x355A: [(0, Y, "Production Manager"), (32, W, "Compile Co., Ltd.")],
    0x3590: [(0, Y, "Recording Studio"), (32, W, "APU Studio")],
    0x35CE: [(0, Y, "Recording Production"), (32, W, "Audio Planning U Co., Ltd.")],
    0x362C: [(0, Y, "Producers"), (32, W, "Takao Suganuma"), (64, W, "Paruo Hakuraku"), (96, W, "Masamitsu Niitani")],
    0x3692: [(0, Y, "Produced by"), (32, W, "Compile Co., Ltd.")],
    0x36C0: [(0, Y, "Published by"), (32, W, "Sega Enterprises, Ltd.")],
}
DOTS_X = 148          # screen x of the shared "..." in cast lines (original: 144)
CAST_GAP = 6


def render_text(text: str, colour: int):
    """-> list of 8px columns, each a list of 16 rows of 8 pixel values."""
    w = int(FONT.getlength(text)) + 4
    im = Image.new("1", (w, 16), 0)
    d = ImageDraw.Draw(im)
    if "\u24b6" in text:  # circled A (not in Arial): draw it by hand
        head = text.replace("\u24b6", "").rstrip()
        d.text((0, 1), head, fill=1, font=FONT)
        x0 = int(FONT.getlength(head + " "))
        d.ellipse((x0, 2, x0 + 12, 14), outline=1)
        sf = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 9)
        d.text((x0 + 3, 3), "A", fill=1, font=sf)
        w = x0 + 14
    else:
        d.text((0, 1), text, fill=1, font=FONT)
    px = im.load()
    xs = [x for x in range(im.width) for y in range(16) if px[x, y]]
    right = max(xs) + 1
    ncol = (right + 7) // 8
    cols = [[[colour if (c * 8 + x < im.width and px[c * 8 + x, y]) else 0 for x in range(8)] for y in range(16)]
            for c in range(ncol)]
    return cols, right


def col_tiles(col):
    """one 8x16 column -> 2 tiles (top, bottom) of 32 bytes"""
    out = []
    for half in (0, 8):
        b = bytearray(32)
        for y in range(8):
            row = col[half + y]
            for x in range(4):
                b[y * 4 + x] = (row[x * 2] << 4) | row[x * 2 + 1]
        out.append(bytes(b))
    return out


def main():
    seq = bytearray((EXT / "SEQ_YSOP.SEQ").read_bytes())
    orig_atlas = decomp_lz((EXT / "YS_MOJI.CNS").read_bytes())
    events = sim(bytes(seq))

    # --- group DMA clusters with the spawns that follow them -----------------------------
    groups = []
    for e in events:
        if e["kind"] == "dma":
            if not groups or groups[-1]["spawns"]:
                groups.append(dict(dmas=[], spawns=[]))
            groups[-1]["dmas"].append(e)
        else:
            groups[-1]["spawns"].append(e)
    for g in groups:
        v = g["dmas"][0]["vram"]
        for dm in g["dmas"]:
            assert dm["vram"] == v, "group DMA ranges must be contiguous"
            v += dm["n"]
        g["v0"], g["vend"] = g["dmas"][0]["vram"], v

    # --- allocate tiles --------------------------------------------------------------------
    atlas = bytearray()
    new_defs = {}
    dots_tile = None
    for gi, g in enumerate(groups):
        tiles = []                     # tiles of this group, in VRAM order from v0
        cache = {}

        def alloc(text, colour):
            key = (text, colour)
            if key not in cache:
                cols, wpx = render_text(text, colour)
                t = g["v0"] + len(tiles)
                for c in cols:
                    tiles.extend(col_tiles(c))
                cache[key] = (t, len(cols), wpx)
            return cache[key]

        if any(CREDITS[s["def_off"]][0][0] == "cast" for s in g["spawns"]) and dots_tile is None:
            # the original loads "..." into $400-$403 for the whole cast list; keep that slot
            assert g["v0"] == 0x400
            dots_tile = alloc("...", W)
            assert dots_tile[1] <= 2
            while len(tiles) < 4:
                tiles.append(bytes(32))
        for s in g["spawns"]:
            pieces = []

            def place(tile, ncol, x, y):
                c = 0
                while c < ncol:
                    w = min(4, ncol - c)
                    pieces.append((y, ((w - 1) << 10) | 0x100, 0xC000 | (tile + c * 2), x + c * 8))
                    c += w

            for row in CREDITS[s["def_off"]]:
                if row[0] == "cast":
                    _, role, name = row
                    t, n, wpx = alloc(role, W)
                    place(t, n, DOTS_X - CAST_GAP - wpx, 0)
                    place(dots_tile[0], dots_tile[1], DOTS_X, 0)
                    t, n, wpx = alloc(name, W)
                    place(t, n, DOTS_X + 16 + CAST_GAP, 0)
                else:
                    y, colour, text = row
                    t, n, wpx = alloc(text, colour)
                    place(t, n, 160 - wpx // 2, y)
            new_defs[s["def_off"]] = pieces
        used = len(tiles)
        cap = g["vend"] - g["v0"]
        print(f"group {gi:2d} vram {g['v0']:03X}-{g['vend']-1:03X}: {used:3d}/{cap} tiles, defs "
              + " ".join(f"{s['def_off']:04X}" for s in g["spawns"]))
        assert used <= cap, f"group {gi} over capacity"
        # spread the group's tiles back over its original DMA ops
        start = len(atlas) // 32
        atlas += b"".join(tiles)
        off = 0
        for dm in g["dmas"]:
            n = max(1, min(dm["n"], used - off))
            if used - off <= 0:  # nothing left for this op: give it one blank tile
                atlas += bytes(32)
                src_tile = len(atlas) // 32 - 1
            else:
                src_tile = start + off
            off += dm["n"]
            src = ATLAS_SRC + src_tile * 32
            op = struct.unpack_from(">H", seq, dm["pc"])[0]
            struct.pack_into(">I", seq, dm["pc"] + 2, src)
            if op == 0xA2:
                struct.pack_into(">H", seq, dm["pc"] + 10, n * 16)
            else:
                struct.pack_into(">H", seq, dm["pc"] + 10, n - 1)
    assert len(atlas) <= len(orig_atlas), f"atlas {len(atlas)} > {len(orig_atlas)}"
    # no padding: the LZ stream ends at a 0x00 byte, the game never reads past the used tiles

    # --- write sprite definitions into the free padding and repoint spawns -----------------
    p = DEF_AREA[0]
    def_addr = {}
    for off in sorted(new_defs):
        pcs = new_defs[off]
        def_addr[off] = p
        struct.pack_into(">HI", seq, p, len(pcs) - 1, BASE + p + 6)
        for i, (y, size, attr, x) in enumerate(pcs):
            struct.pack_into(">hHHh", seq, p + 6 + i * 8, y, size, attr, x)
        p += 6 + 8 * len(pcs)
    assert p <= DEF_AREA[1], "definition area overflow"
    for e in events:
        if e["kind"] == "spawn":
            struct.pack_into(">H", seq, e["pc"] + 4, 0x80)                     # spawn x -> screen 0
            struct.pack_into(">I", seq, e["pc"] + 8, BASE + def_addr[e["def_off"]])
    print(f"defs: {len(new_defs)} using {p - DEF_AREA[0]} of {DEF_AREA[1] - DEF_AREA[0]} bytes, "
          f"pieces={sum(len(v) for v in new_defs.values())}")

    # --- compress and write ----------------------------------------------------------------
    orig_c = (EXT / "YS_MOJI.CNS").read_bytes()
    comp = comp_lz(bytes(atlas))
    print(f"YS_MOJI.CNS: comp {len(comp)}B vs original {len(orig_c)}B (margin {len(orig_c) - len(comp):+d})")
    assert len(comp) <= len(orig_c), "compressed atlas does not fit"
    comp += bytes(len(orig_c) - len(comp))
    assert decomp_lz(comp) == bytes(atlas)
    ENG.mkdir(exist_ok=True)
    (ENG / "YS_MOJI.CNS").write_bytes(comp)
    assert len(seq) == len((EXT / "SEQ_YSOP.SEQ").read_bytes())
    (ENG / "SEQ_YSOP.SEQ").write_bytes(bytes(seq))

    # --- preview: re-simulate the patched script and draw every spawn ------------------------
    PREV.mkdir(parents=True, exist_ok=True)
    ev2 = sim(bytes(seq))
    shots = []
    for e in ev2:
        if e["kind"] != "spawn":
            continue
        d = parse_def(bytes(seq), e["def_off"])
        H = max(pc["y"] for pc in d["pieces"]) + 16
        im = Image.new("RGB", (320, H), (0, 0, 40))
        px = im.load()
        for pc in d["pieces"]:
            w = ((pc["size"] >> 10) & 3) + 1
            for cx in range(w):
                for cy in range(2):
                    at = e["vram"][(pc["attr"] & 0x7FF) + cx * 2 + cy]
                    tb = atlas[at * 32:(at + 1) * 32]
                    for yy in range(8):
                        for xx in range(8):
                            b = tb[yy * 4 + xx // 2]
                            v = (b >> 4) if xx % 2 == 0 else b & 15
                            X = e["x"] - 0x80 + pc["x"] + cx * 8 + xx
                            if v and 0 <= X < 320:
                                px[X, pc["y"] + cy * 8 + yy] = (255, 230, 0) if v == 14 else (255, 255, 255)
        shots.append(im)
    sheet = Image.new("RGB", (320, sum(i.height + 6 for i in shots)))
    yy = 0
    for im in shots:
        sheet.paste(im, (0, yy)); yy += im.height + 6
    sheet.save(PREV / "preview_all.png")
    print("wrote", ENG / "YS_MOJI.CNS", ENG / "SEQ_YSOP.SEQ", PREV / "preview_all.png")


if __name__ == "__main__":
    main()
