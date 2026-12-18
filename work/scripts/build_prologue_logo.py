r"""
Localizes the end-of-Prologue Title Logo Card (WS_TITLE.CNS):
  WS_TITLE.CNS consists of 2 back-to-back Compile LZ77 (init_lit1=False) streams:
    - Stream 0 (c0, 7,168B = 0x1C00): animated Japanese logo sprite tiles -> cleared to transparent
    - Stream 1 (c1, 62,472B = 0xF408):
        * 0x0000..0x018F (25x8 map, 200x64px): "せぇるすまん" -> "THE LAUGHING" (red) / "SALESMAN" (white)
        * 0x0190..0x0207 (20x3 map, 160x24px): "藤子不二雄Ⓐの" -> "FUJIKO FUJIO Ⓐ'S" (white)
        * 0x0208..0x1C07 (208 tiles): shared tile pool for both maps
        * 0x1C08..0x5C07 (512 tiles): animated red grinning mouth -> PRESERVED 100% INTACT!
        * 0x5C08..0x8C07 (384 tiles): animated red 笑 sprites -> cleared to transparent
        * 0x8C08..0xE507 (712 tiles): animated white ウ sprites -> cleared to transparent
        * 0xE508..0xED47 (33x2 col-major, 264x16px): "©藤子Ⓐ・シンエイ・中央公論社・TBS"
            -> "© FUJIKO Ⓐ · SHIN-EI · CHUOKORON · TBS"
        * 0xED48..0xF407 (27x2 col-major, 216x16px): "©1993 SEGA/COMPILE" -> PRESERVED 100% INTACT!
"""
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_ws_menu1 import comp_lz

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\prologue_cards")
OUT.mkdir(parents=True, exist_ok=True)

# Exact WS_TITLE palette (matches Title Screen CRAM P0/P1)
PAL_RGB = {
    0: (0, 0, 0), 1: (36, 36, 36),
    2: (252, 252, 252), 3: (216, 216, 216), 4: (180, 180, 180),
    5: (144, 144, 144), 6: (108, 108, 108), 7: (72, 72, 72),
    8: (252, 0, 0), 9: (180, 0, 0), 10: (144, 0, 0), 11: (72, 0, 0),
    12: (252, 216, 216), 13: (216, 144, 144), 14: (0, 0, 0), 15: (180, 144, 252),
}

# White anti-aliasing ramp (black=0 -> bright white=2)
WHITE_RAMP = [(0, 0), (72, 7), (108, 6), (144, 5), (180, 4), (216, 3), (252, 2)]
# Red anti-aliasing ramp (black=0 -> bright red=8)
RED_RAMP   = [(0, 0), (72, 11), (144, 10), (180, 9), (252, 8)]


def decomp_all(data: bytes) -> list[bytes]:
    chunks = []
    pos = 0
    while pos < len(data):
        if data[pos] == 0:
            if all(b == 0 for b in data[pos:]):
                break
            pos += 1
            continue
        ring = bytearray(256); d0 = 0; out = bytearray()
        while pos < len(data):
            cmd = data[pos]; pos += 1
            if cmd == 0:
                break
            if cmd & 0x80:
                n = (cmd & 0x7F) + 3; dist = data[pos]; pos += 1
                d2 = (d0 - dist - 1) & 0xFF
                for _ in range(n):
                    b = ring[d2]; d2 = (d2 + 1) & 0xFF
                    out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
            else:
                for _ in range(cmd):
                    b = data[pos]; pos += 1
                    out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        chunks.append(bytes(out))
    return chunks


def quant_ramp(v: int, ramp) -> int:
    if v < 36:
        return 0
    best_nib, best_d = 0, 999
    for lum, nib in ramp:
        d = abs(v - lum)
        if d < best_d:
            best_d, best_nib = d, nib
    return best_nib


