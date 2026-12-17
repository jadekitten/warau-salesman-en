r"""Decodes the exact nametables & tile dimensions of DCOPY0.TSK (Copy/Swap) and DLOAD0.TSK (Load)."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\save_ui")
pal = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]

def decomp_lz(data: bytes, init_lit1: bool = True) -> bytes:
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

# Find exact start & stride of the DCOPY0.TSK nametables around 0xC3C0..0x110B9!
dc = decomp_lz((ext / "DCOPY0.TSK").read_bytes(), True)
dl = decomp_lz((ext / "DLOAD0.TSK").read_bytes(), True)

# Check where tile data ends and maps start!
# Look at dc[0xC3A0..0xC440]
for o in range(0xC3A0, 0xC440, 16):
    print(f"DCOPY 0x{o:05X}: {dc[o:o+16].hex()}")

# Look at stride between identical rows ("たのもしい顔1" and "たのもしい顔2")!
# Find repeated 0x001c 0x001d 0x001e (たのもしい顔?)
pat = dc[0xC400:0xC408]
print("pat @ 0xC400:", pat.hex())
# Find where "RAMカートリッジ" box top border repeats!
# Look for row stride in 0xC3C0..0xCC00:
# Notice 0xC3C0 had 000e 000e 000f ... check distance between row 0 and row 1 of the box!
for stride_cols in (36, 38, 40, 42, 44, 48, 64):
    # Check if row 4 and row 6 (たのもしい顔1 vs たのもしい顔2) match in prefix!
    off0 = 0xC3B0
    # Scan for two identical 8-byte runs separated by 2*stride_cols*2!
    hits = 0
    for r in range(0xC3A0, 0xCA00, 2):
        if dc[r:r+6] != b"\x00\x00\x00\x00\x00\x00" and dc[r:r+6] == dc[r + stride_cols*4 : r + stride_cols*4 + 6]:
            hits += 1
    if hits > 15:
        print(f"  Candidate 2-row stride: {stride_cols} cols ({hits} matches)")

# Render DCOPY0 nametable from 0xC3B8 at width 44 cols (or whatever stride matched!)
for name, d in (("dcopy", dc), ("dload", dl)):
    # Find all map blocks from 0xC3B0..len(d)
    # Wait: check exact start of map0: look for tile 0x0001..0x0011 border!
    for w_cols in (44, 48):
        # Try finding 0x0002 0x0003 0x0004 (top-left of box!)
        idx = d.find(b"\x00\x02\x00\x03\x00\x04")
        print(f"{name} box start 000200030004 @ 0x{idx:05X}")
        break

# Render DCOPY0 0xC3C0..0xCE00 at width 44 cols and 48 cols to visually see exact alignment!
for w_cols in (42, 44, 48):
    h_rows = 28
    im = Image.new("RGB", (w_cols*8, h_rows*8), (0, 0, 0))
    px = im.load()
    start = 0xC3CA  # right at 0002 0003 0004!
    for r in range(h_rows):
        for c in range(w_cols):
            o = start + (r*w_cols + c)*2
            if o + 2 > len(dc): continue
            w = struct.unpack_from(">H", dc, o)[0]
            t = w & 0x7FF; hf = (w>>11)&1; vf = (w>>12)&1
            base = t * 32
            if base + 32 > 0xC3A0: continue
            for y in range(8):
                sy = 7-y if vf else y
                for x in range(8):
                    sx = 7-x if hf else x
                    b = dc[base + sy*4 + (sx>>1)]
                    nib = (b>>4) if (sx&1)==0 else (b&0xF)
                    px[c*8+x, r*8+y] = pal[nib]
    im.save(out / f"dc_align_w{w_cols}.png")

# Also render ALL text tiles in DCOPY0 (0x0000..0x7000) as 32-tile-wide sheet so we can read every single phrase!
n_t = 0x6800 // 32
im_t = Image.new("RGB", (32*8, ((n_t+31)//32)*8), (0, 0, 0))
px_t = im_t.load()
for ti in range(n_t):
    tx0, ty0 = (ti % 32)*8, (ti // 32)*8
    for y in range(8):
        for x in range(8):
            b = dc[ti*32 + y*4 + (x>>1)]
            nib = (b>>4) if (x&1)==0 else (b&0xF)
            px_t[tx0+x, ty0+y] = pal[nib]
im_t.save(out / "dc_tiles_0000_6800.png")
print("Saved dc_align_w*.png and dc_tiles_0000_6800.png!")
