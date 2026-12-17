from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000

EXT = Path(r"H:\salesman\work\extracted")
md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)

# Check where TANOMOSI.TSK and WARASE0.TSK write to $FFFD08 (VBlank vectors) and what those VBlank handlers do!
for name in ("TANOMOSI.TSK", "WARASE0.TSK", "WSTITLE.TSK"):
    raw = (EXT / name).read_bytes()
    print(f"=== {name} ({len(raw)}B) ===")
    pos = 0
    while True:
        idx = raw.find(b"\x00\xff\xfd\x08", pos)
        if idx < 0: break
        start = max(0, idx - 8)
        print(f"  @0x{idx:05X}: {raw[start:idx+8].hex()}")
        for insn in md.disasm(raw[start:idx+10], start):
            print(f"    0x{insn.address:05X}: {insn.mnemonic} {insn.op_str}")
        pos = idx + 2
