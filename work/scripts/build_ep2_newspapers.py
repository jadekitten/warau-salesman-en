"""
Localizes the Episode 2 (Costly Courage / Yukiko) newspaper headlines in:
  - KIJI_1.CNS:   "MODERN-DAY KNIGHT! THUG DEFEATED" / "Illustrator Rescues Woman"
  - YS_KIJI7.CNS: "STRIKE OUT ON THIEF!!" / '"I just threw it!"' / "Star Young Pitcher's Catch" / "Tag-Team Robbers"
  - YS_KIJI8.CNS: "STRIKE OUT ON THIEF!!" / '"I just threw it!"' / "Star Young Pitcher's Catch" / "Unlucky Illustrator Caught in Crossfire!"
Uses Compile LZ77 (init_lit1=False) and verifies size <= original & 100% bit-exact round-trip!
"""
import struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_bram_screen import comp_lz
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\final_leftovers")

F_BANNER = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 26)
F_BANNER_SM = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 22)
F_SUB    = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 16)
F_VERT   = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 13)


def draw_box_text(grid, x0, y0, x1, y1, text, font, fg_nib, bg_nib, align="center"):
    w, h = x1 - x0, y1 - y0
    # Fill box with bg_nib
    for y in range(y0, y1):
        for x in range(x0, x1):
            grid[y][x] = bg_nib
    im = Image.new("1", (w, h), 0)
    dr = ImageDraw.Draw(im)
    bbox = dr.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (w - tw) // 2 - bbox[0] if align == "center" else 2 - bbox[0]
    ty = (h - th) // 2 - bbox[1]
    dr.text((tx, ty), text, fill=1, font=font)
    px = im.load()
    for y in range(h):
        for x in range(w):
            if px[x, y]:
                grid[y0 + y][x0 + x] = fg_nib


def decode_map_screen(dec, map_off=0, tile_off=0x8C0):
    ws = struct.unpack(">1120H", dec[map_off : map_off + 2240])
    grid = [[0]*320 for _ in range(224)]
    for r in range(28):
        for c in range(40):
            w = ws[r*40 + c]
            tid = w & 0x7FF
            hf, vf = (w >> 11) & 1, (w >> 12) & 1
            toff = tile_off + tid * 32
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(4):
                    b = dec[toff + sy*4 + x]
                    x0 = (7 - x*2) if hf else x*2
                    x1 = (7 - (x*2 + 1)) if hf else x*2 + 1
                    grid[r*8 + y][c*8 + x0] = b >> 4
                    grid[r*8 + y][c*8 + x1] = b & 0xF
    return grid, ws


def encode_map_screen_in_place(dec, grid, orig_ws, map_off=0, tile_off=0x8C0, max_tids=None, changed_rect_rows=None):
    """Re-tileize modified regions into freed tile slots (or all slots <= max_tids), preserving untouched art!"""
    if max_tids is None:
        max_tids = max(w & 0x7FF for w in orig_ws) + 1
    # Keep tiles used OUTSIDE changed_rect_rows pinned at original IDs!
    pinned = set()
    for r in range(28):
        for c in range(40):
            if changed_rect_rows is None or not changed_rect_rows(r, c):
                pinned.add(orig_ws[r*40 + c] & 0x7FF)
    free_ids = [t for t in range(1, max_tids) if t not in pinned]
    # Cache existing pinned tiles for deduplication too!
    tile_cache = {}
    for t in pinned:
        tile_cache[bytes(dec[tile_off + t*32 : tile_off + (t+1)*32])] = t

    new_ws = list(orig_ws)
    for r in range(28):
        for c in range(40):
            if changed_rect_rows is not None and not changed_rect_rows(r, c):
                continue
            tb = bytearray(32)
            for y in range(8):
                for x in range(4):
                    tb[y*4 + x] = (grid[r*8 + y][c*8 + x*2] << 4) | grid[r*8 + y][c*8 + x*2 + 1]
            tb = bytes(tb)
            if tb in tile_cache:
                tid = tile_cache[tb]
            else:
                assert free_ids, f"Out of free tiles at ({r},{c})!"
                tid = free_ids.pop(0)
                dec[tile_off + tid*32 : tile_off + (tid+1)*32] = tb
                tile_cache[tb] = tid
            pal_bits = orig_ws[r*40 + c] & 0xE000
            new_ws[r*40 + c] = pal_bits | tid
    for i, w in enumerate(new_ws):
        struct.pack_into(">H", dec, map_off + i*2, w)
    return len(free_ids)


