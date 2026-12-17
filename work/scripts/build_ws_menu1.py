r"""
Localizes the Bar Ma no Su main menu parchment in WS_MENU1.CNS:
  シナリオ         -> SCENARIO
  プロローグ       -> PROLOGUE
  オマケ           -> BONUS
  データのコピー   -> COPY DATA
  データの入れ替え -> SWAP DATA
Preserves the rustic "MENU" header, parchment edges/curls, bartender, TV, and bar background
100% pixel-perfect, replacing only the 5 Japanese text lines (rows 10..19, cols 6..20).
"""
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"H:\salesman\work")
ORIG = WORK / "extracted" / "WS_MENU1.CNS"
CRAM = WORK / "ui_audit" / "hub_menu_cram.bin"
OUT_DIR = WORK / "ui_audit"
OUT_BIN = WORK / "engine" / "WS_MENU1.CNS"


def decomp_lz(data: bytes) -> bytes:
    ring = bytearray(256); d0 = 0; out = bytearray(); pos = 0
    while pos < len(data):
        cmd = data[pos]; pos += 1
        if cmd == 0: break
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
    return bytes(out)


def comp_lz(raw: bytes) -> bytes:
    n = len(raw); out = bytearray(); ring = bytearray(256); d0 = 0; pos = 0
    lit_buf = bytearray()
    def flush_lit():
        nonlocal lit_buf
        i = 0
        while i < len(lit_buf):
            chunk = lit_buf[i:i + 127]
            out.append(len(chunk)); out.extend(chunk); i += len(chunk)
        lit_buf = bytearray()
    while pos < n:
        best_len = 0; best_dist = 0
        max_len = min(130, n - pos)
        if max_len >= 3 and pos > 0:
            max_dist = min(256, pos); target0 = raw[pos]
            for dist in range(max_dist):
                start = (d0 - dist - 1) & 0xFF
                if ring[start] != target0: continue
                m = 0; period = dist + 1
                while m < max_len:
                    rb = ring[(start + m) & 0xFF] if m < period else raw[pos + m - period]
                    if rb != raw[pos + m]: break
                    m += 1
                if m > best_len:
                    best_len = m; best_dist = dist
                    if best_len == max_len: break
        if best_len >= 3:
            flush_lit()
            out.append(0x80 | (best_len - 3)); out.append(best_dist)
            for k in range(best_len):
                b = raw[pos + k]; ring[d0] = b; d0 = (d0 + 1) & 0xFF
            pos += best_len
        else:
            b = raw[pos]; lit_buf.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF; pos += 1
            if len(lit_buf) == 127: flush_lit()
    flush_lit(); out.append(0x00)
    return bytes(out)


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


def load_pal1():
    cram = CRAM.read_bytes()
    return [(((struct.unpack_from(">H", cram, (16 + i) * 2)[0] >> 1) & 7) * 36,
             ((struct.unpack_from(">H", cram, (16 + i) * 2)[0] >> 5) & 7) * 36,
             ((struct.unpack_from(">H", cram, (16 + i) * 2)[0] >> 9) & 7) * 36) for i in range(16)]


