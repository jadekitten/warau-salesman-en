r"""
Builds the localized English Title Screen (WSTTL1.TSK) for Warau Salesman (Mega-CD):
  - Keeps the original animated red-lipped grinning mouth (0x06400..0x0A3FF) 100% intact!
  - Clears the Japanese 笑 / ウ sprite sheets (0x0A400..0x135BF) to transparent.
  - Redraws the 320x160 background (0x00000..0x063FF):
      * Top: "FUJIKO FUJIO (A)'S" with iconic circled (A)
      * Left (above the animated mouth at x=33..64, y=115..139): Moguro's iconic fedora hat,
        half-lidded peering eyes, and nose — so the dropping grin completes his face!
      * Right: Bold 16-bit localized "THE LAUGHING SALESMAN" logo (red LAUGHING, white SALESMAN)
  - Redraws the 320x80 copyright layer (0x135C0..0x1461F, <= 102 unique tiles):
      * "(C) FUJIKO (A) · SHIN-EI · CHUOKORON · TBS"
      * Preserves original "(C) 1993 SEGA / COMPILE" pixel typography!
  - Recompresses with Compile's exact 256-byte ring-buffer LZ77 codec and verifies 100%
    bit-exact round-trip decompression.
"""
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"H:\salesman\work")
ORIG_WSTTL1 = WORK / "extracted" / "WSTTL1.TSK"
CRAM_PATH = WORK / "title_inspect" / "title_f5500_cram.bin"
VRAM_PATH = WORK / "title_inspect" / "title_f5500_vram.bin"
OUT_DIR = WORK / "title_inspect"
OUT_WSTTL1 = WORK / "engine" / "WSTTL1.TSK"


def decomp_wsttl(data: bytes) -> bytes:
    ring = bytearray(256)
    d0 = 0
    out = bytearray()
    pos = 0
    # init_lit1 = True (d1 == 2 in WSTITLE.TSK)
    b = data[pos]; pos += 1
    out.append(b)
    ring[d0] = b; d0 = (d0 + 1) & 0xFF
    while pos < len(data):
        cmd = data[pos]; pos += 1
        if cmd == 0:
            break
        if cmd & 0x80:
            n = (cmd & 0x7F) + 3
            dist = data[pos]; pos += 1
            d2 = (d0 - dist - 1) & 0xFF
            for _ in range(n):
                b = ring[d2]; d2 = (d2 + 1) & 0xFF
                out.append(b)
                ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            for _ in range(cmd):
                b = data[pos]; pos += 1
                out.append(b)
                ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(out)


def comp_wsttl(raw: bytes) -> bytes:
    """Greedy LZ77 compressor matching WSTITLE.TSK's exact 256-byte ring decompressor."""
    n = len(raw)
    assert n >= 1
    out = bytearray()
    ring = bytearray(256)
    d0 = 0

    # First literal byte (consumed unconditionally by init_lit1)
    out.append(raw[0])
    ring[d0] = raw[0]
    d0 = (d0 + 1) & 0xFF
    pos = 1

    lit_buf = bytearray()

    def flush_lit():
        nonlocal lit_buf
        i = 0
        while i < len(lit_buf):
            chunk = lit_buf[i:i + 127]
            out.append(len(chunk))
            out.extend(chunk)
            i += len(chunk)
        lit_buf = bytearray()

    while pos < n:
        # Search for longest match in 256-byte ring (max length 130, min length 3)
        best_len = 0
        best_dist = 0
        max_len = min(130, n - pos)
        if max_len >= 3:
            # Only search valid already-written distances (up to min(256, pos))
            max_dist = min(256, pos)
            target0 = raw[pos]
            for dist in range(max_dist):
                start = (d0 - dist - 1) & 0xFF
                if ring[start] != target0:
                    continue
                # Simulate ring copy (handles overlapping RLE matches cleanly!)
                # For overlap: when dist == 0, it repeats ring[start] forever;
                # in general, ring[(start + k) % (dist + 1)] if k > dist!
                m = 0
                period = dist + 1
                while m < max_len:
                    if m < period:
                        rb = ring[(start + m) & 0xFF]
                    else:
                        rb = raw[pos + m - period]
                    if rb != raw[pos + m]:
                        break
                    m += 1
                if m > best_len:
                    best_len = m
                    best_dist = dist
                    if best_len == max_len:
                        break
        if best_len >= 3:
            flush_lit()
            out.append(0x80 | (best_len - 3))
            out.append(best_dist)
            for k in range(best_len):
                b = raw[pos + k]
                ring[d0] = b
                d0 = (d0 + 1) & 0xFF
            pos += best_len
        else:
            b = raw[pos]
            lit_buf.append(b)
            ring[d0] = b
            d0 = (d0 + 1) & 0xFF
            pos += 1
            if len(lit_buf) == 127:
                flush_lit()

    flush_lit()
    out.append(0x00)  # end of stream marker
    return bytes(out)


