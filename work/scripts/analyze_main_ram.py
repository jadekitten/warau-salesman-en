from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import struct

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

# 1. Check all references to $FFF000..$FFFFFF in Main CPU modules!
main_mods = [
    "PROLOGUE.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK",
    "BAKETA0.TSK", "BAKETA1.TSK", "MOGURO.TSK", "WSTITLE.TSK",
    "WARASE0.TSK", "WARASE1.TSK", "WARASE2.TSK", "B_PRG00", "B_PRG23",
    "OPTION_B.TSK", "OPTION_Y.TSK", "DCOPY.TSK", "DLOAD.TSK"
]

print("=== 1. Check references to $FFF000..$FFFFFF (especially $FFF340..$FFFBFF) ===")
for fn in main_mods:
    d = (EXT / fn).read_bytes()
    high_refs = set()
    for i in range(0, len(d)-4, 2):
        v = struct.unpack(">I", d[i:i+4])[0]
        if 0x00FFF340 <= v <= 0x00FFFCFF:
            high_refs.add(hex(v))
    # Also check short signed word refs $F340..$FCFF after common opcodes (lea/move/tst/clr/cmp)
    print(f"  {fn:15s}: 32-bit refs in $FFF340..$FFFCFF = {sorted(high_refs)[:10]}")

print("\n=== 2. Inspect exact VBlank ($FD08) write instructions in key modules ===")
for fn in ["PROLOGUE.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "B_PRG00", "WARASE0.TSK", "MOGURO.TSK"]:
    d = (EXT / fn).read_bytes()
    print(f"\n--- {fn} ---")
    for i in range(0, len(d)-2, 2):
        if d[i:i+2] == b"\xfd\x08":
            start = max(0, i - 10)
            for ins in md.disasm(d[start:i+10], start):
                mark = " <<<" if ins.address <= i < ins.address + len(ins.bytes) else ""
                print(f"    {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic:10s} {ins.op_str}{mark}")

print("\n=== 3. Check Sub CPU RAM usage ($020000..$07FFFF) ===")
for fn in ["SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK", "AUTOEXEC.BIN"]:
    d = (EXT / fn).read_bytes()
    sub_addrs = set()
    for i in range(0, len(d)-4, 2):
        v = struct.unpack(">I", d[i:i+4])[0]
        if 0x00020000 <= v <= 0x0007FFFF and (v & 0xFFF) == 0:
            sub_addrs.add(hex(v))
    print(f"  {fn:15s}: Sub RAM 4KB-aligned refs $20000..$7FFFF = {sorted(sub_addrs)}")
