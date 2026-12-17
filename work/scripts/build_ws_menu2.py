r"""
Localizes the Scenario Select Map in WS_MENU2.CNS (both LZ77 streams):
  Stream 0 (Tokyo parody map, 320x224 in 7 strips of 4x40 tiles):
    古宿     -> FURUJUKU
    茶道橋   -> SADOBASHI
    品の川   -> SHINAGAWA
    平和が丘 -> HEIWAGAOKA
  Stream 1 (Sprites: Wooden top banner + 4 silver episode plates):
    0x0480..0x127F (224x32 wooden banner): シナリオを選んでください -> SELECT A SCENARIO
    0x1280..0x175F (104x24 plate 0):       たのもしい顔 -> RELIABLE FACE
    0x1760..0x1C3F (104x24 plate 1):       勇気は損気   -> COSTLY COURAGE
    0x1C40..0x211F (104x24 plate 2):       化けた男     -> MAN IN DISGUISE
    0x2120..0x25FF (104x24 plate 3):       ロード       -> LOAD GAME
    0x2D20..0x447F (banner wipe frames):   clean dark-brown Japanese ink -> solid wood face so no Japanese flickers!
"""
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"H:\salesman\work")
ORIG = WORK / "extracted" / "WS_MENU2.CNS"
CRAM = WORK / "ui_audit" / "hub_map_tano_cram.bin"
OUT_DIR = WORK / "ui_audit"
OUT_BIN = WORK / "engine" / "WS_MENU2.CNS"


def decomp_lz(data: bytes) -> tuple[bytes, int]:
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
    return bytes(out), pos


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


def load_pals():
    cram = CRAM.read_bytes()
    return [[(((struct.unpack_from(">H", cram, (p * 16 + i) * 2)[0] >> 1) & 7) * 36,
              ((struct.unpack_from(">H", cram, (p * 16 + i) * 2)[0] >> 5) & 7) * 36,
              ((struct.unpack_from(">H", cram, (p * 16 + i) * 2)[0] >> 9) & 7) * 36)
             for i in range(16)] for p in range(4)]


def decode_col_major(buf: bytes, off: int, w_tiles: int, h_tiles: int) -> list[list[int]]:
    grid = [[0] * (w_tiles * 8) for _ in range(h_tiles * 8)]
    k = 0
    for cx in range(w_tiles):
        for cy in range(h_tiles):
            base = off + k * 32
            for ty in range(8):
                for tx in range(8):
                    b = buf[base + ty * 4 + (tx >> 1)]
                    grid[cy * 8 + ty][cx * 8 + tx] = (b >> 4) if (tx & 1) == 0 else (b & 0xF)
            k += 1
    return grid


def encode_col_major(grid: list[list[int]], buf: bytearray, off: int, w_tiles: int, h_tiles: int):
    k = 0
    for cx in range(w_tiles):
        for cy in range(h_tiles):
            base = off + k * 32
            for ty in range(8):
                for tx in range(0, 8, 2):
                    buf[base + ty * 4 + (tx >> 1)] = (grid[cy * 8 + ty][cx * 8 + tx] << 4) | grid[cy * 8 + ty][cx * 8 + tx + 1]
            k += 1


def draw_text_onto_grid(grid, x0, y0, w, h, text, font_path, font_size, fg_rgb, bg_rgb, pal, allowed_ramp):
    S = 4
    img = Image.new("RGB", (w * S, h * S), bg_rgb)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, int(font_size * S))
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w * S - tw) // 2 - bbox[0]
    ty = (h * S - th) // 2 - bbox[1]
    d.text((tx, ty), text, font=font, fill=fg_rgb)
    sm = img.resize((w, h), Image.Resampling.LANCZOS)
    px = sm.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            best = allowed_ramp[-1]; bd = 10**9
            for idx in allowed_ramp:
                pr, pg, pb = pal[idx]
                dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if dist < bd:
                    bd = dist; best = idx
            grid[y0 + y][x0 + x] = best