def load_pal0() -> list[tuple[int, int, int]]:
    cram = CRAM_PATH.read_bytes()
    pal = []
    for i in range(16):
        w = struct.unpack_from(">H", cram, i * 2)[0]
        pal.append((((w >> 1) & 7) * 36, ((w >> 5) & 7) * 36, ((w >> 9) & 7) * 36))
    return pal


def quantize_to_pal0(img_rgb: Image.Image, pal: list[tuple[int, int, int]], bg_idx: int = 14) -> list[list[int]]:
    """Quantize RGB image strictly to authentic Pal 0 indices (excluding 0 transparent & 15 lavender)."""
    # Allowed indices for BG: 14 (black), 1..7 (white/gray ramp), 8..13 (red/pink ramp)
    allowed = [14, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
    w, h = img_rgb.size
    px = img_rgb.load()
    grid = [[bg_idx] * w for _ in range(h)]
    cache = {}
    for y in range(h):
        for x in range(w):
            rgb = px[x, y]
            if rgb in cache:
                grid[y][x] = cache[rgb]
                continue
            r, g, b = rgb
            if r < 14 and g < 14 and b < 14:
                best = bg_idx
            else:
                best = bg_idx
                best_d = 10**9
                for idx in allowed:
                    pr, pg, pb = pal[idx]
                    # Weighted Euclidean favoring chroma preservation (red vs gray)
                    dr, dg, db = r - pr, g - pg, b - pb
                    d = dr * dr * 3 + dg * dg * 4 + db * db * 2
                    if d < best_d:
                        best_d = d
                        best = idx
            cache[rgb] = best
            grid[y][x] = best
    return grid


def draw_moguro_emblem(d: ImageDraw.ImageDraw, S: int):
    """
    Draws Moguro Fukuzo's iconic fedora hat, shadowed brow, half-lidded eyes, and round nose
    centered over his animated red grinning mouth (mouth lands at x=33..64, y=115..139).
    Coordinates below are in 1x (320x160) pixels, scaled by S=4 for silky anti-aliasing!
    """
    cx = 48.5  # center of mouth (33..64 -> 48.5!)

    # 1. Fedora Crown (classic dark charcoal with crisp white rim highlight & vivid red hatband!)
    crown = [
        (cx - 19, 84), (cx - 16, 65), (cx - 7, 61), (cx, 64),
        (cx + 7, 61), (cx + 16, 65), (cx + 19, 84),
    ]
    d.polygon([(x * S, y * S) for x, y in crown], fill=(54, 54, 54), outline=(252, 252, 252))
    # Thicker crisp white crown outline
    d.line([(x * S, y * S) for x, y in crown], fill=(235, 235, 235), width=int(1.6 * S), joint="curve")

    # Vivid Red Hatband across crown base
    band = [(cx - 18.5, 76), (cx + 18.5, 76), (cx + 19.5, 83), (cx - 19.5, 83)]
    d.polygon([(x * S, y * S) for x, y in band], fill=(252, 0, 0), outline=(144, 0, 0))
    # Subtle highlight stripe on band
    d.line([( (cx - 17)*S, 77.5*S ), ( (cx + 17)*S, 77.5*S )], fill=(252, 120, 120), width=int(0.8 * S))

    # Fedora Brim (sweeping wide brim shadowing his eyes!)
    brim_box = [(cx - 31) * S, 80 * S, (cx + 31) * S, 91 * S]
    d.ellipse(brim_box, fill=(36, 36, 36), outline=(252, 252, 252), width=int(1.6 * S))
    # Inner dark brim shadow under front edge
    d.arc([(cx - 28) * S, 82 * S, (cx + 28) * S, 92 * S], 15, 165, fill=(144, 144, 144), width=int(1.0 * S))

    # 2. Moguro's Iconic Sinister Half-Lidded White Eyes right under the brim (y=91..106)
    for sign in (-1, 1):
        ex = cx + sign * 9.5
        ey = 97.5
        # Eye white (large comic oval)
        d.ellipse([(ex - 8.4) * S, (ey - 6.8) * S, (ex + 8.4) * S, (ey + 6.8) * S],
                  fill=(252, 252, 252), outline=(72, 72, 72), width=int(1.2 * S))
        # Dark heavy upper eyelid cutting across the top (classic sinister half-lidded gaze)
        lid_y_in = ey - 1.2
        lid_y_out = ey - 3.2
        if sign == -1:
            lid_poly = [(ex - 9.5, ey - 8), (ex + 9.5, ey - 8), (ex + 9.5, lid_y_in), (ex - 9.5, lid_y_out)]
        else:
            lid_poly = [(ex - 9.5, ey - 8), (ex + 9.5, ey - 8), (ex + 9.5, lid_y_out), (ex - 9.5, lid_y_in)]
        d.polygon([(x * S, y * S) for x, y in lid_poly], fill=(0, 0, 0))
        # Subtle dark-gray rim along upper lid
        d.line([(lid_poly[3][0] * S, lid_poly[3][1] * S), (lid_poly[2][0] * S, lid_poly[2][1] * S)],
               fill=(144, 144, 144), width=int(1.0 * S))
        # Sinister dark pupil peering straight ahead from under the lid
        px = ex - sign * 1.0
        py = ey + 1.0
        d.ellipse([(px - 2.6) * S, (py - 2.6) * S, (px + 2.6) * S, (py + 2.6) * S], fill=(0, 0, 0))
        # Tiny crisp glint
        d.ellipse([(px - 0.8) * S, (py - 1.0) * S, (px + 0.5) * S, (py + 0.3) * S], fill=(252, 252, 252))

    # 3. Round comic nose right between eyes and above the animated grin (y=104..112)
    d.arc([(cx - 4.6) * S, 103.5 * S, (cx + 4.6) * S, 112.0 * S], 340, 200,
          fill=(216, 216, 216), width=int(1.4 * S))
    # Subtle cheek/jaw lines framing the animated grin
    d.arc([(cx - 21) * S, 103 * S, (cx - 12) * S, 121 * S], 125, 225, fill=(108, 108, 108), width=int(1.1 * S))
    d.arc([(cx + 12) * S, 103 * S, (cx + 21) * S, 121 * S], 315, 55, fill=(108, 108, 108), width=int(1.1 * S))


def draw_circled_A(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, S: int, fg=(252, 252, 252)):
    """Draws Fujiko Fujio (A)'s iconic circled A emblem crisply at supersampled resolution."""
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
              outline=fg, width=max(1, int(round(1.35 * S))))
    f = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", int(round(r * 1.45 * S)))
    bbox = d.textbbox((0, 0), "A", font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((cx * S - tw / 2 - bbox[0], cy * S - th / 2 - bbox[1] - 0.3 * S), "A", font=f, fill=fg)


def draw_circled_C(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, S: int, fg=(252, 252, 252)):
    d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
              outline=fg, width=max(1, int(round(1.1 * S))))
    f = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", int(round(r * 1.35 * S)))
    bbox = d.textbbox((0, 0), "C", font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((cx * S - tw / 2 - bbox[0], cy * S - th / 2 - bbox[1] - 0.2 * S), "C", font=f, fill=fg)


def render_bg_image(pal: list[tuple[int, int, int]]) -> Image.Image:
    S = 4
    img = Image.new("RGB", (320 * S, 160 * S), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # 1. Top credit: "FUJIKO FUJIO (A)'S" centered at y=16..38
    f_top = ImageFont.truetype(r"C:\Windows\Fonts\bahnschrift.ttf", 19 * S)
    f_top.set_variation_by_axes([650, 92]) if hasattr(f_top, "set_variation_by_axes") else None
    part1 = "FUJIKO FUJIO "
    part2 = "'S"
    b1 = d.textbbox((0, 0), part1, font=f_top)
    b2 = d.textbbox((0, 0), part2, font=f_top)
    w1 = b1[2] - b1[0]
    w2 = b2[2] - b2[0]
    r_a = 8.2
    gap = 2 * S
    total_w = w1 + int(2 * r_a * S) + gap + w2
    x0 = (320 * S - total_w) // 2
    y_top = 18 * S
    d.text((x0 - b1[0], y_top - b1[1]), part1, font=f_top, fill=(252, 252, 252))
    ca_x = (x0 + w1) / S + r_a + 0.5
    ca_y = (y_top + (b1[3] - b1[1]) / 2) / S + 0.2
    draw_circled_A(d, ca_x, ca_y, r_a, S)
    d.text((x0 + w1 + int(2 * r_a * S) + gap - b2[0], y_top - b2[1]), part2, font=f_top, fill=(252, 252, 252))

    # 2. Moguro fedora hat, sinister half-lidded eyes, and nose above the animated mouth!
    draw_moguro_emblem(d, S)

    # 3. Main Logo on the right (x=88..296, y=45..140):
    #    "THE" (crisp light-gray label above LAUGHING)
    #    "LAUGHING" (big punchy RED comic lettering, right-aligned with SALESMAN!)
    #    "SALESMAN" (HUGE bold WHITE comic lettering with clean breathing room above copyright!)
    f_the = ImageFont.truetype(r"C:\Windows\Fonts\ariblk.ttf", 12 * S)
    d.text((89 * S, 45 * S), "THE", font=f_the, fill=(216, 216, 216))

    # Draw "LAUGHING" in bold red with playful Fujiko Fujio comic wave
    f_laugh = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 41 * S)
    laugh_txt = "LAUGHING"
    y_offsets_l = [0, -2, 1, -1, 2, -1, 1, -2]
    lx = 88 * S
    ly_base = 56 * S
    for ch, yo in zip(laugh_txt, y_offsets_l):
        d.text((lx + 2 * S, ly_base + yo * S + 2 * S), ch, font=f_laugh, fill=(108, 0, 0))
        d.text((lx, ly_base + yo * S), ch, font=f_laugh, fill=(252, 0, 0))
        adv = d.textlength(ch, font=f_laugh)
        lx += int(adv + 5.6 * S)

    # Draw "SALESMAN" in HUGE bold white right underneath, aligned to exact same width
    f_sales = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 43 * S)
    sales_txt = "SALESMAN"
    y_offsets_s = [1, -1, 2, -1, 1, -2, 1, 0]
    sx = 88 * S
    sy_base = 96 * S
    for ch, yo in zip(sales_txt, y_offsets_s):
        d.text((sx + 2 * S, sy_base + yo * S + 2 * S), ch, font=f_sales, fill=(72, 72, 72))
        d.text((sx, sy_base + yo * S), ch, font=f_sales, fill=(252, 252, 252))
        adv = d.textlength(ch, font=f_sales)
        sx += int(adv + 3.2 * S)

    return img.resize((320, 160), Image.Resampling.LANCZOS)


