"""
Builds localized English Title Cards & Character Intro Bio Cards for ALL 3 Episodes:
  1. TN_OPEN0.TSK (Episode 1 — Reliable Face):
       - Title Card: "RELIABLE FACE" (0x0F820 186 tiles, 0x12B8E 40x28 map)
       - Bio Card:   "Yusuke Tanomo (41)" / "Department Chief" (0x0E900 121 tiles, 0x129F0 23x9 map)
  2. YS_OP_02.CNS (Episode 2 — Costly Courage):
       - Title Card: "COSTLY COURAGE" (0x0D270 193 tiles, 0x0C9B0 40x28 map)
       - Bio Card:   "Isamu Kumai (24)" / "Illustrator" (0x0BE90 89 tiles [base 0x55E], 0x01180 21x8 map)
  3. B_GR000. (Episode 3 — Man in Disguise):
       - Title Card: "MAN IN DISGUISE" (0x324DA 148 tiles, 0x37642 40x28 map)
       - Bio Card:   "Kin'ichi Isobe (36)" / "Salaryman" (0x3181A 102 tiles, 0x374C2 24x8 map)
"""
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_title_screen import comp_wsttl
from build_bram_screen import comp_lz
from build_prologue_cards import decomp_lz
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\v110_inspect")
OUT.mkdir(parents=True, exist_ok=True)


def lz77_decomp_il1(data: bytes) -> bytes:
    return lz77_decomp(data, True)


def flip_h(tb: bytes) -> bytes:
    res = bytearray(32)
    for y in range(8):
        for x in range(4):
            b = tb[y * 4 + (3 - x)]
            res[y * 4 + x] = ((b & 0xF) << 4) | (b >> 4)
    return bytes(res)


def flip_v(tb: bytes) -> bytes:
    res = bytearray(32)
    for y in range(8):
        res[y * 4 : y * 4 + 4] = tb[(7 - y) * 4 : (7 - y) * 4 + 4]
    return bytes(res)


