r"""
Localizes Moguro's tilted business card in both Prologue scenes:
  1. HAIKEI12.CNS (40x28 map @ 0x0000, 246 tiles @ 0x08C0):
       Moguro's hand holding the business card (p024)
  2. HAIKEI19.CNS (40x56 wood stripes @ 0x0000, 33x22 ashtray @ 0x1180,
                   23x28 business card @ 0x172C, 461 tiles @ 0x1C34):
       Business card lying on the bar counter next to the ashtray (p036/p037)

Replaces the Japanese card text ("ココロのスキマ♡ お埋めします / 喪黒福造") with crisp,
supersampled, 6-shade anti-aliased English typography aligned to the exact 15.36 deg tilt
of the card, preserving Moguro's hand/thumb, card borders, ashtray, and wooden counter
100% pixel-perfect!
"""
import math
import struct
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_ws_menu1 import decomp_lz, comp_lz

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\prologue_cards")
OUT.mkdir(parents=True, exist_ok=True)

# Exact nibble RGB palette for preview (sampled from p024_f10052.png)
PAL_PREVIEW = {
    0: (0, 0, 0), 1: (0, 0, 0),
    2: (143, 115, 86), 3: (171, 143, 115), 4: (206, 172, 144), 5: (255, 206, 172),
    6: (165, 165, 165), 7: (139, 139, 139), 8: (112, 112, 112), 9: (198, 198, 198),
    10: (115, 86, 51), 11: (85, 51, 0), 12: (90, 90, 90), 15: (250, 250, 250),
}

# 6-level grayscale ramp (ink black -> paper white) shared by BOTH HAIKEI12 and HAIKEI19!
GRAY_LEVELS = [(0, 1), (112, 8), (139, 7), (165, 6), (198, 9), (250, 15)]


def quantize_gray(v: int) -> int:
    best_nib = 15
    best_d = 999
    for lum, nib in GRAY_LEVELS:
        d = abs(v - lum)
        if d < best_d:
            best_d = d
            best_nib = nib
    return best_nib


def decode_grid(dec: bytes, map_off: int, tile_off: int, w: int, h: int):
    ws = struct.unpack(f">{w * h}H", dec[map_off : map_off + w * h * 2])
    g = [[0] * (w * 8) for _ in range(h * 8)]
    for r in range(h):
        for c in range(w):
            v = ws[r * w + c]
            tid = v & 0x7FF
            hf = (v >> 11) & 1
            vf = (v >> 12) & 1
            toff = tile_off + tid * 32
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(4):
                    b = dec[toff + sy * 4 + x]
                    g[r * 8 + y][c * 8 + ((7 - x * 2) if hf else x * 2)] = b >> 4
                    g[r * 8 + y][c * 8 + ((7 - x * 2 - 1) if hf else x * 2 + 1)] = b & 0xF
    return g, ws


def render_english_card_bitmap(w_card=128, h_card=196, ss=4) -> Image.Image:
    """
    Renders the crisp straight-up portrait business card at `ss`x supersampling (white=255, black=0).
    Top region (y < 52) is kept clean white so Moguro's thumb in HAIKEI12 never overlaps any text!
    """
    W, H = w_card * ss, h_card * ss
    im = Image.new("L", (W, H), 255)
    dr = ImageDraw.Draw(im)

    f_name  = ImageFont.truetype(r"C:\Windows\Fonts\georgiab.ttf", int(18.5 * ss))
    f_tag   = ImageFont.truetype(r"C:\Windows\Fonts\georgiab.ttf", int(10.8 * ss))

    def draw_centered(y_px, txt, font, fill=0):
        bb = dr.textbbox((0, 0), txt, font=font)
        tw = bb[2] - bb[0]
        tx = (W - tw) // 2 - bb[0]
        dr.text((tx, int(y_px * ss) - bb[1]), txt, fill=fill, font=font)

    # Main Name (bold authoritative serif, cleanly below thumb)
    draw_centered(62, "FUKUZO", f_name, fill=0)
    draw_centered(84, "MOGURO", f_name, fill=0)

    # Crisp divider rule (y=108)
    rx0, rx1 = int(20 * ss), int((w_card - 20) * ss)
    ry = int(108 * ss)
    dr.rectangle([rx0, ry, rx1, ry + int(1.5 * ss)], fill=0)

    # Classic slogan (3 clean centered lines)
    draw_centered(119, "Filling the", f_tag, fill=0)
    draw_centered(134, "Emptiness", f_tag, fill=0)
    draw_centered(149, "in Your Heart", f_tag, fill=0)

    # Iconic little outlined heart (♡) centered below slogan (y=168)!
    hx = W // 2
    hy = int(170 * ss)
    hr = int(4.8 * ss)
    # Draw crisp heart outline using polygon
    pts = []
    for deg in range(0, 360, 5):
        t = math.radians(deg)
        # Parametric heart curve
        px = 16 * (math.sin(t) ** 3)
        py = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((hx + px * (hr / 16.0), hy + py * (hr / 16.0)))
    dr.line(pts + [pts[0]], fill=0, width=int(1.6 * ss), joint="curve")

    return im


