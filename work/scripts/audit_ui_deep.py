r"""Decompresses core UI .TSK files and scans all game executables for Japanese text strings (Shift-JIS / custom)."""
import re
from pathlib import Path

ext = Path(r"H:\salesman\work\extracted")

def decomp_lz(data: bytes, init_lit1: bool) -> tuple[bytes, int]:
    ring = bytearray(256); d0 = 0; out = bytearray(); pos = 0
    if init_lit1:
        b = data[pos]; pos += 1; out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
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
                out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            for _ in range(cmd):
                if pos >= len(data): break
                b = data[pos]; pos += 1
                out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(out), pos

print("=== DECOMPRESSING UI .TSK FILES ===")
ui_files = [
    ("MOGURO0.TSK", True), ("MOGURO1.TSK", True), ("MOGURO2.TSK", True),
    ("MOGURO3.TSK", True), ("MOGURO4.TSK", True),
    ("DCOPY0.TSK", True), ("DLOAD0.TSK", True),
    ("TN_TITLE.TSK", True), ("TN_OPTIO.TSK", False), ("TN_FONT.TSK", False),
    ("TN_OPT0.TSK", True), ("TN_OPT1.TSK", True), ("TN_OPT2.TSK", True),
    ("WS_MENU.CNS", False), ("WS_MENU1.CNS", False), ("WS_MENU2.CNS", False),
]
for fn, lit1 in ui_files:
    raw = (ext / fn).read_bytes()
    dec, used = decomp_lz(raw, lit1)
    print(f"  {fn:14s}: {len(raw):6d}B -> {len(dec):7d}B (consumed {used}/{len(raw)}, lit1={lit1})")

print("\n=== SCANNING EXECUTABLES FOR SHIFT-JIS STRINGS ===")
execs = [
    "MOGURO.TSK", "DCOPY.TSK", "DLOAD.TSK", "OPTION_Y.TSK", "OPTION_B.TSK",
    "WARASE0.TSK", "WARASE1.TSK", "WARASE2.TSK", "TANOMOSI.TSK",
    "BAKETA.TSK", "BAKETA0.TSK", "BAKETA1.TSK", "BAKETA17.TSK",
    "B_PRG00", "B_PRG01", "B_PRG05", "B_PRG10", "B_PRG25",
]
for fn in execs:
    p = ext / fn
    if not p.exists(): continue
    d = p.read_bytes()
    # Find runs of valid Shift-JIS (hiragana 829F..82F1, katakana 8340..8396, kanji 889F..9872)
    runs = []
    i = 0
    while i < len(d) - 1:
        b0, b1 = d[i], d[i+1]
        is_sj = ((b0 == 0x82 and 0x9F <= b1 <= 0xF1) or
                 (b0 == 0x83 and 0x40 <= b1 <= 0x96) or
                 (0x88 <= b0 <= 0x98 and 0x40 <= b1 <= 0xFC) or
                 (b0 == 0x81 and 0x40 <= b1 <= 0xAC))
        if is_sj:
            j = i
            while j < len(d) - 1:
                c0, c1 = d[j], d[j+1]
                if ((c0 == 0x82 and 0x4F <= c1 <= 0xF1) or
                    (c0 == 0x83 and 0x40 <= c1 <= 0x96) or
                    (0x88 <= c0 <= 0x98 and 0x40 <= c1 <= 0xFC) or
                    (c0 == 0x81 and 0x40 <= c1 <= 0xAC)):
                    j += 2
                else:
                    break
            if j - i >= 6:
                try:
                    txt = d[i:j].decode("cp932")
                    runs.append((i, txt))
                except Exception:
                    pass
            i = j
        else:
            i += 1
    print(f"  {fn:14s}: {len(runs):3d} Shift-JIS runs", [t for _, t in runs[:4]] if runs else "")
