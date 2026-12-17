from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import struct

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")
SP_PATH = Path(r"H:\salesman\work\boot\SP.bin")

sub_mods = ["AUTOEXEC.BIN", "SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK", "DCOPY.TSK", "DLOAD.TSK"]

print("=== 1. Check ALL $5F78 (Sub INT2) references in SP.bin and Sub modules ===")
for name, d in [("SP.bin", SP_PATH.read_bytes())] + [(fn, (EXT / fn).read_bytes()) for fn in sub_mods]:
    hits = []
    for i in range(0, len(d)-2, 2):
        if d[i:i+2] == b"\x5f\x78":
            hits.append((hex(i), d[max(0,i-6):i+2].hex()))
    print(f"  {name:15s}: {len(hits)} hits -> {hits}")

print("\n=== 2. Check ALL $8024..$802B / $A12024..$A1202B references across ALL code files ===")
for p in sorted(EXT.iterdir()):
    if p.name.startswith("BAKE") and p.name[4:5].isdigit(): continue
    if p.suffix in (".PCM", ".CNS", ".SEQ", ".DAT", ".TXT", ".MSG"): continue
    d = p.read_bytes()
    sub_hits = []
    main_hits = []
    for i in range(0, len(d)-4, 2):
        # Check $8024..$802B (word or long $00FF8024..$00FF802B)
        if d[i] == 0x80 and 0x24 <= d[i+1] <= 0x2B:
            # Verify it's actually an address operand (preceded by common 68k opcode or $00FF)
            if i >= 2 and d[i-2:i] == b"\x00\xff":
                sub_hits.append((hex(i-2), f"$FF80{d[i+1]:02X}"))
            elif i >= 2 and d[i-2] in (0x21, 0x31, 0x11, 0x30, 0x20, 0x10, 0x41, 0x42):
                sub_hits.append((hex(i), f"$80{d[i+1]:02X}.w"))
        if d[i:i+3] == b"\x00\xa1\x20" and 0x24 <= d[i+3] <= 0x2B:
            main_hits.append((hex(i), f"$A120{d[i+3]:02X}"))
    if sub_hits or main_hits:
        print(f"  {p.name:15s}: sub={sub_hits[:6]} main={main_hits[:6]}")

print("\n=== 3. Check ALL Main CPU files with $FD08 writes ===")
fd08_files = []
for p in sorted(EXT.iterdir()):
    if p.name.startswith("BAKE") and p.name[4:5].isdigit(): continue
    if p.suffix in (".PCM", ".CNS", ".SEQ", ".DAT", ".TXT", ".MSG"): continue
    d = p.read_bytes()
    if b"\x00\xc0\x00\x04" not in d:
        continue
    # Count exact 32-bit 00FFFD08 and 16-bit 21c8fd08 / 21fc...fd08
    c_long = d.count(b"\x00\xff\xfd\x08")
    c_short = d.count(b"\x21\xc8\xfd\x08")
    fd08_files.append((p.name, c_long, c_short))
print(f"Total Main CPU code files with $FD08: {len(fd08_files)}")
for n, cl, cs in fd08_files:
    if not n.startswith("B_PRG") or n in ("B_PRG00", "B_PRG40"):
        print(f"  {n:15s}: 00FFFD08={cl}, 21C8FD08={cs}")
bprg_counts = set((cl, cs) for n, cl, cs in fd08_files if n.startswith("B_PRG"))
print(f"  All 36 B_PRG* (00FFFD08, 21C8FD08) counts: {bprg_counts}")

print("\n=== 4. Check if ANY file starts with SUB!WS93 ===")
hits = [p.name for p in EXT.iterdir() if p.is_file() and p.read_bytes()[:8] == b"SUB!WS93"]
print("  Collisions:", hits)
