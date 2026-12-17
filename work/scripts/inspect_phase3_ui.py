r"""Inspects TN_TITLE.TSK, DCOPY0.TSK, DLOAD0.TSK, TN_OPTIO.TSK, and YS_MOJI.CNS / DOON.DAT to map every remaining Japanese UI graphic."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit")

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

pal_gray = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]

def render_strips(data: bytes, n_strips: int, out_path: Path):
    img = Image.new("RGB", (320, n_strips * 32), (0, 0, 0))
    px = img.load()
    for s in range(n_strips):
        for col in range(40):
            for r in range(4):
                base = s * 0x1400 + col * 0x80 + r * 0x20
                if base + 32 > len(data): continue
                for y in range(8):
                    for x in range(8):
                        b = data[base + y * 4 + (x >> 1)]
                        nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                        px[col * 8 + x, (s * 4 + r) * 8 + y] = pal_gray[nib]
    img.save(out_path)
    print(f"Saved {out_path.name} ({img.width}x{img.height})")

def render_sheet(data: bytes, out_path: Path, cols: int = 32, max_tiles: int = 1200):
    n = min(max_tiles, len(data) // 32)
    rows = max(1, (n + cols - 1) // cols)
    img = Image.new("RGB", (cols * 8, rows * 8), (0, 0, 0))
    px = img.load()
    for ti in range(n):
        tx0, ty0 = (ti % cols) * 8, (ti // cols) * 8
        base = ti * 32
        for y in range(8):
            for x in range(8):
                b = data[base + y * 4 + (x >> 1)]
                nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                px[tx0 + x, ty0 + y] = pal_gray[nib]
    img.save(out_path)
    print(f"Saved {out_path.name} ({img.width}x{img.height}, {n} tiles)")

# 1. TN_TITLE.TSK (Episode 2 title card!)
tn_t = decomp_lz((ext / "TN_TITLE.TSK").read_bytes(), True)
print(f"TN_TITLE.TSK dec={len(tn_t)}B (0x{len(tn_t):X})")
render_strips(tn_t, 7, out / "inspect_TN_TITLE_strips.png")

# 2. DCOPY0.TSK & DLOAD0.TSK (Data Copy / Swap / Load UI!)
dc = decomp_lz((ext / "DCOPY0.TSK").read_bytes(), True)
dl = decomp_lz((ext / "DLOAD0.TSK").read_bytes(), True)
print(f"DCOPY0.TSK dec={len(dc)}B (0x{len(dc):X}), DLOAD0.TSK dec={len(dl)}B (0x{len(dl):X})")
render_strips(dc, 7, out / "inspect_DCOPY0_strips.png")
render_strips(dl, 7, out / "inspect_DLOAD0_strips.png")
# Also render the tail of DCOPY0 & DLOAD0 (after 0x8C00!) where menus/labels/dialog boxes live!
render_sheet(dc[0x8C00:], out / "inspect_DCOPY0_tail.png", 32)
render_sheet(dl[0x8C00:], out / "inspect_DLOAD0_tail.png", 32)

# 3. TN_OPTIO.TSK (In-game Options / Save / Load menu!)
opt = decomp_lz((ext / "TN_OPTIO.TSK").read_bytes(), False)
print(f"TN_OPTIO.TSK dec={len(opt)}B (0x{len(opt):X})")
render_sheet(opt, out / "inspect_TN_OPTIO.png", 32)

# 4. YS_MOJI.CNS & MOJI.DAT & DOON.DAT & YS_DOON.CNS
for fn, lit1 in (("YS_MOJI.CNS", False), ("YS_DOON.CNS", False)):
    d = decomp_lz((ext / fn).read_bytes(), lit1)
    print(f"{fn} dec={len(d)}B (0x{len(d):X})")
    render_sheet(d, out / f"inspect_{fn}.png", 32, 800)
