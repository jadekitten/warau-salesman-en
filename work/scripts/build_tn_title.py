"""
Localizes Episode 1 (Reliable Face) title card in TN_OPEN0.TSK:
  たのもしい顔 -> RELIABLE FACE
Tiles: 0x0F820..0x10F5F (186 tiles, tid 1..185; tid 1 = solid bg nib 1)
Tilemap: 0x12B8E (40x28 = 2240 bytes)
"""
import struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_title_screen import comp_wsttl
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\remaining_ui")

orig = (EXT / "TN_OPEN0.TSK").read_bytes()
dec = bytearray(lz77_decomp(orig, True))

# Check exact nibbles used in original title card tiles (0xF820..0x10F5F)
hist = [0] * 16
for b in dec[0xF820:0x10F60]:
    hist[b >> 4] += 1
    hist[b & 0xF] += 1
print("Original TN title card nibble histogram:", {i: hist[i] for i in range(16) if hist[i]})
# Check tile 1 (blank background)
print("Tile 1 first 8 bytes:", dec[0xF820 + 32 : 0xF820 + 40].hex())
# Check palette bits on 0x12B8E
ws = struct.unpack(">1120H", dec[0x12B8E:0x12B8E+2240])
print("Unique upper bits in 0x12B8E:", set(w & 0xF800 for w in ws))

# Render bold 320x224 title "RELIABLE FACE" with exact matching soft glow (nibs 1, 2, 3, 4, 5, 15)!
W, H = 320, 224
mask = Image.new("L", (W, H), 0)
dr = ImageDraw.Draw(mask)
font = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 44)
text = "RELIABLE FACE"
bbox = dr.textbbox((0, 0), text, font=font)
tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
tx = (W - tw) // 2 - bbox[0]
ty = (H - th) // 2 - bbox[1] - 4
dr.text((tx, ty), text, fill=255, font=font)

# Soft glow via GaussianBlur on mask (matches original 2..5 anti-alias halo!)
glow = mask.filter(ImageFilter.GaussianBlur(radius=1.8))
mpx = mask.load()
gpx = glow.load()

# Quantize each pixel to nibs [1, 2, 3, 4, 5, 15]
grid = [[1]*W for _ in range(H)]
for y in range(H):
    for x in range(W):
        m = mpx[x, y]
        g = gpx[x, y]
        if m >= 160:
            grid[y][x] = 15
        elif m >= 80 or g >= 145:
            grid[y][x] = 5
        elif g >= 100:
            grid[y][x] = 4
        elif g >= 60:
            grid[y][x] = 3
        elif g >= 28:
            grid[y][x] = 2
        else:
            grid[y][x] = 1

# Tileize and deduplicate into <= 185 tiles (tid 1 = solid bg 1, tid 2..185 = text tiles)!
blank_tile = bytes([0x11] * 32)
tiles = [bytes(32), blank_tile]  # tid 0 = zero, tid 1 = solid nib 1
tmap = {blank_tile: 1}
new_map = []
for r in range(28):
    for c in range(40):
        tb = bytearray(32)
        for y in range(8):
            for x in range(4):
                tb[y*4 + x] = (grid[r*8 + y][c*8 + x*2] << 4) | grid[r*8 + y][c*8 + x*2 + 1]
        tb = bytes(tb)
        if tb not in tmap:
            tmap[tb] = len(tiles)
            tiles.append(tb)
        new_map.append(tmap[tb])

print(f"Unique tiles used: {len(tiles)-1} / 185")
assert len(tiles) <= 186, f"Too many tiles: {len(tiles)}"

# Write tiles into 0x0F820..0x10F5F (zero-pad remaining unused tile slots!)
for tid in range(186):
    tbytes = tiles[tid] if tid < len(tiles) else bytes(32)
    dec[0xF820 + tid*32 : 0xF820 + (tid+1)*32] = tbytes

# Write 40x28 map into 0x12B8E
for i, tid in enumerate(new_map):
    struct.pack_into(">H", dec, 0x12B8E + i*2, tid)

# Recompress & verify!
comp = comp_wsttl(bytes(dec))
print(f"TN_OPEN0.TSK compressed: {len(comp)}B vs orig {len(orig)}B (margin {len(orig)-len(comp):+d}B)")
assert len(comp) <= len(orig)
padded = comp + b"\x00" * (len(orig) - len(comp))
assert lz77_decomp(padded, True) == bytes(dec)
(ENG / "TN_OPEN0.TSK").write_bytes(padded)
print(f"SAVED {ENG / 'TN_OPEN0.TSK'} ({len(padded)}B, 100% round-trip verified!)")

# Save visual preview!
pal = {1:(16,16,16), 2:(48,48,48), 3:(88,88,88), 4:(136,136,136), 5:(188,188,188), 15:(255,255,255)}
prev = Image.new("RGB", (W, H))
ppx = prev.load()
for y in range(H):
    for x in range(W):
        ppx[x, y] = pal[grid[y][x]]
prev.save(OUT / "preview_en_tn_title.png")
print("Saved preview_en_tn_title.png!")