def save_preview(grid, path):
    im = Image.new("RGB", (320, 224))
    px = im.load()
    for y in range(224):
        for x in range(320):
            v = grid[y][x] * 17
            px[x, y] = (v, v, v)
    im.save(path)


# === 1. KIJI_1.CNS ===
orig_k1 = (EXT / "KIJI_1.CNS").read_bytes()
dec_k1 = bytearray(lz77_decomp(orig_k1, False))
grid_k1, ws_k1 = decode_map_screen(dec_k1, 0, 0x8C0)
# Sample banner & paper bg/fg nibbles from grid_k1!
paper_bg = grid_k1[48][8]   # paper background
ink_fg   = min(grid_k1[16][x] for x in range(16, 300))  # black ink
banner_bg = grid_k1[4][16]  # banner gray bar
print(f"KIJI_1 nibs: paper={paper_bg}, banner={banner_bg}, ink={ink_fg}")
draw_box_text(grid_k1, 8, 2, 312, 32, "MODERN KNIGHT STOPS THUG!", F_BANNER_SM, ink_fg, banner_bg)
draw_box_text(grid_k1, 24, 34, 296, 62, "Illustrator Rescues Woman", F_SUB, ink_fg, paper_bg)
rem = encode_map_screen_in_place(dec_k1, grid_k1, ws_k1, 0, 0x8C0, changed_rect_rows=lambda r, c: r < 8)
comp_k1 = comp_lz(bytes(dec_k1))
print(f"KIJI_1.CNS: rem_tiles={rem}, comp={len(comp_k1)}B vs orig={len(orig_k1)}B (margin {len(orig_k1)-len(comp_k1):+d}B)")
assert len(comp_k1) <= len(orig_k1)
pad_k1 = comp_k1 + b"\x00" * (len(orig_k1) - len(comp_k1))
assert lz77_decomp(pad_k1, False) == bytes(dec_k1)
(ENG / "KIJI_1.CNS").write_bytes(pad_k1)
save_preview(grid_k1, OUT / "preview_en_KIJI_1.png")

# === 2. YS_KIJI7.CNS (Screen 1 map+tiles at 0x0000..0x657F) ===
orig_k7 = (EXT / "YS_KIJI7.CNS").read_bytes()
dec_k7 = bytearray(lz77_decomp(orig_k7, False))
grid_k7, ws_k7 = decode_map_screen(dec_k7, 0, 0x8C0)
bar_bg = grid_k7[12][12]    # dark bar box
bar_fg = max(grid_k7[24][x] for x in range(16, 300))  # light text in dark bar
p7_bg  = grid_k7[56][120]   # paper bg
p7_fg  = min(grid_k7[64][x] for x in range(140, 290))  # black ink
print(f"YS_KIJI7 nibs: bar=({bar_bg},{bar_fg}) paper=({p7_bg},{p7_fg})")
draw_box_text(grid_k7, 10, 10, 302, 46, "STRIKE OUT ON THIEF!!", F_BANNER, bar_fg, bar_bg)
draw_box_text(grid_k7, 124, 52, 312, 74, '"I just threw it!"', F_SUB, p7_fg, p7_bg)
draw_box_text(grid_k7, 124, 74, 312, 96, "Young Ace's Big Catch", F_SUB, p7_fg, p7_bg)
# Left column headline (x=56..112, y=128..224): Tag-Team Robbers!
draw_box_text(grid_k7, 52, 130, 112, 152, "Tag-Team", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k7, 52, 152, 112, 174, "Robbers", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k7, 52, 174, 112, 196, "Nabbed!", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k7, 52, 196, 112, 224, "", F_VERT, p7_fg, p7_bg)
rem7 = encode_map_screen_in_place(dec_k7, grid_k7, ws_k7, 0, 0x8C0,
    changed_rect_rows=lambda r, c: (r < 6) or (6 <= r < 12 and c >= 15) or (r >= 16 and 6 <= c < 14))
