r"""Decodes DCOPY0/DLOAD0 UI screens, episode title cards (TN_OPEN, YS_OP, BK_OPEN), and in-episode choice menus (YS_FONT0/1, FONT.DAT, MOJI.DAT, YS_MOJI.CNS)."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\decoded")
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

# 1. Decode 0028 001C format (.DAT files: u16 w=40, u16 h=28, w*h*2 nametable, then 4bpp tiles!)
def decode_wh_dat(fn: str):
    d = (ext / fn).read_bytes()
    w, h = struct.unpack_from(">2H", d, 0)
    nt_end = 4 + w * h * 2
    img = Image.new("RGB", (w * 8, h * 8), (0, 0, 0))
    px = img.load()
    for r in range(h):
        for c in range(w):
            attr = struct.unpack_from(">H", d, 4 + (r * w + c) * 2)[0]
            t = attr & 0x7FF; hf = (attr >> 11) & 1; vf = (attr >> 12) & 1
            base = nt_end + t * 32
            if base + 32 > len(d): continue
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(8):
                    sx = 7 - x if hf else x
                    b = d[base + sy * 4 + (sx >> 1)]
                    nib = (b >> 4) if (sx & 1) == 0 else (b & 0xF)
                    px[c * 8 + x, r * 8 + y] = pal_g[nib]
    img.save(out / f"dat_{fn}.png")
    print(f"Decoded {fn} ({w}x{h} tiles, {(len(d)-nt_end)//32} tiles) -> dat_{fn}.png")

for fn in ("MOJI.DAT", "DOON.DAT"):
    decode_wh_dat(fn)

# 2. Decode FONT.DAT, YS_FONT0.DAT, YS_FONT1.DAT as 2-tile-tall column-major strips (like Mega Drive 16px sprite/menu text!)
def decode_2row_colmajor(fn: str, cols_per_strip: int = 16):
    d = (ext / fn).read_bytes()
    n_tiles = len(d) // 32
    # Each char/column is 2 tiles tall (top=even, bot=odd)
    n_cols = n_tiles // 2
    n_rows = (n_cols + cols_per_strip - 1) // cols_per_strip
    img = Image.new("RGB", (cols_per_strip * 8, n_rows * 16), (0, 0, 0))
    px = img.load()
    for ci in range(n_cols):
        sr = ci // cols_per_strip
        sc = ci % cols_per_strip
        for half in range(2):
            base = (ci * 2 + half) * 32
            for y in range(8):
                for x in range(8):
                    b = d[base + y * 4 + (x >> 1)]
                    nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                    px[sc * 8 + x, sr * 16 + half * 8 + y] = pal_g[nib]
    img.save(out / f"font2r_{fn}.png")
    print(f"Decoded {fn} ({n_tiles} tiles = {n_cols} 8x16 cols) -> font2r_{fn}.png")

for fn in ("FONT.DAT", "YS_FONT0.DAT", "YS_FONT1.DAT"):
    decode_2row_colmajor(fn, 24)

# 3. Check YS_OP_00/01/02.CNS, YS_KIJI4/7/8.CNS, KIJI_1.CNS (standard CNS = 40x28 nametable @ 0x0000 + tiles @ 0x8C0? Check!)
for fn in ("YS_OP_00.CNS", "YS_OP_01.CNS", "YS_OP_02.CNS", "YS_KIJI4.CNS", "YS_KIJI7.CNS", "YS_KIJI8.CNS", "KIJI_1.CNS"):
    raw = (ext / fn).read_bytes()
    dec = decomp_lz(raw, False)
    print(f"{fn:14s}: {len(raw):6d}B -> {len(dec):6d}B  head16={dec[:16].hex()}")
    # Try rendering 40x28 map @ 0x0000 with tiles @ 0x8C0 (or 0x1100) if dec[:4] looks like tile indices
    if len(dec) > 0x1000 and max(struct.unpack_from(">20H", dec, 0)) < 0x800:
        img = Image.new("RGB", (320, 224), (0, 0, 0))
        px = img.load()
        tbase = 0x08C0
        for r in range(28):
            for c in range(40):
                attr = struct.unpack_from(">H", dec, (r * 40 + c) * 2)[0]
                t = attr & 0x7FF; hf = (attr >> 11) & 1; vf = (attr >> 12) & 1
                base = tbase + t * 32
                if base + 32 > len(dec): continue
                for y in range(8):
                    sy = 7 - y if vf else y
                    for x in range(8):
                        sx = 7 - x if hf else x
                        b = dec[base + sy * 4 + (sx >> 1)]
                        nib = (b >> 4) if (sx & 1) == 0 else (b & 0xF)
                        px[c * 8 + x, r * 8 + y] = pal_g[nib]
        img.save(out / f"cns_{fn}.png")
