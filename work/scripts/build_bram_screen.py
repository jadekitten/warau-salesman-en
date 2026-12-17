r"""
Translates both Sega Mega-CD Backup RAM screens in SKYDIVER.DAT:
  - Screen 1 (0x0000..0x08BF): Internal Backup RAM is not formatted
  - Screen 2 (0x09A0..0x125F): Not enough free space in Internal Backup RAM
Preserves:
  - Both Moguro hat-tipping portraits (100% pinned at original tile IDs)
  - Both YES / NO buttons & highlight stamp tables (0x08C0..0x099F, 0x1260..0x133F, 100% pinned!)
Replaces all Japanese text on both screens with crisp 8x16 pure-white English text
using freed kanji tile slots (<= 263 available), then recompresses with Compile's exact
256-byte ring-buffer LZ77 codec (init_lit1=False) and verifies 100% bit-exact round-trip.
"""
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"H:\salesman\work")
ORIG_SKY = WORK / "extracted" / "SKYDIVER.DAT"
CRAM_PATH = WORK / "bram_inspect" / "bram_f1550_cram.bin"
OUT_DIR = WORK / "bram_inspect"
OUT_SKY = WORK / "engine" / "SKYDIVER.DAT"


def decomp_lz(data: bytes) -> bytes:
    ring = bytearray(256)
    d0 = 0
    out = bytearray()
    pos = 0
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


def comp_lz(raw: bytes) -> bytes:
    """Greedy 256-byte ring-buffer LZ77 compressor (init_lit1=False, matches SKYDIVER.DAT)."""
    n = len(raw)
    out = bytearray()
    ring = bytearray(256)
    d0 = 0
    pos = 0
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
        best_len = 0
        best_dist = 0
        max_len = min(130, n - pos)
        if max_len >= 3 and pos > 0:
            max_dist = min(256, pos)
            target0 = raw[pos]
            for dist in range(max_dist):
                start = (d0 - dist - 1) & 0xFF
                if ring[start] != target0:
                    continue
                m = 0
                period = dist + 1
                while m < max_len:
                    rb = ring[(start + m) & 0xFF] if m < period else raw[pos + m - period]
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
    out.append(0x00)
    return bytes(out)


def load_pal0():
    cram = CRAM_PATH.read_bytes()
    return [(((struct.unpack_from(">H", cram, i * 2)[0] >> 1) & 7) * 36,
             ((struct.unpack_from(">H", cram, i * 2)[0] >> 5) & 7) * 36,
             ((struct.unpack_from(">H", cram, i * 2)[0] >> 9) & 7) * 36) for i in range(16)]


def make_8x16_glyph(ch: str, font: ImageFont.FreeTypeFont) -> tuple[bytes, bytes]:
    """Renders a crisp 8x16 1-color (white=15 on transparent/blue=0) glyph as (top_8x8, bot_8x8) 4bpp tiles."""
    img = Image.new("L", (8, 16), 0)
    d = ImageDraw.Draw(img)
    if ch != " ":
        bbox = d.textbbox((0, 0), ch, font=font)
        tw = bbox[2] - bbox[0]
        # Center horizontally in 8px cell, keep consistent baseline
        x = (8 - tw) // 2 - bbox[0]
        d.text((x, 1), ch, font=font, fill=255)
    px = img.load()

    def encode_half(y0: int) -> bytes:
        buf = bytearray(32)
        for y in range(8):
            for x in range(0, 8, 2):
                p0 = 15 if px[x, y0 + y] >= 112 else 0
                p1 = 15 if px[x + 1, y0 + y] >= 112 else 0
                buf[y * 4 + (x >> 1)] = (p0 << 4) | p1
        return bytes(buf)

    return encode_half(0), encode_half(8)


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


def make_box_tiles() -> dict[str, bytes]:
    """Creates crisp 1px rounded white border tiles matching the original prompt box (rows 17..22, cols 3..27)."""
    def from_rows(rows_str: list[str]) -> bytes:
        buf = bytearray(32)
        for y in range(8):
            for x in range(0, 8, 2):
                p0 = 15 if rows_str[y][x] == "#" else 0
                p1 = 15 if rows_str[y][x + 1] == "#" else 0
                buf[y * 4 + (x >> 1)] = (p0 << 4) | p1
        return bytes(buf)

    return {
        "tl": from_rows([
            "........",
            "........",
            "........",
            ".....###",
            "....#...",
            "...#....",
            "...#....",
            "...#....",
        ]),
        "top": from_rows([
            "........",
            "........",
            "........",
            "########",
            "........",
            "........",
            "........",
            "........",
        ]),
        "left": from_rows([
            "...#....",
            "...#....",
            "...#....",
            "...#....",
            "...#....",
            "...#....",
            "...#....",
            "...#....",
        ]),
    }