comp_k7 = comp_lz(bytes(dec_k7))
print(f"YS_KIJI7.CNS: rem_tiles={rem7}, comp={len(comp_k7)}B vs orig={len(orig_k7)}B (margin {len(orig_k7)-len(comp_k7):+d}B)")
assert len(comp_k7) <= len(orig_k7)
pad_k7 = comp_k7 + b"\x00" * (len(orig_k7) - len(comp_k7))
assert lz77_decomp(pad_k7, False) == bytes(dec_k7)
(ENG / "YS_KIJI7.CNS").write_bytes(pad_k7)
save_preview(grid_k7, OUT / "preview_en_YS_KIJI7.png")

# === 3. YS_KIJI8.CNS (Screen 1 raw 4-tile strips 0x0000..0x8BFF!) ===
orig_k8 = (EXT / "YS_KIJI8.CNS").read_bytes()
dec_k8 = bytearray(lz77_decomp(orig_k8, False))
grid_k8 = [[0]*320 for _ in range(224)]
for strip in range(7):
    for col in range(40):
        for r in range(4):
            base = strip*0x1400 + col*0x80 + r*0x20
            for y in range(8):
                for x in range(4):
                    b = dec_k8[base + y*4 + x]
                    grid_k8[(strip*4+r)*8 + y][col*8 + x*2]     = b >> 4
                    grid_k8[(strip*4+r)*8 + y][col*8 + x*2 + 1] = b & 0xF
draw_box_text(grid_k8, 10, 10, 302, 46, "STRIKE OUT ON THIEF!!", F_BANNER, bar_fg, bar_bg)
draw_box_text(grid_k8, 124, 52, 312, 74, '"I just threw it!"', F_SUB, p7_fg, p7_bg)
draw_box_text(grid_k8, 124, 74, 312, 96, "Young Ace's Big Catch", F_SUB, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 56, 110, 82, "Unlucky", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 82, 110, 108, "Artist", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 108, 110, 134, "Caught", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 134, 110, 160, "in the", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 160, 110, 186, "Middle!", F_VERT, p7_fg, p7_bg)
draw_box_text(grid_k8, 56, 186, 110, 224, "", F_VERT, p7_fg, p7_bg)
for strip in range(7):
    for col in range(40):
        for r in range(4):
            base = strip*0x1400 + col*0x80 + r*0x20
            for y in range(8):
                for x in range(4):
                    dec_k8[base + y*4 + x] = (grid_k8[(strip*4+r)*8 + y][col*8 + x*2] << 4) | grid_k8[(strip*4+r)*8 + y][col*8 + x*2 + 1]
comp_k8 = comp_lz(bytes(dec_k8))
print(f"YS_KIJI8.CNS: comp={len(comp_k8)}B vs orig={len(orig_k8)}B (margin {len(orig_k8)-len(comp_k8):+d}B)")
assert len(comp_k8) <= len(orig_k8)
pad_k8 = comp_k8 + b"\x00" * (len(orig_k8) - len(comp_k8))
assert lz77_decomp(pad_k8, False) == bytes(dec_k8)
(ENG / "YS_KIJI8.CNS").write_bytes(pad_k8)
save_preview(grid_k8, OUT / "preview_en_YS_KIJI8.png")
print("ALL 3 NEWSPAPERS BUILT & VERIFIED!")
