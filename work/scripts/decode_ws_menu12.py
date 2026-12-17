r"""Decodes and visualizes the exact parchment menu in WS_MENU1.CNS and the map + sign + 4 episode plates in WS_MENU2.CNS."""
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
    pals = []
    for p in range(4):
        pal = []
        for i in range(16):
            w = struct.unpack_from(">H", cram, (p * 16 + i) * 2)[0]
            pal.append((((w >> 1) & 7) * 36, ((w >> 5) & 7) * 36, ((w >> 9) & 7) * 36))
        pals.append(pal)
    return pals

# === 1. WS_MENU1.CNS ===
dec1, _ = decomp_lz((ext / "WS_MENU1.CNS").read_bytes())
vram1 = (out / "hub_menu_vram.bin").read_bytes()
pals1 = load_cram(out / "hub_menu_cram.bin")

# Render Plane A of hub_menu_vram.bin and find where its tiles live in dec1!
imgA = Image.new("RGB", (320, 224), (0, 0, 0))
pxA = imgA.load()
pa_tiles = {}
for r in range(28):
    for c in range(40):
        w = struct.unpack_from(">H", vram1, 0xC000 + (r*64 + c)*2)[0]
        t = w & 0x7FF; p = (w >> 13) & 3; hf = (w >> 11) & 1; vf = (w >> 12) & 1
        if t == 0: continue
        pa_tiles[(r, c)] = (t, p, hf, vf)
        base = t * 32
        for y in range(8):
            sy = 7-y if vf else y
            for x in range(8):
                sx = 7-x if hf else x
                b = vram1[base + sy*4 + (sx>>1)]
                nib = (b>>4) if (sx&1)==0 else (b&0xF)
                if nib: pxA[c*8+x, r*8+y] = pals1[p][nib]
imgA.save(out / "menu1_planeA.png")

# Find exact offset of Plane A parchment tiles in dec1!
t_list = sorted({t for t, _, _, _ in pa_tiles.values()})
print(f"WS_MENU1 Plane A tiles: {len(t_list)} unique, range 0x{t_list[0]:03X}..0x{t_list[-1]:03X}")
# Check Pal used by parchment!
p_set = sorted({p for _, p, _, _ in pa_tiles.values()})
print(f"WS_MENU1 Plane A palettes: {p_set}")
# Match rich Plane A tiles in dec1!
diffs = set()
for t in t_list:
    td = vram1[t*32:(t+1)*32]
    if len(set(td)) < 3: continue
    idx = dec1.find(td)
    if idx != -1:
        diffs.add(idx - t*32)
print(f"WS_MENU1 Plane A tile offset diffs (dec_off - vram_off): {[hex(x) for x in sorted(diffs)][:10]}")
# Also check exact bbox of parchment (rows & cols) on Plane A
rs = sorted({r for r, _ in pa_tiles})
cs = sorted({c for _, c in pa_tiles})
print(f"WS_MENU1 Plane A bbox: rows {rs[0]}..{rs[-1]}, cols {cs[0]}..{cs[-1]}")
# Find where Plane A nametable is stored in dec1!
for r in range(6, 18):
    row_words = b"".join(struct.pack(">H", struct.unpack_from(">H", vram1, 0xC000 + (r*64 + c)*2)[0]) for c in range(2, 20))
    idx = dec1.find(row_words[:16])
    if idx != -1:
        print(f"  Plane A row {r} exact match in dec1 @ 0x{idx:05X}")
    # Also try masking off pal bits!
    row_raw = b"".join(struct.pack(">H", struct.unpack_from(">H", vram1, 0xC000 + (r*64 + c)*2)[0] & 0x1FFF) for c in range(2, 20))
    idx2 = dec1.find(row_raw[:16])
    if idx2 != -1:
        print(f"  Plane A row {r} (masked) match in dec1 @ 0x{idx2:05X}")

# === 2. WS_MENU2.CNS ===
raw2 = (ext / "WS_MENU2.CNS").read_bytes()
s0, u0 = decomp_lz(raw2)
s1, u1 = decomp_lz(raw2[u0:])
vram2 = (out / "hub_map_tano_vram.bin").read_bytes()
pals2 = load_cram(out / "hub_map_tano_cram.bin")
print(f"\nWS_MENU2 s0={len(s0)}B (0x{len(s0):X}), s1={len(s1)}B (0x{len(s1):X})")
# Render s1 as a 32-tile-wide sheet using Pal 1 (wooden sign & episode plates!)
n1 = len(s1) // 32
cols = 32; rows = (n1 + cols - 1) // cols
img1 = Image.new("RGB", (cols*8, rows*8), (0, 0, 0))
px1 = img1.load()
for ti in range(n1):
    tx0, ty0 = (ti % cols)*8, (ti // cols)*8
    base = ti*32
    for y in range(8):
        for x in range(8):
            b = s1[base + y*4 + (x>>1)]
            nib = (b>>4) if (x&1)==0 else (b&0xF)
            px1[tx0+x, ty0+y] = pals2[1][nib]
img1.save(out / "menu2_stream1_tiles.png")
print(f"Saved menu2_stream1_tiles.png ({cols*8}x{rows*8}, {n1} tiles)")

# Check where hub_map_tano Plane A & Plane B tiles live in s0 vs s1!
for pname, base in (("PlaneA", 0xC000), ("PlaneB", 0xE000)):
    in_s0, in_s1 = [], []
    for r in range(28):
        for c in range(40):
            w = struct.unpack_from(">H", vram2, base + (r*64 + c)*2)[0]
            t = w & 0x7FF
            if t == 0: continue
            td = vram2[t*32:(t+1)*32]
            if len(set(td)) < 3: continue
            i0 = s0.find(td)
            i1 = s1.find(td)
            if i0 != -1: in_s0.append((r, c, t, i0))
            if i1 != -1: in_s1.append((r, c, t, i1))
    print(f"  hub_map {pname}: {len(in_s0)} rich tiles in s0, {len(in_s1)} rich tiles in s1")
    if in_s0: print(f"    s0 sample: {[(r,c,hex(t),hex(i)) for r,c,t,i in in_s0[:5]]}")
    if in_s1: print(f"    s1 sample: {[(r,c,hex(t),hex(i)) for r,c,t,i in in_s1[:5]]}")