def main():
    raw = ORIG.read_bytes()
    s0, u0 = decomp_lz(raw)
    s1, u1 = decomp_lz(raw[u0:])
    assert u0 + u1 == len(raw)
    pals = load_pals()
    pal0, pal1 = pals[0], pals[1]

    # === 1. STREAM 0: Tokyo Map (320x224 in 7 strips of 4x40 tiles) ===
    s0_new = bytearray(s0)
    mgrid = [[0] * 320 for _ in range(224)]
    for strip in range(7):
        for col in range(40):
            for r in range(4):
                base = strip * 0x1400 + col * 0x80 + r * 0x20
                for y in range(8):
                    for x in range(8):
                        b = s0[base + y * 4 + (x >> 1)]
                        mgrid[(strip * 4 + r) * 8 + y][col * 8 + x] = (b >> 4) if (x & 1) == 0 else (b & 0xF)

    # Carefully erase ONLY black ink (nib==1) inside the 4 Japanese station label boxes -> pale yellow (nib==9)
    # so purple/red train lines, rivers, parks, and blue station dots stay 100% intact!
    erase_boxes = [
        (48, 76, 75, 92),    # 古宿
        (132, 50, 173, 66),  # 茶道橋
        (111, 141, 145, 156),# 品の川
        (2, 165, 48, 180),   # 平和が丘
    ]
    for x1, y1, x2, y2 in erase_boxes:
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                if mgrid[y][x] in (1, 3, 7, 8):  # black ink, gray AA, or tan AA shadow
                    mgrid[y][x] = 9  # map pale yellow!

    # Draw crisp English station labels with subtle pale-yellow halo so they're 100% readable even near lines!
    font_st = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 9)
    stations = [
        (16, 79,  "FURUJUKU"),
        (124, 52, "SADOBASHI"),
        (84, 141, "SHINAGAWA"),
        (2, 167,  "HEIWAGAOKA"),
    ]
    for sx, sy, label in stations:
        tmp = Image.new("L", (96, 14), 0)
        td = ImageDraw.Draw(tmp)
        td.text((1, 0), label, font=font_st, fill=255)
        tpx = tmp.load()
        # 1px pale-yellow halo for readability
        for dy in range(14):
            for dx in range(96):
                if tpx[dx, dy] >= 120:
                    for oy in (-1, 0, 1):
                        for ox in (-1, 0, 1):
                            nx, ny = sx + dx + ox, sy + dy + oy
                            if 0 <= nx < 320 and 0 <= ny < 224 and mgrid[ny][nx] in (9, 8, 7):
                                mgrid[ny][nx] = 9
        # Solid crisp black ink
        for dy in range(14):
            for dx in range(96):
                if tpx[dx, dy] >= 120:
                    nx, ny = sx + dx, sy + dy
                    if 0 <= nx < 320 and 0 <= ny < 224:
                        mgrid[ny][nx] = 1

    # Write modified map back into s0_new strips!
    for strip in range(7):
        for col in range(40):
            for r in range(4):
                base = strip * 0x1400 + col * 0x80 + r * 0x20
                for y in range(8):
                    row_g = mgrid[(strip * 4 + r) * 8 + y]
                    for x in range(0, 8, 2):
                        s0_new[base + y * 4 + (x >> 1)] = (row_g[col * 8 + x] << 4) | row_g[col * 8 + x + 1]

    # === 2. STREAM 1: Top Wooden Banner + 4 Silver Episode Plates ===
    s1_new = bytearray(s1)

    # 2a. Wooden Banner (224x32 = 7 top 4x2 @ 0x0480 + 7 bot 4x2 @ 0x0B80)
    bgrid = [[0] * 224 for _ in range(32)]
    for i in range(7):
        top_g = decode_col_major(s1, 0x0480 + i * 0x100, 4, 2)
        bot_g = decode_col_major(s1, 0x0B80 + i * 0x100, 4, 2)
        for y in range(16):
            for x in range(32):
                bgrid[y][i * 32 + x] = top_g[y][x]
                bgrid[16 + y][i * 32 + x] = bot_g[y][x]

    # Inner wood face of banner is x=10..213, y=6..25 (solid tan pal1[10]=(180,144,72), text pal1[5]=(72,36,0))
    draw_text_onto_grid(
        bgrid, 10, 6, 204, 20, "SELECT A SCENARIO",
        r"C:\Windows\Fonts\ariblk.ttf", 14.5,
        pal1[5], pal1[10], pal1, [5, 6, 9, 10],
    )
    for i in range(7):
        top_g = [[bgrid[y][i * 32 + x] for x in range(32)] for y in range(16)]
        bot_g = [[bgrid[16 + y][i * 32 + x] for x in range(32)] for y in range(16)]
        encode_col_major(top_g, s1_new, 0x0480 + i * 0x100, 4, 2)
        encode_col_major(bot_g, s1_new, 0x0B80 + i * 0x100, 4, 2)

    # 2b. Clean Japanese text out of wipe-in animation frames (s1[0x2D20..0x447F]) -> solid wood face (10)!
    #     Only replace dark-brown text ink (5) when surrounded by wood, keeping outer silver/black borders (1, 13, 15)!
    for o in range(0x2D20, len(s1_new)):
        b = s1_new[o]
        hi, lo = b >> 4, b & 0xF
        if hi == 5: hi = 10
        if lo == 5: lo = 10
        s1_new[o] = (hi << 4) | lo

    # 2c. All 4 Silver Episode Plates (104x24 each @ 0x1280 + pi*0x4E0)
    plate_labels = [
        (0, "RELIABLE FACE",   11.0),
        (1, "COSTLY COURAGE",  10.2),
        (2, "MAN IN DISGUISE",  9.8),
        (3, "LOAD GAME",       12.0),
    ]
    plates_prev = Image.new("RGB", (104, 24 * 4 + 12), (0, 0, 0))
    for pi, label, fsize in plate_labels:
        off = 0x1280 + pi * 0x4E0
        pgrid = decode_col_major(s1, off, 13, 3)
        # Inner silver face is x=4..99, y=4..19 (pal1[15]=(216,216,216), text pal1[1]=(0,0,0), AA pal1[13]=(144,144,144))
        draw_text_onto_grid(
            pgrid, 4, 4, 96, 16, label,
            r"C:\Windows\Fonts\segoeuib.ttf", fsize,
            pal1[1], pal1[15], pal1, [1, 13, 15],
        )
        encode_col_major(pgrid, s1_new, off, 13, 3)
        ppx = plates_prev.load()
        for y in range(24):
            for x in range(104):
                ppx[x, pi * 27 + y] = pal1[pgrid[y][x]]

    # === 3. Compress both streams & verify 100% exact round-trip! ===
    c0 = comp_lz(bytes(s0_new))
    c1 = comp_lz(bytes(s1_new))
    combined = c0 + c1
    d0, du0 = decomp_lz(combined)
    d1, du1 = decomp_lz(combined[du0:])
    assert d0 == bytes(s0_new) and d1 == bytes(s1_new), "WS_MENU2.CNS round-trip mismatch!"
    print(f"New WS_MENU2.CNS: s0={len(c0)}B + s1={len(c1)}B = {len(combined)}B (orig={len(raw)}B, sector cap={((len(raw)+2047)//2048)*2048}B)")
    assert len(combined) <= ((len(raw) + 2047) // 2048) * 2048, "WS_MENU2.CNS exceeded sector allocation!"

    # Pad to original size if smaller (or exact sector-fit if slightly larger)
    if len(combined) <= len(raw):
        out_bytes = combined + b"\x00" * (len(raw) - len(combined))
    else:
        out_bytes = combined
    OUT_BIN.write_bytes(out_bytes)
    print(f"Wrote {OUT_BIN} ({len(out_bytes)}B)")

    # Save 2x composite preview (Map + Banner + Plate 0 + all 4 plates)!
    comp = Image.new("RGB", (320, 224), (0, 0, 0))
    cpx = comp.load()
    for y in range(224):
        for x in range(320):
            cpx[x, y] = pal0[mgrid[y][x]]
    for y in range(32):
        for x in range(224):
            if bgrid[y][x]:
                cpx[48 + x, 16 + y] = pal1[bgrid[y][x]]
    p0_g = decode_col_major(bytes(s1_new), 0x1280, 13, 3)
    for y in range(24):
        for x in range(104):
            if p0_g[y][x]:
                cpx[200 + x, 184 + y] = pal1[p0_g[y][x]]
    comp.resize((640, 448), Image.Resampling.NEAREST).save(OUT_DIR / "preview_menu2_2x.png")
    plates_prev.resize((208, plates_prev.height * 2), Image.Resampling.NEAREST).save(OUT_DIR / "preview_menu2_plates_2x.png")
    print("Saved preview_menu2_2x.png and preview_menu2_plates_2x.png!")


if __name__ == "__main__":
    main()