def main():
    orig_raw = ORIG.read_bytes()
    orig_dec = decomp_lz(orig_raw)
    assert len(orig_dec) == 52132

    pal1 = load_pal1()
    # Pal 1 key colors: 1=(0,0,0) black ink, 5=(72,36,0) dark brown AA, 6=(108,72,36), 7=(144,108,72),
    # 8=(180,144,108), 12=(216,180,144), 11=(252,216,180) parchment cream!

    # Parchment nametable: 0x08C0..0x0BD7 (rows 5..22, cols 1..22, stride 22 words = 44 bytes)
    # Text edit region: screen rows 10..19, screen cols 6..20 (10 rows x 15 cols = 120x80 px)
    # Find ALL tile IDs referenced anywhere in dec1 nametables OUTSIDE our text edit region!
    used_outside = {0}
    # Plane B nametable: 0x0000..0x08BF
    for o in range(0, 0x08C0, 2):
        used_outside.add(struct.unpack_from(">H", orig_dec, o)[0] & 0x7FF)
    # Everything else in 0x08C0..0x10FF EXCEPT our parchment text cells (r=10..19, c=6..20)!
    edit_offsets = set()
    for r in range(10, 20):
        for c in range(6, 21):
            edit_offsets.add(0x08C0 + (r - 5) * 44 + (c - 1) * 2)
    for o in range(0x08C0, 0x1100, 2):
        if o not in edit_offsets:
            used_outside.add(struct.unpack_from(">H", orig_dec, o)[0] & 0x7FF)

    # Tiles used ONLY inside our text edit region!
    edit_only = set()
    for o in edit_offsets:
        t = struct.unpack_from(">H", orig_dec, o)[0] & 0x7FF
        if t not in used_outside:
            edit_only.add(t)
    free_slots = sorted(edit_only)
    print(f"WS_MENU1 parchment text-only reusable tile slots: {len(free_slots)}")

    # Find solid parchment cream tile (all 0xBB)!
    cream_tile = b"\xbb" * 32
    cream_id = None
    for t in used_outside:
        if 0x1100 + (t + 1) * 32 <= len(orig_dec) and orig_dec[0x1100 + t * 32:0x1100 + (t + 1) * 32] == cream_tile:
            cream_id = t
            break
    print(f"Solid parchment cream tile ID: {hex(cream_id) if cream_id is not None else None}")

    # Render each chunky bold letter centered in an 8x16 cell so letters share tiles across
    # all 5 menu items (17 unique letters -> ~34 tiles, well inside 80 reusable slots!)
    S = 4
    bg_rgb = pal1[11]  # (252, 216, 180)
    img_hi = Image.new("RGB", (120 * S, 80 * S), bg_rgb)
    d = ImageDraw.Draw(img_hi)

    font = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 13 * S)
    items = [
        (0,  "SCENARIO"),
        (16, "PROLOGUE"),
        (32, "BONUS"),
        (48, "COPY DATA"),
        (64, "SWAP DATA"),
    ]
    for y0, label in items:
        for i, ch in enumerate(label):
            if ch == " ":
                continue
            bbox = d.textbbox((0, 0), ch, font=font)
            tw = bbox[2] - bbox[0]
            cx = i * 8 * S + (8 * S - tw) // 2 - bbox[0]
            d.text((cx, (y0 + 1) * S), ch, font=font, fill=(0, 0, 0))

    img = img_hi.resize((120, 80), Image.Resampling.LANCZOS)
    px = img.load()

    # Quantize strictly to Pal 1 warm ink-to-parchment ramp!
    ramp = [1, 5, 6, 7, 8, 12, 11]
    grid = [[11] * 120 for _ in range(80)]
    for y in range(80):
        for x in range(120):
            r, g, b = px[x, y]
            best = 11; bd = 10**9
            for idx in ramp:
                pr, pg, pb = pal1[idx]
                dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if dist < bd:
                    bd = dist; best = idx
            grid[y][x] = best

    new_dec = bytearray(orig_dec)
    lookup = {}
    def register(idx: int, td: bytes):
        for hf, vf, var in (
            (0, 0, td),
            (1, 0, hflip_tile(td)),
            (0, 1, vflip_tile(td)),
            (1, 1, vflip_tile(hflip_tile(td))),
        ):
            if var not in lookup:
                lookup[var] = idx | (hf << 11) | (vf << 12)

    if cream_id is not None:
        register(cream_id, cream_tile)

    next_free = 0
    for r in range(10):
        for c in range(15):
            td = bytearray(32)
            for ty in range(8):
                for tx in range(0, 8, 2):
                    td[ty * 4 + (tx >> 1)] = (grid[r * 8 + ty][c * 8 + tx] << 4) | grid[r * 8 + ty][c * 8 + tx + 1]
            td = bytes(td)
            if td in lookup:
                attr = lookup[td]
            else:
                assert next_free < len(free_slots), f"Need more slots! used {next_free}/{len(free_slots)}"
                idx = free_slots[next_free]; next_free += 1
                new_dec[0x1100 + idx * 32:0x1100 + (idx + 1) * 32] = td
                register(idx, td)
                attr = idx
            # Preserve any upper bits? Original parchment nametable stores raw tile+hvflip (no pal bits!)
            off = 0x08C0 + (10 + r - 5) * 44 + (6 + c - 1) * 2
            struct.pack_into(">H", new_dec, off, attr)

    # Zero unused freed slots for cleaner LZ77 compression!
    for idx in free_slots[next_free:]:
        new_dec[0x1100 + idx * 32:0x1100 + (idx + 1) * 32] = cream_tile

    print(f"Used {next_free} / {len(free_slots)} parchment text tile slots!")

    new_comp = comp_lz(bytes(new_dec))
    assert decomp_lz(new_comp) == bytes(new_dec), "WS_MENU1.CNS round-trip failed!"
    print(f"New WS_MENU1.CNS compressed: {len(new_comp)}B (orig={len(orig_raw)}B)")
    assert len(new_comp) <= len(orig_raw), f"Too big: {len(new_comp)} > {len(orig_raw)}"

    padded = new_comp + b"\x00" * (len(orig_raw) - len(new_comp))
    OUT_BIN.write_bytes(padded)
    print(f"Wrote {OUT_BIN} ({len(padded)}B, exact original ISO size!)")

    # Render 2x composite preview of parchment!
    pimg = Image.new("RGB", (22 * 8, 18 * 8), (0, 0, 0))
    ppx = pimg.load()
    for r in range(18):
        for c in range(22):
            w = struct.unpack_from(">H", new_dec, 0x08C0 + r * 44 + c * 2)[0]
            t = w & 0x7FF; hf = (w >> 11) & 1; vf = (w >> 12) & 1
            if t == 0: continue
            base = 0x1100 + t * 32
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(8):
                    sx = 7 - x if hf else x
                    b = new_dec[base + sy * 4 + (sx >> 1)]
                    nib = (b >> 4) if (sx & 1) == 0 else (b & 0xF)
                    if nib: ppx[c * 8 + x, r * 8 + y] = pal1[nib]
    pimg.resize((22 * 16, 18 * 16), Image.Resampling.NEAREST).save(OUT_DIR / "preview_menu1_2x.png")
    print(f"Saved preview to {OUT_DIR / 'preview_menu1_2x.png'}")


if __name__ == "__main__":
    main()