def render_copyright_image(orig_dec: bytes, pal: list[tuple[int, int, int]]) -> Image.Image:
    """
    Renders the 320x80 copyright layer (Plane A, y=144..223):
      - Row 1..2 (y=8..23): "(C) FUJIKO (A) · SHIN-EI · CHUOKORON · TBS"
      - Row 5..6 (y=40..55): Preserves original "(C) 1993 SEGA / COMPILE" pixel-perfect!
    """
    # Start from pure black 320x80
    S = 4
    img_hi = Image.new("RGB", (320 * S, 80 * S), (0, 0, 0))
    d = ImageDraw.Draw(img_hi)

    # Render clean line 1 at y=10..22 (aligned with original © at y=8..23)
    f_cp = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 11 * S)
    # Build "(C) FUJIKO (A) * SHIN-EI * CHUOKORON * TBS"
    part_a = "FUJIKO "
    part_b = " · SHIN-EI · CHUOKORON · TBS"
    ba = d.textbbox((0, 0), part_a, font=f_cp)
    bb = d.textbbox((0, 0), part_b, font=f_cp)
    wa = ba[2] - ba[0]
    wb = bb[2] - bb[0]
    rc = 5.0
    ra = 5.0
    total_w = int(2 * rc * S) + 3 * S + wa + int(2 * ra * S) + wb
    x0 = (320 * S - total_w) // 2
    yc = 16.0  # vertical center in 1x px (rows 1..2 = y=8..23 -> center 15.5)
    draw_circled_C(d, x0 / S + rc, yc, rc, S)
    xa = x0 + int(2 * rc * S) + 3 * S
    d.text((xa - ba[0], int(yc * S - (ba[3] - ba[1]) / 2 - ba[1])), part_a, font=f_cp, fill=(252, 252, 252))
    x_ca = (xa + wa) / S + ra + 0.5
    draw_circled_A(d, x_ca, yc, ra, S)
    xb = int((x_ca + ra + 0.5) * S)
    d.text((xb - bb[0], int(yc * S - (bb[3] - bb[1]) / 2 - bb[1])), part_b, font=f_cp, fill=(252, 252, 252))

    img = img_hi.resize((320, 80), Image.Resampling.LANCZOS)

    # Copy original "(C) 1993 SEGA / COMPILE" (rows 4..9 = y=32..79) pixel-perfect!
    px = img.load()
    for r in range(4, 10):
        for c in range(40):
            w = struct.unpack_from(">H", orig_dec, 0x14300 + (r * 40 + c) * 2)[0]
            t = w & 0x7FF; hf = (w >> 11) & 1; vf = (w >> 12) & 1
            o = 0x135C0 + t * 32
            if o + 32 > 0x14300:
                continue
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(8):
                    sx = 7 - x if hf else x
                    b = orig_dec[o + sy * 4 + (sx >> 1)]
                    nib = (b >> 4) if (sx & 1) == 0 else (b & 0xF)
                    px[c * 8 + x, r * 8 + y] = pal[nib]
    return img


