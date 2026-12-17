r"""Inspects all UI/menu files: .CNS list, MOGURO0..4, DCOPY0, DLOAD0, TN_TITLE, TN_OPT*, YS_MENU, M_MENU, fonts."""
from pathlib import Path

ext = Path(r"H:\salesman\work\extracted")

print("=== .BIN FILES ===")
for p in sorted(ext.glob("*.BIN")):
    print(f"  {p.name:16s} {p.stat().st_size:8d}B")

print("\n=== .CNS FILES (133) ===")
cns = sorted(ext.glob("*.CNS"))
for i in range(0, len(cns), 5):
    print("  " + "  ".join(f"{p.name:14s}" for p in cns[i:i+5]))

print("\n=== MENU / UI ASSET HEADERS ===")
targets = [
    "MOGURO0.TSK", "MOGURO1.TSK", "MOGURO2.TSK", "MOGURO3.TSK", "MOGURO4.TSK",
    "DCOPY0.TSK", "DLOAD0.TSK", "TN_TITLE.TSK", "TN_OPTIO.TSK",
    "TN_OPT0.TSK", "TN_OPT1.TSK", "TN_OPT2.TSK", "TN_FONT.TSK",
    "WS_MENU.CNS", "WS_MENU1.CNS", "WS_MENU2.CNS", "YS_MENU.BIN", "M_MENU.BIN",
    "FONT.DAT", "YS_FONT0.DAT", "YS_FONT1.DAT", "B_CFONT", "DOON.DAT",
]
for fn in targets:
    p = ext / fn
    if not p.exists():
        continue
    d = p.read_bytes()
    print(f"  {fn:15s} {len(d):7d}B  head={d[:16].hex()}")
