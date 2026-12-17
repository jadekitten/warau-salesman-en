r"""Inspects TN_SC00.TSK, TN_SC03.TSK, BK_SC00.TSK for episode title cards, and maps DCOPY0.TSK/DLOAD0.TSK screen layouts."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\ep_titles")
out.mkdir(parents=True, exist_ok=True)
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

# Check TN_SC00.TSK, TN_SC03.TSK, BK_SC00.TSK!
for fn, lit1 in (("TN_SC00.TSK", True), ("TN_SC03.TSK", False), ("BK_SC00.TSK", True)):
    d = decomp_lz((ext / fn).read_bytes(), lit1)
    print(f"{fn:14s}: dec={len(d)}B (0x{len(d):X})")
    # Render 7 strips (320x224) from offset 0!
    img = Image.new("RGB", (320, 224), (0, 0, 0))
    px = img.load()
    for s in range(7):
        for col in range(40):
            for r in range(4):
                base = s*0x1400 + col*0x80 + r*0x20
                if base + 32 > len(d): continue
                for y in range(8):
                    for x in range(8):
                        b = d[base + y*4 + (x>>1)]
                        nib = (b>>4) if (x&1)==0 else (b&0xF)
                        px[col*8+x, (s*4+r)*8+y] = pal[nib]
    img.save(out / f"strips_{fn}.png")

# Check DCOPY0.TSK's 16x16 character tiles (0x01C00..0x063FF)!
# Notice earlier in inspect_DCOPY0_strips.png, 0x01C00..0x063FF had 0x1111 background + 0xF white text!
# Let us render 0x00000..0x06800 of DCOPY0.TSK as 32-tile-wide sheet AND check 0x0C3C0..0x0FC00 maps!
dc = decomp_lz((ext / "DCOPY0.TSK").read_bytes(), True)
# Notice 0x0C3C0 had: 000e 000e 000f 0010 0011 0002 0003 0004!
# Try rendering 0x0C3C0 as 40x28 map with tile_base=0x07400 and tile_base=0x00000!
for name, tbase in (("t0000", 0x0000), ("t7000", 0x7000), ("t7400", 0x7400), ("t7440", 0x7440)):
    im = Image.new("RGB", (320, 224), (0, 0, 0))
    px = im.load()
    for r in range(28):
        for c in range(40):
            w = struct.unpack_from(">H", dc, 0xC3C0 + (r*40 + c)*2)[0]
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
    im.save(out / f"dcopy_c3c0_{name}.png")
print("Rendered TN_SC00, TN_SC03, BK_SC00, and DCOPY0 maps!")