def render_map_preview(dec: bytes, m_off: int, pal: list[tuple[int, int, int]]) -> Image.Image:
    img = Image.new("RGB", (320, 224), pal[0])
    px = img.load()
    for r in range(28):
        for c in range(40):
            w = struct.unpack_from(">H", dec, m_off + (r * 40 + c) * 2)[0]
            t = w & 0x7FF; hf = (w >> 11) & 1; vf = (w >> 12) & 1
            base = 0x1340 + t * 32
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(8):
                    sx = 7 - x if hf else x
                    b = dec[base + sy * 4 + (sx >> 1)]
                    nib = (b >> 4) if (sx & 1) == 0 else (b & 0xF)
                    px[c * 8 + x, r * 8 + y] = pal[nib]
    return img


def main():
    pal = load_pal0()
    orig_raw = ORIG_SKY.read_bytes()
    orig_dec = decomp_lz(orig_raw)
    assert len(orig_dec) == 18656

    # Verify codec round-trip on original SKYDIVER.DAT!
    rt = comp_lz(orig_dec)
    assert decomp_lz(rt) == orig_dec, "Original SKYDIVER.DAT round-trip failed!"
    print(f"Codec round-trip OK! Original={len(orig_raw)}B, re-compressed={len(rt)}B")

    total_tiles = (len(orig_dec) - 0x1340) // 32
    assert total_tiles == 429

    # 1. Identify pinned tiles (blank 0 + YES/NO stamp tables + Moguro portraits)
    #    Screen 1 Moguro: rows 15..25, cols 28..39
    #    Screen 2 Moguro: rows 16..25, cols 28..39
    pinned = {0}
    for off in list(range(0x08C0, 0x09A0, 2)) + list(range(0x1260, 0x1340, 2)):
        pinned.add(struct.unpack_from(">H", orig_dec, off)[0] & 0x7FF)
    for m_off, mog_r0 in ((0x0000, 15), (0x09A0, 16)):
        for r in range(28):
            for c in range(40):
                if (r >= mog_r0 and c >= 28) or (r >= 23 and c < 28):
                    pinned.add(struct.unpack_from(">H", orig_dec, m_off + (r * 40 + c) * 2)[0] & 0x7FF)

    free_slots = [t for t in range(total_tiles) if t not in pinned]
    print(f"Pinned tiles: {len(pinned)}, Free slots: {len(free_slots)}")

    # Build new decompressed image starting from orig_dec
    new_dec = bytearray(orig_dec)

    # Clear Japanese text regions on both maps (keeping Moguro & YES/NO untouched!)
    for m_off, mog_r0 in ((0x0000, 15), (0x09A0, 16)):
        for r in range(28):
            for c in range(40):
                if (r >= mog_r0 and c >= 28) or (r >= 23 and c < 28):
                    continue
                struct.pack_into(">H", new_dec, m_off + (r * 40 + c) * 2, 0x0000)

    # Tile allocator using free_slots with H/V flip deduplication!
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

    register(0, b"\x00" * 32)
    # Zero all free slots initially
    for slot in free_slots:
        new_dec[0x1340 + slot * 32:0x1340 + (slot + 1) * 32] = b"\x00" * 32

    next_free = 0
    def alloc_tile(td: bytes) -> int:
        nonlocal next_free
        if td in lookup:
            return lookup[td]
        assert next_free < len(free_slots), "Ran out of free tile slots in SKYDIVER.DAT!"
        idx = free_slots[next_free]
        next_free += 1
        new_dec[0x1340 + idx * 32:0x1340 + (idx + 1) * 32] = td
        register(idx, td)
        return idx

    # Load crisp narrow monospace/clean TrueType font for 8x16 cells
    font = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 13)

    glyph_cache = {}
    def draw_text_line(m_off: int, row: int, col: int, text: str):
        for i, ch in enumerate(text):
            if ch == " ":
                continue
            if ch not in glyph_cache:
                t_top, t_bot = make_8x16_glyph(ch, font)
                glyph_cache[ch] = (alloc_tile(t_top), alloc_tile(t_bot))
            a_top, a_bot = glyph_cache[ch]
            c = col + i
            assert 0 <= c < 40 and 0 <= row < 27
            struct.pack_into(">H", new_dec, m_off + (row * 40 + c) * 2, a_top)
            struct.pack_into(">H", new_dec, m_off + ((row + 1) * 40 + c) * 2, a_bot)

    def draw_prompt_box(m_off: int):
        bt = make_box_tiles()
        a_tl = alloc_tile(bt["tl"])
        a_tr = alloc_tile(hflip_tile(bt["tl"]))
        a_bl = alloc_tile(vflip_tile(bt["tl"]))
        a_br = alloc_tile(vflip_tile(hflip_tile(bt["tl"])))
        a_top = alloc_tile(bt["top"])
        a_bot = alloc_tile(vflip_tile(bt["top"]))
        a_left = alloc_tile(bt["left"])
        a_right = alloc_tile(hflip_tile(bt["left"]))

        # Exact original box coords: rows 17..22, cols 3..27
        struct.pack_into(">H", new_dec, m_off + (17 * 40 + 3) * 2, a_tl)
        struct.pack_into(">H", new_dec, m_off + (17 * 40 + 27) * 2, a_tr)
        struct.pack_into(">H", new_dec, m_off + (22 * 40 + 3) * 2, a_bl)
        struct.pack_into(">H", new_dec, m_off + (22 * 40 + 27) * 2, a_br)
        for c in range(4, 27):
            struct.pack_into(">H", new_dec, m_off + (17 * 40 + c) * 2, a_top)
            struct.pack_into(">H", new_dec, m_off + (22 * 40 + c) * 2, a_bot)
        for r in range(18, 22):
            struct.pack_into(">H", new_dec, m_off + (r * 40 + 3) * 2, a_left)
            struct.pack_into(">H", new_dec, m_off + (r * 40 + 27) * 2, a_right)

        # Prompt text inside box (cols 4..26 = 23 chars wide, rows 18..21 = 2 lines of 8x16!)
        draw_text_line(m_off, 18, 4, "You can't save data.")
        draw_text_line(m_off, 20, 4, "Start the game anyway?")

    # === SCREEN 1 (0x0000): Internal Backup RAM Not Formatted ===
    # Rows 2..14, cols 2..37 (36 chars/line)
    s1_lines = [
        (2,  2, "Internal Backup RAM is not"),
        (4,  2, "formatted."),
        (7,  2, "To save, return to the Control"),
        (9,  2, "Panel and format it in OPTION."),
        (12, 2, "* 36 free blocks are required."),
    ]
    for r, c, txt in s1_lines:
        draw_text_line(0x0000, r, c, txt)
    draw_prompt_box(0x0000)

    # === SCREEN 2 (0x09A0): Not Enough Free Space ===
    # Rows 2..15, cols 2..37 (36 chars/line)
    s2_lines = [
        (2,  2, "Not enough free space in"),
        (4,  2, "Internal Backup RAM."),
        (7,  2, "To save, delete files in the"),
        (9,  2, "OPTION menu or copy them to a"),
        (11, 2, "RAM Cartridge, then restart."),
        (13, 2, "* 36 free blocks are required."),
    ]
    for r, c, txt in s2_lines:
        draw_text_line(0x09A0, r, c, txt)
    draw_prompt_box(0x09A0)

    print(f"Allocated {next_free} / {len(free_slots)} free tile slots for both English screens!")

    # Compress and verify 100% bit-exact round-trip!
    new_comp = comp_lz(bytes(new_dec))
    assert decomp_lz(new_comp) == bytes(new_dec), "New SKYDIVER.DAT round-trip failed!"
    print(f"New SKYDIVER.DAT compressed: {len(new_comp)}B (orig={len(orig_raw)}B, sector cap=8192B)")
    assert len(new_comp) <= len(orig_raw), f"Compressed size {len(new_comp)} > orig {len(orig_raw)}"

    padded = new_comp + b"\x00" * (len(orig_raw) - len(new_comp))
    OUT_SKY.parent.mkdir(parents=True, exist_ok=True)
    OUT_SKY.write_bytes(padded)
    print(f"Wrote {OUT_SKY} ({len(padded)} bytes, exact original ISO size!)")

    # Save 2x visual previews of both screens!
    p1 = render_map_preview(bytes(new_dec), 0x0000, pal)
    p2 = render_map_preview(bytes(new_dec), 0x09A0, pal)
    p1.resize((640, 448), Image.Resampling.NEAREST).save(OUT_DIR / "preview_bram1_2x.png")
    p2.resize((640, 448), Image.Resampling.NEAREST).save(OUT_DIR / "preview_bram2_2x.png")
    print(f"Saved previews to {OUT_DIR}")


if __name__ == "__main__":
    main()
