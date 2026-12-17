r"""Finds exact layout of Episode 2 title card in TN_TITLE.TSK and decodes all screens in DCOPY0.TSK & DLOAD0.TSK."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\save_ui")
pal_hi = [(0, 0, 0), (220, 220, 220)] + [(i * 17, i * 17, i * 17) for i in range(2, 16)]

def decomp_lz(data: bytes, init_lit1: bool) -> bytes:
    ring = bytearray(256); d0 = 0; res = bytearray(); pos = 0
    if init_lit1:
        b = data[pos]; pos += 1; res.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    while pos < len(data):
        cmd = data[pos]; pos += 1
        if cmd == 0: break
        if cmd & 0x80:
            n = (cmd & 0x7F) + 3
            if pos >= len(data): break
            dist = data[pos]; pos += 1
            d2 = (d0 - dist - 1) & 0xFF
            for _ in range(n):
                b = ring[d2]; d2 = (d2 + 1) & 0xFF
                res.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            for _ in range(cmd):
                if pos >= len(data): break
                b = data[pos]; pos += 1
                res.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(res)

# 1. Inspect TN_TITLE.TSK 0xF000..0x13400 with high-contrast pal_hi (nib 1 = bright white so we can clearly see たのもしい顔!)
tn = decomp_lz((ext / "TN_TITLE.TSK").read_bytes(), True)
# Find where 0x10000's 4-tile-tall strips start! Look for first non-zero/non-11 byte around 0xE000..0x13000
for o in range(0xD800, 0x13400, 0x400):
    ch = tn[o:o+0x400]
    nibs = sorted({b>>4 for b in ch} | {b&0xF for b in ch})
    print(f"  TN_TITLE 0x{o:05X}: nibs={nibs}")

# Render 0x10000..0x12800 as 4-tile-tall strips (40 cols x 4 rows = 0x1400 bytes/strip, 2 strips = 0x2800 = 320x64!)
img = Image.new("RGB", (320, 64), (0, 0, 0))
px = img.load()
for s in range(2):
    for col in range(40):
        for r in range(4):
            base = 0x10000 + s * 0x1400 + col * 0x80 + r * 0x20
            for y in range(8):
                for x in range(8):
                    b = tn[base + y * 4 + (x >> 1)]
                    nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                    px[col * 8 + x, (s * 4 + r) * 8 + y] = pal_hi[nib]
img.save(out / "tn_title_card_320x64.png")
print("Saved tn_title_card_320x64.png!")

# Also check if 0xEC00..0x10000 or 0x10400..0x12C00 has the card! Try rendering 0x10000 as row-major 320x64 too!
img2 = Image.new("RGB", (320, 80), (0, 0, 0))
px2 = img2.load()
for r in range(10):
    for col in range(40):
        base = 0x10000 + (r * 40 + col) * 32
        if base + 32 > len(tn): continue
        for y in range(8):
            for x in range(8):
                b = tn[base + y * 4 + (x >> 1)]
                nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                px2[col * 8 + x, r * 8 + y] = pal_hi[nib]
img2.save(out / "tn_title_card_rowmaj.png")