def build_tilted_card_layer(card_im_hi: Image.Image, canvas_w: int, canvas_h: int, cx: float, cy: float, angle_deg: float, ss=4) -> Image.Image:
    """Places the supersampled card onto a supersampled canvas rotated by angle_deg CCW, then downsamples."""
    # Rotate card_im_hi CCW by angle_deg with white fill
    rot = card_im_hi.rotate(angle_deg, resample=Image.BICUBIC, expand=True, fillcolor=255)
    canvas = Image.new("L", (canvas_w * ss, canvas_h * ss), 255)
    ox = int(round(cx * ss - rot.width / 2))
    oy = int(round(cy * ss - rot.height / 2))
    canvas.paste(rot, (ox, oy))
    return canvas.resize((canvas_w, canvas_h), Image.LANCZOS)


def make_card_interior_mask(g_card: list[list[int]], margin: int = 4) -> list[list[bool]]:
    """
    Computes the clean interior of the tilted white card from HAIKEI19 (which has no thumb!).
    Uses exact polygon from the 4 corners shrunk inward by `margin` pixels.
    """
    H, W = len(g_card), len(g_card[0])
    # Card corners in HAIKEI19: top=(128,3), rgt=(180,190), bot=(55,219), lft=(4,31)
    # Clockwise polygon: lft -> top -> rgt -> bot
    poly = [(4.0, 31.0), (128.0, 3.0), (180.0, 190.0), (55.0, 219.0)]
    # Precompute inward unit normals for each edge (clockwise in image coords y-down -> inward normal is (-dy, dx)/len)
    edges = []
    for i in range(4):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % 4]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        # Check sign using center (91.8, 110.8)
        nx, ny = -dy / L, dx / L
        if (91.8 - x0) * nx + (110.8 - y0) * ny < 0:
            nx, ny = -nx, -ny
        edges.append((x0, y0, nx, ny))

    mask = [[False] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if all((x - x0) * nx + (y - y0) * ny >= margin for (x0, y0, nx, ny) in edges):
                mask[y][x] = True
    return mask


def reencode_map_region(dec: bytes, g: list[list[int]], orig_ws: tuple[int, ...],
                        map_off: int, tile_off: int, w: int, h: int,
                        pinned_tids: set[int], max_tiles: int) -> bytes:
    """Re-tileizes the w x h map into available tile slots (with flip dedup!), preserving pinned tiles."""
    buf = bytearray(dec)
    # Free slots = all slots in 1..max_tiles-1 not in pinned_tids
    free_ids = [t for t in range(1, max_tiles) if t not in pinned_tids]

    def tile_bytes(r, c):
        tb = bytearray(32)
        for y in range(8):
            for x in range(4):
                tb[y * 4 + x] = (g[r * 8 + y][c * 8 + x * 2] << 4) | g[r * 8 + y][c * 8 + x * 2 + 1]
        return bytes(tb)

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

    # Seed cache with pinned tiles (plus all flip variants)
    cache = {}  # bytes -> (tid, flags)
    def add_to_cache(tid: int, tb: bytes):
        for flags, var in [(0x0000, tb), (0x0800, flip_h(tb)), (0x1000, flip_v(tb)), (0x1800, flip_v(flip_h(tb)))]:
            if var not in cache:
                cache[var] = (tid, flags)

    for tid in sorted(pinned_tids):
        tb = bytes(dec[tile_off + tid * 32 : tile_off + (tid + 1) * 32])
        add_to_cache(tid, tb)

    new_ws = list(orig_ws)
    used_new = 0
    for r in range(h):
        for c in range(w):
            tb = tile_bytes(r, c)
            pal_pri = orig_ws[r * w + c] & 0xE000
            if tb in cache:
                tid, flags = cache[tb]
                new_ws[r * w + c] = pal_pri | flags | tid
            else:
                assert free_ids, f"Out of tile slots at ({r},{c})! used_new={used_new}"
                tid = free_ids.pop(0)
                buf[tile_off + tid * 32 : tile_off + (tid + 1) * 32] = tb
                add_to_cache(tid, tb)
                new_ws[r * w + c] = pal_pri | tid
                used_new += 1

    # Zero any remaining unused tile slots so LZ77 compresses them down to ~2 bytes!
    for tid in free_ids:
        buf[tile_off + tid * 32 : tile_off + (tid + 1) * 32] = b"\x00" * 32

    struct.pack_into(f">{w * h}H", buf, map_off, *new_ws)
    print(f"  Re-tileized {w}x{h}: allocated {used_new} tiles, {len(free_ids)} free slots left (max_tiles={max_tiles})")
    return bytes(buf)


def save_preview(g: list[list[int]], path: Path):
    H, W = len(g), len(g[0])
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        for x in range(W):
            px[x, y] = PAL_PREVIEW.get(g[y][x], (255, 0, 255))
    im.save(path)


def main():
    card_hi = render_english_card_bitmap(128, 196, ss=4)

    # --- 1. HAIKEI19.CNS (card @ 23x28, center=(91.8, 110.8), angle=+15.36 deg CCW) ---
    orig19 = (EXT / "HAIKEI19.CNS").read_bytes()
    dec19 = decomp_lz(orig19)
    assert len(dec19) == 21972
    g19, ws19_card = decode_grid(dec19, 0x172C, 0x1C34, 23, 28)
    mask19 = make_card_interior_mask(g19, margin=4)
    tilted19 = build_tilted_card_layer(card_hi, 184, 224, 91.8, 110.8, 15.36, ss=4)
    px19 = tilted19.load()

    for y in range(224):
        for x in range(184):
            if mask19[y][x]:
                g19[y][x] = quantize_gray(px19[x, y])

    save_preview(g19, OUT / "preview_HAIKEI19_card.png")

    # Pin ALL tiles used by Plane B (0..0x1180) and Ashtray (0x1180..0x172C) + tile 0!
    ws19_bg = struct.unpack(">2240H", dec19[:0x1180])
    ws19_ash = struct.unpack(">726H", dec19[0x1180:0x172C])
    pinned19 = {0} | {w & 0x7FF for w in ws19_bg} | {w & 0x7FF for w in ws19_ash}
    max_tiles19 = (len(dec19) - 0x1C34) // 32  # 461 tiles
    new_dec19 = reencode_map_region(dec19, g19, ws19_card, 0x172C, 0x1C34, 23, 28, pinned19, max_tiles19)
    comp19 = comp_lz(new_dec19)
    assert decomp_lz(comp19) == new_dec19, "HAIKEI19 round-trip mismatch!"
    print(f"HAIKEI19.CNS: orig={len(orig19)}B -> new={len(comp19)}B (fits <= orig: {len(comp19) <= len(orig19)})")
    assert len(comp19) <= len(orig19), f"HAIKEI19 too big: {len(comp19)} > {len(orig19)}"
    (ENG / "HAIKEI19.CNS").write_bytes(comp19 + b"\x00" * (len(orig19) - len(comp19)))

    # --- 2. HAIKEI12.CNS (40x28, EXACT same card shifted +72px in x -> center=(163.8, 110.8)) ---
    orig12 = (EXT / "HAIKEI12.CNS").read_bytes()
    dec12 = decomp_lz(orig12)
    assert len(dec12) == 10112
    g12, ws12 = decode_grid(dec12, 0, 0x8C0, 40, 28)
    tilted12 = build_tilted_card_layer(card_hi, 320, 224, 163.8, 110.8, 15.36, ss=4)
    px12 = tilted12.load()

    # Preserve Moguro's hand/thumb (all pixels in hand region y < 56 where skin/outline exists)!
    # Cleanly detect hand/thumb mask: flood-fill from top hand pixels (y=0..4, x=74..210) through non-white (nib != 15) + skin!
    # Even cleaner: in HAIKEI12, Moguro's thumb only overlaps the top of the card (y < 54)!
    # Inside y >= 54, every single pixel inside mask19[y][x-72] is pure card paper/Japanese text!
    # Wait: check if any Japanese text is above y=54 (e.g. top-right 'コ' of ココロのスキマ at x=175..205, y=10..54)!
    # So we preserve ONLY pixels that belong to Moguro's hand (connected to y=0 through skin nibs 2,3,4,5,10,11,12 or 2px black border around skin)!
    skin_nibs = {2, 3, 4, 5, 10, 11, 12}
    hand_mask = [[False] * 320 for _ in range(224)]
    for y in range(64):
        for x in range(320):
            if g12[y][x] in skin_nibs:
                # Dilate skin by 3 pixels to protect Moguro's black thumb/finger outline!
                for dy in range(-3, 4):
                    for dx in range(-3, 4):
                        ny, nx = y + dy, x + dx
                        if 0 <= ny < 66 and 0 <= nx < 320 and g12[ny][nx] != 15:
                            hand_mask[ny][nx] = True

    for y in range(224):
        for x in range(72, 72 + 184):
            if mask19[y][x - 72] and not hand_mask[y][x]:
                g12[y][x] = quantize_gray(px12[x, y])

    save_preview(g12, OUT / "preview_HAIKEI12_card.png")

    # Re-tileize HAIKEI12 (only tile 0 pinned; 246 total tile slots!)
    max_tiles12 = (len(dec12) - 0x8C0) // 32  # 246 tiles
    new_dec12 = reencode_map_region(dec12, g12, ws12, 0, 0x8C0, 40, 28, {0}, max_tiles12)
    comp12 = comp_lz(new_dec12)
    assert decomp_lz(comp12) == new_dec12, "HAIKEI12 round-trip mismatch!"
    print(f"HAIKEI12.CNS: orig={len(orig12)}B -> new={len(comp12)}B (fits <= orig: {len(comp12) <= len(orig12)})")
    assert len(comp12) <= len(orig12), f"HAIKEI12 too big: {len(comp12)} > {len(orig12)}"
    (ENG / "HAIKEI12.CNS").write_bytes(comp12 + b"\x00" * (len(orig12) - len(comp12)))
    print("SUCCESS! Built HAIKEI12.CNS and HAIKEI19.CNS!")


if __name__ == "__main__":
    main()
