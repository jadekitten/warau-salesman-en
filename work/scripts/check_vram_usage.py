import json, struct
from pathlib import Path

EXT = Path(r"H:\salesman\work\extracted")
MANIFEST = json.loads(Path(r"H:\salesman\work\manifest.json").read_text())

# Check all VDP register $10 (plane size) writes AND check all .TSK/.CNS uncompressed tile counts!
# Also inspect TANOMOSI.TSK / WARASE0.TSK for VRAM tile load addresses!
for name in ("WSTITLE.TSK", "TANOMOSI.TSK", "WARASE0.TSK", "WARASE1.TSK", "WARASE2.TSK", "BAKETA.TSK", "BAKETA0.TSK", "BAKETA1.TSK", "PROLOGUE.BIN", "SUB_SYS.BIN"):
    raw = (EXT / name).read_bytes()
    # Look for moves to $FFD0A8 (VRAM dest addr in WARASE/TANOMOSI/DCOPY DMA helper!)
    # Earlier we saw: 33fc <vram_addr> 00ffd0a8
    vram_dests = []
    pos = 0
    while True:
        idx = raw.find(b"\x00\xff\xd0\xa8", pos)
        if idx < 0: break
        if idx >= 4 and raw[idx-4:idx-2] == b"\x33\xfc":
            va = struct.unpack(">H", raw[idx-2:idx])[0]
            vram_dests.append(va)
        pos = idx + 2
    if vram_dests:
        below_b8 = [x for x in vram_dests if x < 0xB800]
        above_b8 = [x for x in vram_dests if x >= 0xB800]
        print(f"{name:14s}: DMA dests={len(vram_dests):3d}, max<B800=${max(below_b8):04X} (top5={[hex(x) for x in sorted(set(below_b8))[-5:]]}), >=B800={[hex(x) for x in sorted(set(above_b8))[:8]]}")
    else:
        print(f"{name:14s}: no $FFD0A8 immediate dests")
