r"""Inspects DCOPY0.TSK & DLOAD0.TSK nametables + font, and checks Episode 2/3 title cards & choice screens."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\save_ui")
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

# 1. Inspect DCOPY0.TSK (69,817B) & DLOAD0.TSK (64,585B)
for fn in ("DCOPY0.TSK", "DLOAD0.TSK"):
    d = decomp_lz((ext / fn).read_bytes(), True)
    print(f"=== {fn}: dec={len(d)}B (0x{len(d):X}) ===")
    # Look for nametable regions (words < 0x800 repeated cleanly!)
    for off in range(0, len(d) - 128, 0x400):
        ws = struct.unpack_from(">64H", d, off)
        low = sum(1 for w in ws if (w & 0x07FF) < 0x400 and (w & 0x07FF) > 0 and (w & 0x6000) in (0, 0x2000, 0x4000, 0x6000))
        if low > 40:
            print(f"  Nametable-like block @ 0x{off:05X}: low={low}/64 first8={[hex(w) for w in ws[:8]]}")

# 2. Check DCOPY.TSK & DLOAD.TSK for text strings or menu tables!
for fn in ("DCOPY.TSK", "DLOAD.TSK"):
    d = (ext / fn).read_bytes()
    # Find strings of bytes 0x01..0x80 or ASCII
    import re
    asc = [m.group(0).decode("ascii") for m in re.finditer(rb"[A-Za-z0-9 _\-!?/]{6,}", d)]
    print(f"  {fn} ASCII strings:", asc[:12])

# 3. Check where Episode 2 title card "たのもしい顔" is in TN_OPEN.TSK (102,513B)!
tn_op = decomp_lz((ext / "TN_OPEN.TSK").read_bytes(), True)
print(f"\nTN_OPEN.TSK dec={len(tn_op)}B (0x{len(tn_op):X})")
# Render TN_OPEN.TSK tail (0x8C00..0x19000) as 32-wide tile sheet to spot "たのもしい顔"!
tail = tn_op[0x8C00:]
n = min(1600, len(tail) // 32)
cols = 32; rows = (n + cols - 1) // cols
img = Image.new("RGB", (cols*8, rows*8), (0, 0, 0))
px = img.load()
for ti in range(n):
    tx0, ty0 = (ti % cols)*8, (ti // cols)*8
    for y in range(8):
        for x in range(8):
            b = tail[ti*32 + y*4 + (x>>1)]
            nib = (b>>4) if (x&1)==0 else (b&0xF)
            px[tx0+x, ty0+y] = pal[nib]
img.save(out / "tn_open_tail.png")
print("Saved tn_open_tail.png")

# 4. Also check Episode 1 ("勇気は損気") & Episode 3 ("化けた男") title cards!
# Remember YS_S0102.CNS..YS_S1302.CNS and BK_OPEN.TSK tail!
bk_op = decomp_lz((ext / "BK_OPEN.TSK").read_bytes(), True)
btail = bk_op[0x8C00:]
n2 = min(1200, len(btail) // 32)
rows2 = (n2 + cols - 1) // cols
img2 = Image.new("RGB", (cols*8, rows2*8), (0, 0, 0))
px2 = img2.load()
for ti in range(n2):
    tx0, ty0 = (ti % cols)*8, (ti // cols)*8
    for y in range(8):
        for x in range(8):
            b = btail[ti*32 + y*4 + (x>>1)]
            nib = (b>>4) if (x&1)==0 else (b&0xF)
            px2[tx0+x, ty0+y] = pal[nib]
img2.save(out / "bk_open_tail.png")
print("Saved bk_open_tail.png")
