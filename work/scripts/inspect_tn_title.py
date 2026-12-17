import struct, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, r"H:\salesman\work\scripts")
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\remaining_ui")

dec = lz77_decomp((EXT / "TN_OPEN0.TSK").read_bytes(), True)
tano = (EXT / "TANOMOSI.TSK").read_bytes()
print("TN_OPEN0 dec len:", hex(len(dec)))

# Search TANOMOSI.TSK for Word RAM pointers ($0020xxxx / $0021xxxx) in range $0020F000..$00213650!
ptrs = []
for i in range(0, len(tano)-4, 2):
    v = struct.unpack(">I", tano[i:i+4])[0]
    if 0x0020E000 <= v <= 0x00214000:
        ptrs.append((i, v - 0x00200200, tano[i+4:i+12].hex()))
print("TANOMOSI.TSK WordRAM ptrs >= 0xE000:")
for off, rel, extra in ptrs:
    print(f"  code 0x{off:04X}: dec=0x{rel:05X} extra={extra}")

# Find where tilemaps start near 0x10B00..0x1344F in TN_OPEN0.TSK!
# Notice in TN_OPEN0_tail.png, the tilemap starts right after the big たのもしい顔 tiles!
# Let's scan for 0001 0002 0003 or similar sequential 16-bit words!
for off in range(0x10800, len(dec)-16, 2):
    ws = struct.unpack(">6H", dec[off:off+12])
    if ws[1] == ws[0] + 1 and ws[2] == ws[1] + 1 and ws[3] == ws[2] + 1 and ws[0] < 0x100:
        print(f"  seq map @0x{off:05X}: {[hex(w) for w in ws]}")
        break

# Let's check exact byte offsets of the character card & title card tiles in 0xE800..0x11500
# Render 0x11000..0x1344F? Let's print every 4-byte pattern around 0x10800..0x11200!
for off in range(0x10A00, 0x11400, 0x80):
    ws = struct.unpack(">8H", dec[off:off+16])
    print(f"  0x{off:05X}: {[f'{w:04X}' for w in ws]}")
