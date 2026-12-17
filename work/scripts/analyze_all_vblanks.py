from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import hashlib

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

# Find EVERY file in extracted/ that writes to $FD08 (VBlank vector on Main CPU)
# 68k encodings referencing $FD08: 21c8 fd08 (move.l a0, $fd08.w), 21fc xxxx xxxx fd08, 23fc xxxx xxxx 00ff fd08, etc.
vbl_files = []
for p in sorted(EXT.iterdir()):
    if p.name.startswith("BAKE") and p.name[4:5].isdigit(): continue
    if p.suffix == ".PCM": continue
    d = p.read_bytes()
    # Check for $C00004 (VDP ctrl) to be sure it contains Main CPU code
    if b"\x00\xc0\x00\x04" not in d:
        continue
    # Find all occurrences of $fd08 or $00fffd08
    hits = []
    for i in range(0, len(d)-2, 2):
        if d[i:i+2] == b"\xfd\x08":
            # check preceding opcode
            prev = d[max(0,i-4):i].hex()
            hits.append((hex(i), prev))
    vbl_files.append((p.name, len(d), hits))

print(f"Found {len(vbl_files)} files containing Main CPU VDP code:")
# Group by pattern of $FD08 hits and check if B_PRG* share identical engine prefix!
for name, sz, hits in vbl_files:
    if name.startswith("B_PRG") and name not in ("B_PRG00", "B_PRG01", "B_PRG40"):
        continue
    print(f"  {name:16s} size={sz:6d}  $FD08 hits={len(hits)}: {hits[:5]}")

# Check how identical B_PRG00..B_PRG40 are in their Main CPU kernel (first 0x1600 bytes)!
bprgs = sorted(p for p in EXT.iterdir() if p.name.startswith("B_PRG"))
print(f"\nChecking {len(bprgs)} B_PRG files:")
hashes = {}
for p in bprgs:
    d = p.read_bytes()
    # Check bytes 0x0000..0x1500
    h = hashlib.md5(d[:0x1000]).hexdigest()[:8]
    # Also check VBlank handler location
    hashes.setdefault(h, []).append(p.name)
for h, names in hashes.items():
    print(f"  First 0x1000 hash {h}: {len(names)} files ({names[:5]}...)")
