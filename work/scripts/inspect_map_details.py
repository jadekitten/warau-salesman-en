r"""Maps exact offsets and dimensions of WS_MENU2.CNS stream0 (Tokyo map) and stream1 (banner + 4 episode plates)."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit")

def decomp_lz(data: bytes) -> tuple[bytes, int]:
    ring = bytearray(256); d0 = 0; res = bytearray(); pos = 0
    while pos < len(data):
        cmd = data[pos]; pos += 1
        if cmd == 0: break
        if cmd & 0x80:
            n = (cmd & 0x7F) + 3; dist = data[pos]; pos += 1
            d2 = (d0 - dist - 1) & 0xFF
            for _ in range(n):
                b = ring[d2]; d2 = (d2 + 1) & 0xFF
                res.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            for _ in range(cmd):
                b = data[pos]; pos += 1
                res.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(res), pos

def load_cram(path: Path):
    cram = path.read_bytes()
    return [[(((struct.unpack_from(">H", cram, (p*16+i)*2)[0]>>1)&7)*36,
              ((struct.unpack_from(">H", cram, (p*16+i)*2)[0]>>5)&7)*36,
              ((struct.unpack_from(">H", cram, (p*16+i)*2)[0]>>9)&7)*36) for i in range(16)] for p in range(4)]

raw2 = (ext / "WS_MENU2.CNS").read_bytes()
s0, u0 = decomp_lz(raw2)
s1, u1 = decomp_lz(raw2[u0:])
vram2 = (out / "hub_map_tano_vram.bin").read_bytes()
pals = load_cram(out / "hub_map_tano_cram.bin")

print(f"s0 = {len(s0)}B (0x{len(s0):X} = {len(s0)//32} tiles)")
print(f"s1 = {len(s1)}B (0x{len(s1):X} = {len(s1)//32} tiles)")

# 1. Decode s0 as 7 strips of 4x40 tiles (320x224 = 0x8C00) vs check where rows 0..27 map in s0!
for row in (0, 4, 8, 12, 16, 20, 24):
    hits = []
    for col in (2, 10, 20, 30):
        w = struct.unpack_from(">H", vram2, 0xE000 + (row*64 + col)*2)[0]
        t = w & 0x7FF
        td = vram2[t*32:(t+1)*32]
        if len(set(td)) < 3: continue
        i0 = s0.find(td)
        if i0 != -1: hits.append((col, hex(t), hex(i0)))
    print(f"  Map row {row:2d}: {hits}")

# Check exact strip stride! Look at row 0: (0,2)->0x100, (0,3)->0x180, (0,4)->0x200 => col*0x80!
# What is row 4? Let's see from the printout above!

# 2. Check s1 structure: find exact start/size of wooden banner & 4 episode plates!
# Check Plane A rows 1..5 (banner) and rows 20..25 (bottom-right plate) in hub_map_tano_vram.bin!
print("\n=== BANNER (Plane A rows 1..5, cols 6..33) ===")
for r in range(1, 6):
    found = []
    for c in range(6, 34):
        w = struct.unpack_from(">H", vram2, 0xC000 + (r*64 + c)*2)[0]
        t = w & 0x7FF
        td = vram2[t*32:(t+1)*32]
        i1 = s1.find(td)
        if i1 != -1 and len(set(td)) >= 2:
            found.append((c, hex(t), hex(i1)))
    if found:
        print(f"  r={r}: {found[:5]} .. {found[-2:]}")

print("\n=== BOTTOM-RIGHT EPISODE PLATE (Plane A rows 20..26, cols 24..38) ===")
for r in range(20, 27):
    found = []
    for c in range(24, 39):
        w = struct.unpack_from(">H", vram2, 0xC000 + (r*64 + c)*2)[0]
        t = w & 0x7FF
        td = vram2[t*32:(t+1)*32]
        i1 = s1.find(td)
        if i1 != -1 and len(set(td)) >= 2:
            found.append((c, hex(t), hex(i1)))
    if found:
        print(f"  r={r}: {found[:4]} .. {found[-2:]}")
