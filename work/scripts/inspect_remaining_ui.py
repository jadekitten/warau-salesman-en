import os, struct
from pathlib import Path
from PIL import Image
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp, render_tiles

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\remaining_ui")
OUT.mkdir(parents=True, exist_ok=True)

for name, il1 in [
    ("TN_FONT.TSK", False), ("TN_FONT.TSK", True),
    ("TN_CURSO.TSK", True),
    ("TN_OPEN.TSK", True), ("TN_OPEN0.TSK", True),
    ("BK_OPEN.TSK", True),
    ("YS_MENU.BIN", False),
    ("MOGURO0.TSK", True), ("MOGURO1.TSK", True), ("MOGURO2.TSK", True), ("MOGURO3.TSK", True), ("MOGURO4.TSK", True),
]:
    raw = (EXT / name).read_bytes()
    try:
        dec = lz77_decomp(raw, init_lit1=il1)
        tag = f"{name}_il{int(il1)}"
        print(f"{tag:20s}: raw={len(raw):6d} -> dec={len(dec):6d} (0x{len(dec):X})")
        if len(dec) >= 256 and name in ("TN_FONT.TSK", "TN_CURSO.TSK", "YS_MENU.BIN", "MOGURO0.TSK", "MOGURO3.TSK", "MOGURO4.TSK"):
            nt = min(len(dec)//32, 512)
            render_tiles(dec, 0, nt, cols=32).save(OUT / f"{tag}_tiles.png")
    except Exception as e:
        print(f"{name} il={il1}: err {e}")