def encode_tile_4bpp(grid: list[list[int]], x0: int, y0: int) -> bytes:
    buf = bytearray(32)
    for y in range(8):
        row = grid[y0 + y]
        for x in range(0, 8, 2):
            buf[y * 4 + (x >> 1)] = ((row[x0 + x] & 0xF) << 4) | (row[x0 + x + 1] & 0xF)
    return bytes(buf)


def hflip_tile(t: bytes) -> bytes:
    out = bytearray(32)
    for y in range(8):
        for x in range(4):
            b = t[y * 4 + (3 - x)]
            out[y * 4 + x] = ((b & 0xF) << 4) | (b >> 4)
    return bytes(out)


def vflip_tile(t: bytes) -> bytes:
    out = bytearray(32)
    for y in range(8):
        out[y * 4:(y + 1) * 4] = t[(7 - y) * 4:(8 - y) * 4]
    return bytes(out)


def pack_copyright_tiles_and_map(grid: list[list[int]], max_tiles: int = 104):
    """Deduplicates 40x10 copyright tiles (with H/V flip) into <= 104 tiles (tile 0=0x00, tile 1=0xEE)."""
    tiles = [b"\x00" * 32, b"\xee" * 32]
    lookup = {}

    def register(idx: int, td: bytes):
        for hf, vf, variant in (
            (0, 0, td),
            (1, 0, hflip_tile(td)),
            (0, 1, vflip_tile(td)),
            (1, 1, vflip_tile(hflip_tile(td))),
        ):
            if variant not in lookup:
                lookup[variant] = idx | (hf << 11) | (vf << 12)

    register(0, tiles[0])
    register(1, tiles[1])

    nt = bytearray(40 * 10 * 2)
    for r in range(10):
        for c in range(40):
            if r == 0:
                # Row 0 (y=144..151): keep transparent so Plane A never clips bottom of SALESMAN!
                struct.pack_into(">H", nt, (r * 40 + c) * 2, 0x0000)
                continue
            td = encode_tile_4bpp(grid, c * 8, r * 8)
            if td in lookup:
                attr = lookup[td]
            else:
                idx = len(tiles)
                tiles.append(td)
                register(idx, td)
                attr = idx
            struct.pack_into(">H", nt, (r * 40 + c) * 2, attr)
    return tiles, bytes(nt)


