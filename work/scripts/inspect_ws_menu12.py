r"""Inspects WS_MENU1.CNS (Bar Ma no Su Menu) and WS_MENU2.CNS (Scenario Select Map) exact binary layouts."""
import struct
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit")

def decomp_lz(data: bytes, init_lit1: bool = False) -> tuple[bytes, int]:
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

# --- 1. WS_MENU1.CNS ---
raw1 = (ext / "WS_MENU1.CNS").read_bytes()
dec1, u1 = decomp_lz(raw1, False)
print(f"WS_MENU1.CNS: {len(raw1)}B -> {len(dec1)}B (consumed {u1}/{len(raw1)})")
vram1 = (out / "hub_menu_vram.bin").read_bytes()
pals1 = load_cram(out / "hub_menu_cram.bin")
# Check where VRAM tiles live in dec1!
for t in (1, 10, 50, 100, 200, 300):
    idx = dec1.find(vram1[t*32:(t+1)*32])
    if idx != -1:
        print(f"  WS_MENU1 VRAM tile 0x{t:03X} -> dec1 @ 0x{idx:05X} (base=0x{idx - t*32:05X})")
# Check Plane A & Plane B in hub_menu_vram.bin
for pname, base in (("PlaneA", 0xC000), ("PlaneB", 0xE000)):
    ts = set()
    for r in range(28):
        for c in range(40):
            w = struct.unpack_from(">H", vram1, base + (r*64 + c)*2)[0]
            if w & 0x7FF: ts.add((w & 0x7FF, (w >> 13) & 3))
    print(f"  hub_menu {pname}: {len(ts)} unique tiles, max={hex(max(t for t,_ in ts)) if ts else None}")
    # Check if Plane A or B nametable appears in dec1!
    row5 = vram1[base + 5*128:base + 5*128 + 80]
    mi = dec1.find(row5[:32])
    print(f"    row5 in dec1: {hex(mi) if mi != -1 else 'no'}")
# Print Pal 0..3 of hub_menu
for p in range(4):
    nz = [(i, c) for i, c in enumerate(pals1[p]) if c != (0, 0, 0)]
    if nz: print(f"  hub_menu Pal {p}: {nz}")

# --- 2. WS_MENU2.CNS ---
raw2 = (ext / "WS_MENU2.CNS").read_bytes()
dec2_0, u2_0 = decomp_lz(raw2, False)
print(f"\nWS_MENU2.CNS: {len(raw2)}B -> stream0 {len(dec2_0)}B (consumed {u2_0}/{len(raw2)})")
# Check if WS_MENU2.CNS has a SECOND compressed stream right after u2_0!
if u2_0 < len(raw2):
    print(f"  bytes after u2_0 (0x{u2_0:X}): {raw2[u2_0:u2_0+32].hex()}")
    dec2_1, u2_1 = decomp_lz(raw2[u2_0:], False)
    print(f"  stream1: {len(dec2_1)}B (consumed {u2_1}/{len(raw2)-u2_0}, total={u2_0+u2_1}/{len(raw2)})")
vram2 = (out / "hub_map_tano_vram.bin").read_bytes()
pals2 = load_cram(out / "hub_map_tano_cram.bin")
for t in (1, 10, 50, 100, 200, 300, 400):
    idx = dec2_0.find(vram2[t*32:(t+1)*32])
    if idx != -1:
        print(f"  WS_MENU2 VRAM tile 0x{t:03X} -> dec2_0 @ 0x{idx:05X} (base=0x{idx - t*32:05X})")
for pname, base in (("PlaneA", 0xC000), ("PlaneB", 0xE000)):
    ts = set()
    for r in range(28):
        for c in range(40):
            w = struct.unpack_from(">H", vram2, base + (r*64 + c)*2)[0]
            if w & 0x7FF: ts.add((w & 0x7FF, (w >> 13) & 3))
    print(f"  hub_map {pname}: {len(ts)} unique tiles, max={hex(max(t for t,_ in ts)) if ts else None}")
for p in range(4):
    nz = [(i, c) for i, c in enumerate(pals2[p]) if c != (0, 0, 0)]
    if nz: print(f"  hub_map Pal {p}: {nz}")
