from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import struct

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

def disasm_slice(data, base, start, count=70):
    for i, ins in enumerate(md.disasm(data[start:], base + start)):
        if i >= count: break
        print(f"  {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic:10s} {ins.op_str}")

# Check how TANOMOSI.TSK plays voice clips! Look at its Sub CPU code (0x0000..0x2F00)
tano = (EXT / "TANOMOSI.TSK").read_bytes()
print("=== TANOMOSI.TSK entry (0x14000) ===")
disasm_slice(tano, 0x14000, 0, 50)

# Where does TANOMOSI.TSK call jsr $5f3a? We saw 0x72, 0x1CC0, 0x7106!
# Wait: 0x7106 is in the Main CPU part? Let's check what 0x1CC0 and 0x7106 are!
print("\n=== TANOMOSI.TSK around 0x1C70 ===")
disasm_slice(tano, 0x14000, 0x1C70, 50)

# Where does TANOMOSI.TSK reference $1F800 (sound driver) or PCM?
print("\n=== TANOMOSI.TSK refs to $1F800 / $14000+filename_table (0x163B2) ===")
for pat, name in [(b"\x00\x01\xf8\x00", "1F800"), (b"\x00\x01\xf8\x22", "1F822"), (b"\x00\x01\x63", "163xx"), (b"\x00\x01\x64", "164xx")]:
    offs = [hex(0x14000 + i) for i in range(0, len(tano)-len(pat), 2) if tano[i:i+len(pat)] == pat]
    if offs: print(f"  {name}: {offs[:12]}")

# Look at BAKETA.TSK around 0x9F0 (jsr $5f3a at 0xA26) and 0x1990 (jsr $5f3a at 0x19DC)
bake = (EXT / "BAKETA.TSK").read_bytes()
print("\n=== BAKETA.TSK around 0x9F0 ===")
disasm_slice(bake, 0x14000, 0x9F0, 45)
print("\n=== BAKETA.TSK around 0x19A0 ===")
disasm_slice(bake, 0x14000, 0x19A0, 45)