def main():
    pal = load_pal0()
    orig_raw = ORIG_WSTTL1.read_bytes()
    orig_dec = decomp_wsttl(orig_raw)
    assert len(orig_dec) == 83489

    # Verify our compressor round-trip on original WSTTL1.TSK first!
    rt_comp = comp_wsttl(orig_dec)
    rt_dec = decomp_wsttl(rt_comp)
    assert rt_dec == orig_dec, f"Round-trip mismatch: {len(rt_dec)} vs {len(orig_dec)}"
    print(f"Codec round-trip OK! Original={len(orig_raw)}B, re-compressed={len(rt_comp)}B")

    # 1. Render localized BG (320x160) & quantize to Pal 0
    bg_rgb = render_bg_image(pal)
    bg_grid = quantize_to_pal0(bg_rgb, pal, bg_idx=14)

    # 2. Render localized Copyright (320x80) & quantize to Pal 0
    cp_rgb = render_copyright_image(orig_dec, pal)
    cp_grid = quantize_to_pal0(cp_rgb, pal, bg_idx=14)
    cp_tiles, cp_nt = pack_copyright_tiles_and_map(cp_grid, max_tiles=104)
    print(f"Copyright unique tiles: {len(cp_tiles)} / 104 max")
    assert len(cp_tiles) <= 104, f"Too many copyright tiles: {len(cp_tiles)} > 104"

    # 3. Assemble new 83,489-byte decompressed WSTTL1 buffer
    new_dec = bytearray(orig_dec)

    # 3a. Write 5 strips (320x160) into 0x00000..0x063FF
    for strip in range(5):
        for col in range(40):
            for r in range(4):
                off = strip * 0x1400 + col * 0x80 + r * 0x20
                new_dec[off:off + 32] = encode_tile_4bpp(bg_grid, col * 8, (strip * 4 + r) * 8)

    # 3b. Keep Mouth sprite animation (0x06400..0x0A3FF) 100% UNTOUCHED!
    # 3c. Clear Japanese 笑 + ウ sprite sheets (0x0A400..0x135BF) to transparent (0x00)
    new_dec[0x0A400:0x135C0] = b"\x00" * (0x135C0 - 0x0A400)

    # 3d. Write copyright tiles (0x135C0..0x142BF) and nametable (0x14300..0x1461F)
    new_dec[0x135C0:0x142C0] = b"\x00" * (0x142C0 - 0x135C0)
    for i, td in enumerate(cp_tiles):
        new_dec[0x135C0 + i * 32:0x135C0 + (i + 1) * 32] = td
    new_dec[0x14300:0x14620] = cp_nt

    # 4. Compress new WSTTL1.TSK & verify exact round-trip!
    new_comp = comp_wsttl(bytes(new_dec))
    assert decomp_wsttl(new_comp) == bytes(new_dec), "New WSTTL1 round-trip failed!"
    print(f"New WSTTL1.TSK compressed size: {len(new_comp)} bytes (orig={len(orig_raw)} bytes, sector cap=22528 bytes)")
    assert len(new_comp) <= len(orig_raw), f"New WSTTL1.TSK ({len(new_comp)}B) exceeds original {len(orig_raw)}B!"

    # Pad with trailing 0x00 bytes to exact original length (decompressor stops at first 0x00!)
    padded = new_comp + b"\x00" * (len(orig_raw) - len(new_comp))
    OUT_WSTTL1.parent.mkdir(parents=True, exist_ok=True)
    OUT_WSTTL1.write_bytes(padded)
    print(f"Wrote {OUT_WSTTL1} ({len(padded)} bytes, exact original ISO file size!)")

    # 5. Render full 320x224 preview with the REAL animated mouth overlaid at (32, 96)!
    prev = Image.new("RGB", (320, 224), (0, 0, 0))
    ppx = prev.load()
    # BG (y=0..159)
    for y in range(160):
        for x in range(320):
            ppx[x, y] = pal[bg_grid[y][x]]
    # Copyright Plane A (y=144..223)
    for y in range(80):
        for x in range(320):
            idx = cp_grid[y][x]
            if idx != 14 and idx != 0:
                ppx[x, 144 + y] = pal[idx]
    # Real Mouth Sprite from title_f5500_vram.bin at (32, 96)
    vram = VRAM_PATH.read_bytes()
    for x0, y0, w, h, t0 in ((32, 96, 4, 4, 0x002), (64, 96, 1, 4, 0x012), (32, 128, 4, 2, 0x016), (64, 128, 1, 2, 0x01E)):
        k = 0
        for cx in range(w):
            for cy in range(h):
                base = (t0 + k) * 32
                for ty in range(8):
                    for tx in range(8):
                        b = vram[base + ty * 4 + (tx >> 1)]
                        nib = (b >> 4) if (tx & 1) == 0 else (b & 0xF)
                        if nib != 0:
                            ppx[x0 + cx * 8 + tx, y0 + cy * 8 + ty] = pal[nib]
                k += 1
    prev.save(OUT_DIR / "preview_title_en_320x224.png")
    prev.resize((640, 448), Image.Resampling.NEAREST).save(OUT_DIR / "preview_title_en_2x.png")
    print(f"Saved preview to {OUT_DIR / 'preview_title_en_2x.png'}")


if __name__ == "__main__":
    main()
