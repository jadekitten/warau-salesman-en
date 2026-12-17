r"""Finds Episode 2 (Tanomoshi) and Episode 3 (Baketa) interactive choice graphics & title cards, plus decodes B_CFONT."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\ep23")
out.mkdir(parents=True, exist_ok=True)
pal_g = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]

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

# 1. Inspect B_CFONT (2048B) — note header 0003 0000 0280 ff 01 ...
bc = (ext / "B_CFONT").read_bytes()
# Check offset 4 or 6 for LZ77!
for start in (0, 2, 4, 6):
    d = decomp_lz(bc[start:], False)
    if len(d) > 1000:
        print(f"B_CFONT LZ77 from +{start}: -> {len(d)}B")
        n = len(d) // 32
        cols = 16; rows = max(1, (n + cols - 1) // cols)
        img = Image.new("RGB", (cols*8, rows*8), (0, 0, 0))
        px = img.load()
        for ti in range(n):
            tx0, ty0 = (ti % cols)*8, (ti // cols)*8
            for y in range(8):
                for x in range(8):
                    b = d[ti*32 + y*4 + (x>>1)]
                    nib = (b>>4) if (x&1)==0 else (b&0xF)
                    px[tx0+x, ty0+y] = pal_g[nib]
        img.save(out / f"b_cfont_s{start}.png")

# 2. Check TN_OPEN.TSK, TN_OPEN0.TSK, BK_OPEN.TSK headers & decomp sizes!
for fn in ("TN_OPEN.TSK", "TN_OPEN0.TSK", "BK_OPEN.TSK"):
    raw = (ext / fn).read_bytes()
    for lit1 in (True, False):
        d = decomp_lz(raw, lit1)
        if len(d) > 20000:
            print(f"{fn:14s} (lit1={lit1}): {len(raw)}B -> {len(d)}B (0x{len(d):X})")
            break

# 3. Check ALL TN_SC*.TSK & BK_SC*.TSK sizes & headers — which ones are small (choice menus / UI overlays)?
print("\n=== SMALL TN_SC* & BK_SC* FILES (< 25KB) ===")
for p in sorted(list(ext.glob("TN_SC*.TSK")) + list(ext.glob("BK_SC*.TSK"))):
    if p.stat().st_size < 25000:
        raw = p.read_bytes()
        d1 = decomp_lz(raw, True)
        d0 = decomp_lz(raw, False)
        print(f"  {p.name:14s} {len(raw):6d}B  lit1->{len(d1):6d}B  lit0->{len(d0):6d}B  head={raw[:8].hex()}")

# 4. Check where "たのもしい顔" title card lives (remember it had large gray text on black BG in sub_01_f06718.png!)
# Check TN_OPEN0.TSK (36994B) vs TN_OPEN.TSK (57792B) tail!
for fn in ("TN_OPEN0.TSK", "BK_OPEN.TSK"):
    raw = (ext / fn).read_bytes()
    d = decomp_lz(raw, True)
    # Render 7 strips from offset 0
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
                        px[col*8+x, (s*4+r)*8+y] = pal_g[nib]
    img.save(out / f"open_{fn}.png")
    print(f"Rendered open_{fn}.png")
