r"""Decodes TN_TITLE.TSK tail (Episode 2 title card!) and DCOPY0/DLOAD0 UI screens."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\save_ui")
pal = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]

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

# 1. Inspect TN_TITLE.TSK tail (0x8C00..0x16781)!
tn = decomp_lz((ext / "TN_TITLE.TSK").read_bytes(), True)
print(f"TN_TITLE.TSK total={len(tn)}B (0x{len(tn):X})")
# Check for 40x28 nametable near the end of TN_TITLE.TSK!
for off in range(0x10000, len(tn) - 64, 0x200):
    ws = struct.unpack_from(">32H", tn, off)
    if all((w & 0x7FF) < 0x300 for w in ws):
        print(f"  TN_TITLE map candidate @ 0x{off:05X}: {[hex(w) for w in ws[:8]]}")
# Render 0x10000..end as 32-wide tile sheet
tail = tn[0x10000:]
n = len(tail) // 32
cols = 32; rows = max(1, (n + cols - 1) // cols)
img = Image.new("RGB", (cols*8, rows*8), (0, 0, 0))
px = img.load()
for ti in range(n):
    tx0, ty0 = (ti % cols)*8, (ti // cols)*8
    for y in range(8):
        for x in range(8):
            b = tail[ti*32 + y*4 + (x>>1)]
            nib = (b>>4) if (x&1)==0 else (b&0xF)
            px[tx0+x, ty0+y] = pal[nib]
img.save(out / "tn_title_tail_10000.png")

# 2. Decode DCOPY0.TSK & DLOAD0.TSK screens!
# In DCOPY0.TSK, notice 0x0C400..0x0FBF0 has nametables! Let's find exact tile_base and render 40x28 maps!
dc = decomp_lz((ext / "DCOPY0.TSK").read_bytes(), True)
# Find exact start of 0x0C400 nametable by looking backwards for tile data end
for o in range(0xC000, 0xC600, 0x40):
    ws = struct.unpack_from(">8H", dc, o)
    print(f"  DCOPY0 0x{o:05X}: {[hex(w) for w in ws]}")
# Check exact tile bases: earlier inspect_DCOPY0_strips.png showed text tiles at ~0x1C00..0x6400 and console art at ~0x7000..0xC300!
# Let us test rendering 40x28 maps from 0xC400, 0xCE00, 0xD800, 0xE200, 0xEC00 with tile_base = 0x7400 (or 0x0000 / 0x1C00)!
for name, m_off, tbase in (
    ("dc_m1_t7400", 0xC400, 0x7400),
    ("dc_m1_t7000", 0xC400, 0x7000),
    ("dc_m2_t1C00", 0xCE00, 0x1C00),
    ("dc_m3_t1C00", 0xD800, 0x1C00),
):
    im = Image.new("RGB", (320, 224), (0, 0, 0))
    px = im.load()
    for r in range(28):
        for c in range(40):
            o = m_off + (r*40 + c)*2
            if o + 2 > len(dc): continue
            w = struct.unpack_from(">H", dc, o)[0]
            t = w & 0x7FF; hf = (w>>11)&1; vf = (w>>12)&1
            base = tbase + t*32
            if base + 32 > len(dc): continue
            for y in range(8):
                sy = 7-y if vf else y
                for x in range(8):
                    sx = 7-x if hf else x
                    b = dc[base + sy*4 + (sx>>1)]
                    nib = (b>>4) if (sx&1)==0 else (b&0xF)
                    px[c*8+x, r*8+y] = pal[nib]
    im.save(out / f"{name}.png")
print("Done rendering TN_TITLE tail & DCOPY0 probes!")