def render_glow_title(text: str, font_size: int = 44):
    """Renders bold Impact title with soft glow nibs [1, 2, 3, 4, 5, 15] on 320x224."""
    W, H = 320, 224
    mask = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(mask)
    font = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", font_size)
    bbox = dr.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (W - tw) // 2 - bbox[0]
    ty = (H - th) // 2 - bbox[1] - 4
    dr.text((tx, ty), text, fill=255, font=font)
    glow = mask.filter(ImageFilter.GaussianBlur(radius=1.8))
    mpx, gpx = mask.load(), glow.load()
    grid = [[1] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            m, g = mpx[x, y], gpx[x, y]
            if m >= 160: grid[y][x] = 15
            elif m >= 80 or g >= 145: grid[y][x] = 5
            elif g >= 100: grid[y][x] = 4
            elif g >= 60: grid[y][x] = 3
            elif g >= 28: grid[y][x] = 2
            else: grid[y][x] = 1
    return grid


def pack_title_grid(grid, max_tiles: int):
    """Packs 320x224 title card into <= max_tiles (tid 0=zero, tid 1=solid nib 1) with H/V flip dedup."""
    blank_tile = bytes([0x11] * 32)
    tiles = [bytes(32), blank_tile]
    cache = {blank_tile: (1, 0)}
    new_map = []
    for r in range(28):
        for c in range(40):
            tb = bytearray(32)
            for y in range(8):
                for x in range(4):
                    tb[y * 4 + x] = (grid[r * 8 + y][c * 8 + x * 2] << 4) | grid[r * 8 + y][c * 8 + x * 2 + 1]
            tb = bytes(tb)
            if tb in cache:
                tid, fl = cache[tb]
            else:
                tid = len(tiles)
                assert tid < max_tiles, f"Title exceeded max_tiles={max_tiles} (needed {tid+1})!"
                tiles.append(tb)
                for fl_v, var in [(0, tb), (0x0800, flip_h(tb)), (0x1000, flip_v(tb)), (0x1800, flip_v(flip_h(tb)))]:
                    if var not in cache:
                        cache[var] = (tid, fl_v)
                fl = 0
            new_map.append(fl | tid)
    used = len(tiles)
    while len(tiles) < max_tiles:
        tiles.append(bytes(32))
    return new_map, b"".join(tiles), used


def render_bio_card(line1: str, line2: str, w_tiles: int, h_tiles: int, sz1: int = 18, sz2: int = 14):
    """Renders crisp 1-bit white (nib 15) on transparent (nib 0) character intro card."""
    W, H = w_tiles * 8, h_tiles * 8
    im = Image.new("1", (W, H), 0)
    dr = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", sz1)
    f2 = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", sz2)

    bb1 = dr.textbbox((0, 0), line1, font=f1)
    w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    bb2 = dr.textbbox((0, 0), line2, font=f2)
    w2, h2 = bb2[2] - bb2[0], bb2[3] - bb2[1]

    y1 = 8 - bb1[1]
    y2 = 38 - bb2[1]
    x1 = (W - w1) // 2 - bb1[0]
    x2 = (W - w2) // 2 - bb2[0]
    dr.text((x1, y1), line1, fill=1, font=f1)
    dr.text((x2, y2), line2, fill=1, font=f2)

    px = im.load()
    grid = [[15 if px[x, y] else 0 for x in range(W)] for y in range(H)]
    return grid


def pack_bio_grid(grid, w_tiles: int, h_tiles: int, max_tiles: int, base_tid: int = 0, zero_is_external: bool = False):
    """
    Packs a bio card grid into <= max_tiles with H/V flip dedup!
    If zero_is_external=True (YS_OP_02.CNS): blank tiles emit 0x0000 and non-blank tiles are stored at 0..max_tiles-1
    with map words = base_tid + idx!
    If zero_is_external=False (TN_OPEN0 / B_GR000): tile 0 is blank inside the block, non-blank are 1..max_tiles-1!
    """
    blank = bytes(32)
    if zero_is_external:
        tiles = []
        cache = {}
    else:
        tiles = [blank]
        cache = {blank: (0, 0)}

    new_map = []
    for r in range(h_tiles):
        for c in range(w_tiles):
            tb = bytearray(32)
            for y in range(8):
                for x in range(4):
                    tb[y * 4 + x] = (grid[r * 8 + y][c * 8 + x * 2] << 4) | grid[r * 8 + y][c * 8 + x * 2 + 1]
            tb = bytes(tb)
            if zero_is_external and tb == blank:
                new_map.append(0)
                continue
            if tb in cache:
                tid, fl = cache[tb]
            else:
                tid = len(tiles)
                assert tid < max_tiles, f"Bio exceeded max_tiles={max_tiles} (needed {tid+1})!"
                tiles.append(tb)
                for fl_v, var in [(0, tb), (0x0800, flip_h(tb)), (0x1000, flip_v(tb)), (0x1800, flip_v(flip_h(tb)))]:
                    if var not in cache:
                        cache[var] = (tid, fl_v)
                fl = 0
            new_map.append(fl | (base_tid + tid))

    used = len(tiles)
    while len(tiles) < max_tiles:
        tiles.append(blank)
    return new_map, b"".join(tiles), used


def save_grid_preview(grid, path: Path, is_title: bool = True):
    H, W = len(grid), len(grid[0])
    pal = {0:(0,0,0), 1:(16,16,16), 2:(48,48,48), 3:(88,88,88), 4:(136,136,136), 5:(188,188,188), 15:(255,255,255)}
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        for x in range(W):
            px[x, y] = pal.get(grid[y][x], (255, 255, 255))
    im.save(path)


def main():
    # =====================================================================
    # 1. Episode 1 — TN_OPEN0.TSK (RELIABLE FACE + Yusuke Tanomo (41))
    # =====================================================================
    orig1 = (EXT / "TN_OPEN0.TSK").read_bytes()
    dec1 = bytearray(lz77_decomp_il1(orig1))

    g1_tit = render_glow_title("RELIABLE FACE", 44)
    m1_tit, t1_tit, u1_tit = pack_title_grid(g1_tit, 186)
    dec1[0x0F820 : 0x0F820 + 186 * 32] = t1_tit
    for i, w in enumerate(m1_tit):
        struct.pack_into(">H", dec1, 0x12B8E + i * 2, w)
    save_grid_preview(g1_tit, OUT / "prev_EP1_title.png", True)

    g1_bio = render_bio_card("Yusuke Tanomo (41)", "Department Chief", 23, 9, sz1=17, sz2=14)
    m1_bio, t1_bio, u1_bio = pack_bio_grid(g1_bio, 23, 9, 121, base_tid=0, zero_is_external=False)
    dec1[0x0E900 : 0x0E900 + 121 * 32] = t1_bio
    for i, w in enumerate(m1_bio):
        struct.pack_into(">H", dec1, 0x129F0 + i * 2, w)
    save_grid_preview(g1_bio, OUT / "prev_EP1_bio.png", False)

    comp1 = comp_wsttl(bytes(dec1))
    print(f"TN_OPEN0.TSK: title={u1_tit}/186, bio={u1_bio}/121, comp={len(comp1)}B vs orig={len(orig1)}B (margin {len(orig1)-len(comp1):+d}B)")
    assert len(comp1) <= len(orig1)
    pad1 = comp1 + b"\x00" * (len(orig1) - len(comp1))
    assert lz77_decomp_il1(pad1) == bytes(dec1), "TN_OPEN0.TSK round-trip mismatch!"
    (ENG / "TN_OPEN0.TSK").write_bytes(pad1)

    # =====================================================================
    # 2. Episode 2 — YS_OP_02.CNS (COSTLY COURAGE + Isamu Kumai (24))
    # =====================================================================
    orig2 = (EXT / "YS_OP_02.CNS").read_bytes()
    dec2 = bytearray(decomp_lz(orig2))

    g2_tit = render_glow_title("COSTLY COURAGE", 42)
    m2_tit, t2_tit, u2_tit = pack_title_grid(g2_tit, 193)
    dec2[0x0D270 : 0x0D270 + 193 * 32] = t2_tit
    for i, w in enumerate(m2_tit):
        struct.pack_into(">H", dec2, 0x0C9B0 + i * 2, w)
    save_grid_preview(g2_tit, OUT / "prev_EP2_title.png", True)

    g2_bio = render_bio_card("Isamu Kumai (24)", "Illustrator", 21, 8, sz1=18, sz2=15)
    m2_bio, t2_bio, u2_bio = pack_bio_grid(g2_bio, 21, 8, 89, base_tid=0x55E, zero_is_external=True)
    dec2[0x0BE90 : 0x0BE90 + 89 * 32] = t2_bio
    for i, w in enumerate(m2_bio):
        struct.pack_into(">H", dec2, 0x01180 + i * 2, w)
    save_grid_preview(g2_bio, OUT / "prev_EP2_bio.png", False)

    comp2 = comp_lz(bytes(dec2))
    print(f"YS_OP_02.CNS: title={u2_tit}/193, bio={u2_bio}/89, comp={len(comp2)}B vs orig={len(orig2)}B (margin {len(orig2)-len(comp2):+d}B)")
    assert len(comp2) <= len(orig2)
    pad2 = comp2 + b"\x00" * (len(orig2) - len(comp2))
    assert decomp_lz(pad2) == bytes(dec2), "YS_OP_02.CNS round-trip mismatch!"
    (ENG / "YS_OP_02.CNS").write_bytes(pad2)

    # =====================================================================
    # 3. Episode 3 — B_GR000. (MAN IN DISGUISE + Kin'ichi Isobe (36))
    # =====================================================================
    orig3 = (EXT / "B_GR000.").read_bytes()
    dec3 = bytearray(lz77_decomp_il1(orig3))

    g3_tit = render_glow_title("MAN IN DISGUISE", 38)
    m3_tit, t3_tit, u3_tit = pack_title_grid(g3_tit, 148)
    dec3[0x324DA : 0x324DA + 148 * 32] = t3_tit
    for i, w in enumerate(m3_tit):
        struct.pack_into(">H", dec3, 0x37642 + i * 2, w)
    save_grid_preview(g3_tit, OUT / "prev_EP3_title.png", True)

    g3_bio = render_bio_card("Kin'ichi Isobe (36)", "Salaryman", 24, 8, sz1=18, sz2=15)
    m3_bio, t3_bio, u3_bio = pack_bio_grid(g3_bio, 24, 8, 102, base_tid=0, zero_is_external=False)
    dec3[0x3181A : 0x3181A + 102 * 32] = t3_bio
    for i, w in enumerate(m3_bio):
        struct.pack_into(">H", dec3, 0x374C2 + i * 2, w)
    save_grid_preview(g3_bio, OUT / "prev_EP3_bio.png", False)

    comp3 = comp_wsttl(bytes(dec3))
    print(f"B_GR000.:     title={u3_tit}/148, bio={u3_bio}/102, comp={len(comp3)}B vs orig={len(orig3)}B (margin {len(orig3)-len(comp3):+d}B)")
    assert len(comp3) <= len(orig3)
    pad3 = comp3 + b"\x00" * (len(orig3) - len(comp3))
    assert lz77_decomp_il1(pad3) == bytes(dec3), "B_GR000. round-trip mismatch!"
    (ENG / "B_GR000.").write_bytes(pad3)

    print("SUCCESS! Built & verified ALL 3 Episode Title Cards & Character Bio Cards!")


if __name__ == "__main__":
    main()
