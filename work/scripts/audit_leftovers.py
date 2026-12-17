"""
Comprehensive audit of ALL remaining Japanese graphic/text assets on the disc:
  1. TN_OPEN0.TSK character bio card (0xE380..0xF820 / maps 0x10F60 & 0x12130)
  2. Episode 2 (Costly Courage / Yukiko): title card (YS_OP_00/01/02.CNS?), newspapers (YS_KIJI4/7/8.CNS, KIJI_1.CNS, MOJI.DAT), credits (YS_MOJI.CNS), menu (YS_MENU.BIN)
  3. Episode 3 (Man in Disguise / Baketa): title card (BK_OPEN.TSK? B_GR000?), any text screens
  4. Option screens: OPTION_Y.TSK, OPTION_B.TSK, TN_OPT0/1/2.TSK
  5. DCOPY.TSK / DLOAD.TSK Moguro RAM Cartridge commercial speech bubbles (already decoded!)
  6. MOGURO0..4.TSK (Bonus / Omake mode)
"""
import os, struct, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, r"H:\salesman\work\scripts")
from inspect_dcopy_dload_full import lz77_decomp, render_tiles

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\final_leftovers")
OUT.mkdir(parents=True, exist_ok=True)

# 1. Inspect TN_OPEN0.TSK character bio card (maps 0x10F60 and 0x12130!)
dec_tn = lz77_decomp((EXT / "TN_OPEN0.TSK").read_bytes(), True)
for tag, moff, tadd in [("map10F60", 0x10F60, 0), ("map12130", 0x12130, 0)]:
    ws = struct.unpack(">1120H", dec_tn[moff:moff+2240])
    print(f"TN_OPEN0 {tag}: min_tid={min(w&0x7FF for w in ws)} max_tid={max(w&0x7FF for w in ws)}")
# Render tiles 0xE000..0xF820 of TN_OPEN0 (character card text!)
render_tiles(dec_tn, 0xE000, (0xF820 - 0xE000)//32, cols=32).save(OUT / "tn_open0_bio_tiles.png")

# 2. Check YS_OP_00, YS_OP_01, YS_OP_02, YS_KIJI4/7/8, KIJI_1, YS_MENU.BIN, MOJI.DAT!
for fn in ("YS_OP_00.CNS", "YS_OP_01.CNS", "YS_OP_02.CNS", "YS_KIJI4.CNS", "YS_KIJI7.CNS", "YS_KIJI8.CNS", "KIJI_1.CNS"):
    raw = (EXT / fn).read_bytes()
    for il1 in (False, True):
        try:
            d = lz77_decomp(raw, il1)
            if len(d) > 2000:
                print(f"{fn:15s} il={int(il1)}: raw={len(raw):6d} -> dec={len(d):6d} (0x{len(d):X})")
                # Check if 4-tile strip format (7 * 0x1400 = 0x8C00 = 35840B!) or tile+map
                if len(d) >= 0x8C00 and fn in ("YS_KIJI4.CNS", "YS_KIJI7.CNS", "YS_KIJI8.CNS", "KIJI_1.CNS"):
                    # Render as 320x224 4-tile strips!
                    img = Image.new("RGB", (320, 224))
                    px = img.load()
                    for strip in range(7):
                        for col in range(40):
                            for r in range(4):
                                base = strip*0x1400 + col*0x80 + r*0x20
                                if base + 32 > len(d): continue
                                for y in range(8):
                                    for x in range(4):
                                        b = d[base + y*4 + x]
                                        px[col*8 + x*2, (strip*4+r)*8 + y] = ((b>>4)*17,)*3
                                        px[col*8 + x*2+1, (strip*4+r)*8 + y] = ((b&0xF)*17,)*3
                    img.save(OUT / f"{fn}_strip.png")
                break
        except Exception:
            pass

# 3. Check OPTION_Y.TSK, OPTION_B.TSK for ASCII/Shift-JIS strings or referenced files!
for fn in ("OPTION_Y.TSK", "OPTION_B.TSK", "MOGURO.TSK"):
    raw = (EXT / fn).read_bytes()
    import re
    strs = [m.group().decode("ascii") for m in re.finditer(rb"[A-Za-z0-9_.\- !?]{5,}", raw)]
    print(f"{fn:15s} ASCII strings:", [s for s in strs if any(c.isalpha() for c in s)][:20])

# 4. Check where Episode 2 (勇気は損気) and Episode 3 (化けた男) title cards are!
# Search WARASE0/1/2.TSK and BAKETA*.TSK for .CNS / .TSK / B_GR filenames!
for fn in ("WARASE0.TSK", "BAKETA.TSK", "BAKETA0.TSK"):
    raw = (EXT / fn).read_bytes()
    import re
    files = sorted(set(m.group().decode("ascii") for m in re.finditer(rb"[A-Z0-9_]{3,8}\.(?:TSK|CNS|DAT|BIN)", raw)))
    print(f"{fn:15s} refs:", files[:25])
