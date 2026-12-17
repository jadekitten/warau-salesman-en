from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

def disasm_slice(data, base, start, count=80):
    for i, ins in enumerate(md.disasm(data[start:], base + start)):
        if i >= count: break
        print(f"  {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic:10s} {ins.op_str}")

# 1. Inspect SUB_SYS.BIN around 0x154F4..0x15700 (called by 0x14E0A PCM player) and RF5C164 PCM streaming
sub = (EXT / "SUB_SYS.BIN").read_bytes()
# Find where $1F700 is initialized or used in SUB_SYS.BIN (PCM streaming state!)
print("=== SUB_SYS.BIN refs to 0x1F700 ===")
pos = 0
offs = []
while True:
    idx = sub.find(b"\x00\x01\xf7\x00", pos)
    if idx == -1: break
    offs.append(idx)
    pos = idx + 2
print([hex(0x14000 + o) for o in offs])

print("\n=== SUB_SYS.BIN @ 0x15500..0x15660 (PCM streaming?) ===")
disasm_slice(sub, 0x14000, 0x1500, 80)

# 2. Check MSCDM.BIN where $1F700 or $FF0000 is accessed or where PCM streaming happens!
# Wait: does MSCDM.BIN play BGM/SFX, while SUB_SYS / TANOMOSI / BAKETA stream voice via $1F700 or BIOS?
# Check ALL occurrences of $FF000x or $00FF in SUB_SYS.BIN!
print("\n=== Check SUB_SYS.BIN for $1F800 / $1F822 / $5F22 ===")
pos = 0
while True:
    idx = sub.find(b"\x4e\xb8\x5f\x22", pos)
    if idx == -1: break
    # print 4 bytes before
    print(f"  0x{0x14000+idx:06X}: before={sub[idx-8:idx].hex()}")
    pos = idx + 2

# 3. Inspect PROLOGUE.BIN VBlank handler and main loop ($FD08 refs at 0xF6, 0x25E, 0x4896)
pro = (EXT / "PROLOGUE.BIN").read_bytes()
print("\n=== PROLOGUE.BIN start (loaded at $200000 or $FF0000?) ===")
disasm_slice(pro, 0x200000, 0, 50)
print("\n=== PROLOGUE.BIN around 0xF0 ($FD08) ===")
disasm_slice(pro, 0x200000, 0xE0, 35)
print("\n=== PROLOGUE.BIN around 0x250 ($FD08) ===")
disasm_slice(pro, 0x200000, 0x240, 35)
