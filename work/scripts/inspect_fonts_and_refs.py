r"""Renders font files (TN_FONT, YS_FONT0, YS_FONT1, FONT, B_CFONT) and checks MOGURO/DCOPY/DLOAD/OPTION/YS_MENU structure."""
import re
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit")
out.mkdir(parents=True, exist_ok=True)

def decomp_lz(data: bytes, init_lit1: bool) -> bytes:
    ring = bytearray(256); d0 = 0; out_b = bytearray(); pos = 0
    if init_lit1:
        b = data[pos]; pos += 1; out_b.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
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
                out_b.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            for _ in range(cmd):
                if pos >= len(data): break
                b = data[pos]; pos += 1
                out_b.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(out_b)

def render_4bpp_sheet(data: bytes, out_path: Path, cols: int = 32):
    n = len(data) // 32
    rows = max(1, (n + cols - 1) // cols)
    img = Image.new("RGB", (cols * 8, rows * 8), (0, 0, 0))
    px = img.load()
    # Simple visible grayscale+accent palette for inspection
    pal = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]
    for ti in range(n):
        tx0, ty0 = (ti % cols) * 8, (ti // cols) * 8
        base = ti * 32
        for y in range(8):
            for x in range(8):
                b = data[base + y * 4 + (x >> 1)]
                nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                px[tx0 + x, ty0 + y] = pal[nib]
    img.save(out_path)
    print(f"Saved {out_path.name} ({cols*8}x{rows*8}, {n} tiles)")

# Render all font files!
render_4bpp_sheet(decomp_lz((ext / "TN_FONT.TSK").read_bytes(), False), out / "font_TN_FONT.png", 16)
render_4bpp_sheet((ext / "FONT.DAT").read_bytes(), out / "font_FONT_DAT.png", 16)
render_4bpp_sheet((ext / "YS_FONT0.DAT").read_bytes(), out / "font_YS_FONT0.png", 16)
render_4bpp_sheet((ext / "YS_FONT1.DAT").read_bytes(), out / "font_YS_FONT1.png", 16)

# Check filename references in MOGURO.TSK, DCOPY.TSK, DLOAD.TSK, OPTION_Y.TSK, OPTION_B.TSK
for fn in ("MOGURO.TSK", "DCOPY.TSK", "DLOAD.TSK", "OPTION_Y.TSK", "OPTION_B.TSK", "WARASE0.TSK", "TANOMOSI.TSK", "BAKETA.TSK"):
    d = (ext / fn).read_bytes()
    refs = sorted(set(m.group(0).decode("ascii") for m in re.finditer(rb"[A-Z0-9_]{3,10}\.[A-Z0-9_]{0,3}", d)))
    print(f"\nRefs in {fn} ({len(refs)}):", refs[:30])