def render_fujiko_header() -> list[list[int]]:
    """20x3 tiles = 160x24 px: 'FUJIKO FUJIO (A)'S' with circled A, white nibs 2..7."""
    ss = 4
    W, H = 160 * ss, 24 * ss
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    f_main = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(14.5 * ss))
    f_a    = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(11.5 * ss))

    # Measure parts: "FUJIKO FUJIO " + (A) + "'S"
    left_txt = "FUJIKO FUJIO "
    right_txt = "'S"
    bb_l = dr.textbbox((0, 0), left_txt, font=f_main)
    bb_r = dr.textbbox((0, 0), right_txt, font=f_main)
    lw = bb_l[2] - bb_l[0]
    rw = bb_r[2] - bb_r[0]
    circ_d = int(15 * ss)
    gap = int(2 * ss)
    total_w = lw + gap + circ_d + gap + rw
    x0 = (W - total_w) // 2
    y_mid = H // 2

    # Draw left text vertically centered
    lh = bb_l[3] - bb_l[1]
    dr.text((x0 - bb_l[0], y_mid - lh // 2 - bb_l[1]), left_txt, fill=255, font=f_main)

    # Draw circled (A)
    cx = x0 + lw + gap + circ_d // 2
    cy = y_mid
    r = circ_d // 2
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=int(1.6 * ss))
    bb_a = dr.textbbox((0, 0), "A", font=f_a)
    aw, ah = bb_a[2] - bb_a[0], bb_a[3] - bb_a[1]
    dr.text((cx - aw // 2 - bb_a[0], cy - ah // 2 - bb_a[1]), "A", fill=255, font=f_a)

    # Draw "'S"
    rx = x0 + lw + gap + circ_d + gap
    dr.text((rx - bb_r[0], y_mid - lh // 2 - bb_l[1]), right_txt, fill=255, font=f_main)

    small = im.resize((160, 24), Image.LANCZOS)
    px = small.load()
    return [[quant_ramp(px[x, y], WHITE_RAMP) for x in range(160)] for y in range(24)]


def render_main_logo() -> list[list[int]]:
    """25x8 tiles = 200x64 px: 'THE LAUGHING' (bold RED) over 'SALESMAN' (bold WHITE)."""
    ss = 4
    W, H = 200 * ss, 64 * ss
    im_red = Image.new("L", (W, H), 0)
    im_wht = Image.new("L", (W, H), 0)
    dr_r = ImageDraw.Draw(im_red)
    dr_w = ImageDraw.Draw(im_wht)

    f_top = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", int(27 * ss))
    f_bot = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", int(35 * ss))

    # Top: "THE LAUGHING" in bold red
    t1 = "THE LAUGHING"
    bb1 = dr_r.textbbox((0, 0), t1, font=f_top)
    w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    dr_r.text(((W - w1) // 2 - bb1[0], int(3 * ss) - bb1[1]), t1, fill=255, font=f_top)

    # Bottom: "SALESMAN" in bold white (slightly letter-spaced / bold impact)
    t2 = "SALESMAN"
    bb2 = dr_w.textbbox((0, 0), t2, font=f_bot)
    w2, h2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
    # Add subtle tracking so SALESMAN spans nicely across 200px
    extra_sp = int(3 * ss)
    total_w2 = sum(dr_w.textbbox((0, 0), ch, font=f_bot)[2] - dr_w.textbbox((0, 0), ch, font=f_bot)[0] for ch in t2) + extra_sp * (len(t2) - 1)
    cx = (W - total_w2) // 2
    y2 = int(32 * ss) - bb2[1]
    for ch in t2:
        bbc = dr_w.textbbox((0, 0), ch, font=f_bot)
        dr_w.text((cx - bbc[0], y2), ch, fill=255, font=f_bot)
        cx += (bbc[2] - bbc[0]) + extra_sp

    sm_r = im_red.resize((200, 64), Image.LANCZOS)
    sm_w = im_wht.resize((200, 64), Image.LANCZOS)
    pr, pw = sm_r.load(), sm_w.load()

    g = [[0] * 200 for _ in range(64)]
    for y in range(64):
        for x in range(200):
            if pw[x, y] >= 36:
                g[y][x] = quant_ramp(pw[x, y], WHITE_RAMP)
            elif pr[x, y] >= 36:
                g[y][x] = quant_ramp(pr[x, y], RED_RAMP)
    return g


def render_copyright_line1() -> list[list[int]]:
    """33x2 tiles = 264x16 px: '(C) FUJIKO (A) · SHIN-EI · CHUOKORON · TBS'."""
    ss = 4
    W, H = 264 * ss, 16 * ss
    im = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(im)
    f = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(10.5 * ss))
    f_sm = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(7.8 * ss))

    # Build segments: (C) " FUJIKO " (A) " · SHIN-EI · CHUOKORON · TBS"
    s1 = " FUJIKO "
    s2 = "  SHIN-EI  CHUOKORON  TBS"
    # Let's draw crisp dot bullets explicitly for clean spacing
    parts = [
        ("circ", "C"),
        ("txt", " FUJIKO "),
        ("circ", "A"),
        ("dot", None),
        ("txt", "SHIN-EI"),
        ("dot", None),
        ("txt", "CHUOKORON"),
        ("dot", None),
        ("txt", "TBS"),
    ]
    circ_d = int(11 * ss)
    dot_gap = int(9 * ss)

    # Measure total width
    tot = 0
    for kind, val in parts:
        if kind == "circ":
            tot += circ_d
        elif kind == "dot":
            tot += dot_gap
        else:
            bb = dr.textbbox((0, 0), val, font=f)
            tot += (bb[2] - bb[0]) + int(1 * ss)

    x = (W - tot) // 2
    ym = H // 2
    bb_ref = dr.textbbox((0, 0), "H", font=f)
    ref_h = bb_ref[3] - bb_ref[1]
    y_txt = ym - ref_h // 2 - bb_ref[1]

    for kind, val in parts:
        if kind == "circ":
            cx, cy, r = x + circ_d // 2, ym, circ_d // 2
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=int(1.2 * ss))
            bba = dr.textbbox((0, 0), val, font=f_sm)
            aw, ah = bba[2] - bba[0], bba[3] - bba[1]
            dr.text((cx - aw // 2 - bba[0], cy - ah // 2 - bba[1]), val, fill=255, font=f_sm)
            x += circ_d
        elif kind == "dot":
            cx, cy, r = x + dot_gap // 2, ym, int(1.6 * ss)
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
            x += dot_gap
        else:
            bb = dr.textbbox((0, 0), val, font=f)
            dr.text((x - bb[0], y_txt), val, fill=255, font=f)
            x += (bb[2] - bb[0]) + int(1 * ss)

    sm = im.resize((264, 16), Image.LANCZOS)
    px = sm.load()
    return [[quant_ramp(px[x, y], WHITE_RAMP) for x in range(264)] for y in range(16)]


def encode_shared_maps(g_main, g_head, max_tiles=208):
    """Packs 25x8 main logo + 20x3 header into <= 208 deduplicated tiles (tile 0 = blank)."""
    def flip_h(tb: bytes) -> bytes:
        out = bytearray(32)
        for y in range(8):
            for x in range(4):
                b = tb[y * 4 + (3 - x)]
                out[y * 4 + x] = ((b & 0xF) << 4) | (b >> 4)
        return bytes(out)

    def flip_v(tb: bytes) -> bytes:
        out = bytearray(32)
        for y in range(8):
            out[y * 4 : y * 4 + 4] = tb[(7 - y) * 4 : (7 - y) * 4 + 4]
        return bytes(out)

    tiles = [b"\x00" * 32]
    cache = {b"\x00" * 32: (0, 0)}

    def add_tile(tb: bytes):
        if tb in cache:
            return cache[tb]
        tid = len(tiles)
        assert tid < max_tiles, f"Exceeded max_tiles={max_tiles}!"
        tiles.append(tb)
        for fl, var in [(0, tb), (0x0800, flip_h(tb)), (0x1000, flip_v(tb)), (0x1800, flip_v(flip_h(tb)))]:
            if var not in cache:
                cache[var] = (tid, fl)
        return (tid, 0)

    def pack_grid(g, w, h):
        ws = []
        for r in range(h):
            for c in range(w):
                tb = bytearray(32)
                for y in range(8):
                    for x in range(4):
                        tb[y * 4 + x] = (g[r * 8 + y][c * 8 + x * 2] << 4) | g[r * 8 + y][c * 8 + x * 2 + 1]
                tid, fl = add_tile(bytes(tb))
                ws.append(fl | tid)
        return ws

    ws_main = pack_grid(g_main, 25, 8)
    ws_head = pack_grid(g_head, 20, 3)
    print(f"WS_TITLE maps packed into {len(tiles)}/{max_tiles} tiles!")
    while len(tiles) < max_tiles:
        tiles.append(b"\x00" * 32)
    return ws_main, ws_head, b"".join(tiles)


def encode_col_strip(g, w, h) -> bytes:
    out = bytearray()
    for c in range(w):
        for r in range(h):
            for y in range(8):
                for x in range(4):
                    out.append((g[r * 8 + y][c * 8 + x * 2] << 4) | g[r * 8 + y][c * 8 + x * 2 + 1])
    return bytes(out)


def main():
    orig_raw = (EXT / "WS_TITLE.CNS").read_bytes()
    orig_c0, orig_c1 = decomp_all(orig_raw)
    assert len(orig_c0) == 0x1C00 and len(orig_c1) == 0xF408

    g_head = render_fujiko_header()
    g_main = render_main_logo()
    g_copy1 = render_copyright_line1()

    ws_main, ws_head, tile_pool = encode_shared_maps(g_main, g_head, max_tiles=208)

    # Clear c0 (animated Japanese logo sprites) to transparent
    new_c0 = b"\x00" * len(orig_c0)

    # Rebuild c1 preserving animated mouth (0x1C08..0x5C07) & "©1993 SEGA/COMPILE" (0xED48..0xF407)!
    new_c1 = bytearray(orig_c1)
    struct.pack_into(">200H", new_c1, 0x0000, *ws_main)
    struct.pack_into(">60H",  new_c1, 0x0190, *ws_head)
    new_c1[0x0208 : 0x1C08] = tile_pool
    # 0x1C08..0x5C07 = animated red grinning mouth -> UNTOUCHED!
    # Clear red 笑 (0x5C08..0x8C07) and white ウ (0x8C08..0xE507) sprites!
    new_c1[0x5C08 : 0xE508] = b"\x00" * (0xE508 - 0x5C08)
    # Replace Copyright Line 1 (0xE508..0xED47, 33x2 col-major)
    new_c1[0xE508 : 0xED48] = encode_col_strip(g_copy1, 33, 2)
    # 0xED48..0xF407 = "©1993 SEGA/COMPILE" -> UNTOUCHED!
    new_c1 = bytes(new_c1)

    comp_c0 = comp_lz(new_c0)
    comp_c1 = comp_lz(new_c1)
    new_raw = comp_c0 + comp_c1

    # Verify 100% exact round-trip decompression of BOTH streams!
    rt_c0, rt_c1 = decomp_all(new_raw)
    assert rt_c0 == new_c0 and rt_c1 == new_c1, "WS_TITLE.CNS round-trip mismatch!"
    print(f"WS_TITLE.CNS: orig={len(orig_raw)}B -> new={len(new_raw)}B (c0={len(comp_c0)}B, c1={len(comp_c1)}B, fits <= orig: {len(new_raw) <= len(orig_raw)})")
    assert len(new_raw) <= len(orig_raw), f"WS_TITLE.CNS too big: {len(new_raw)} > {len(orig_raw)}"
    (ENG / "WS_TITLE.CNS").write_bytes(new_raw + b"\x00" * (len(orig_raw) - len(new_raw)))

    # Render full 320x224 composite preview!
    prev = Image.new("RGB", (320, 224), (0, 0, 0))
    ppx = prev.load()
    # Paste header at (80, 32)
    for y in range(24):
        for x in range(160):
            if g_head[y][x]:
                ppx[80 + x, 32 + y] = PAL_RGB[g_head[y][x]]
    # Paste main logo at (104, 72)
    for y in range(64):
        for x in range(200):
            if g_main[y][x]:
                ppx[104 + x, 72 + y] = PAL_RGB[g_main[y][x]]
    # Paste copyright line 1 at (28, 152)
    for y in range(16):
        for x in range(264):
            if g_copy1[y][x]:
                ppx[28 + x, 152 + y] = PAL_RGB[g_copy1[y][x]]
    # Paste original copyright line 2 at (32, 184)
    c2_buf = new_c1[0xED48 : 0xF408]
    for c in range(27):
        for r in range(2):
            toff = (c * 2 + r) * 32
            for y in range(8):
                for x in range(4):
                    b = c2_buf[toff + y * 4 + x]
                    if b >> 4: ppx[32 + c * 8 + x * 2, 184 + r * 8 + y] = PAL_RGB[b >> 4]
                    if b & 0xF: ppx[32 + c * 8 + x * 2 + 1, 184 + r * 8 + y] = PAL_RGB[b & 0xF]
    # Crop the original red grinning mouth from 194337.png (approximate preview)
    orig_snap = Image.open(r"C:\RetroArch-Win64\screenshots\Warau Salesman (English Sub)-261217-194337.png").convert("RGB").resize((320, 224), Image.NEAREST)
    mouth_crop = orig_snap.crop((28, 112, 68, 144))
    prev.paste(mouth_crop, (28, 112))
    prev.save(OUT / "preview_WS_TITLE.png")
    print("SUCCESS! Built WS_TITLE.CNS and saved preview_WS_TITLE.png!")


if __name__ == "__main__":
    main()
