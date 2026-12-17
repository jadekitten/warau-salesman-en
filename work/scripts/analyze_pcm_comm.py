from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import re

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

def disasm_slice(data, base, start, count=60):
    for i, ins in enumerate(md.disasm(data[start:], base + start)):
        if i >= count: break
        print(f"  {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic:10s} {ins.op_str}")

print("=== 1. Check RF5C164 PCM writes in SUB_SYS, TANOMOSI, BAKETA, BAKETA17 ===")
for fn in ["SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK"]:
    d = (EXT / fn).read_bytes()
    # In Sub CPU, RF5C164 registers are at $FF0001, $FF0003, $FF0005 (FDL), $FF0007 (FDH), $FF0009, $FF000B, $FF000D, $FF000F, $FF0011, and PCM RAM $FF2000..$FF3FFF
    pcm_ram = [hex(i) for i in range(0, len(d)-4, 2) if d[i:i+4] == b"\x00\xff\x20\x00"]
    pcm_ctl = [hex(i) for i in range(0, len(d)-4, 2) if d[i:i+3] == b"\x00\xff\x00" and d[i+3] in (1,3,5,7,9,0xb,0xd,0xf,0x11)]
    print(f"{fn:15s}: FF2000={pcm_ram[:6]}  FF00xx(odd)={[(x, hex(d[int(x,16)+3])) for x in pcm_ctl[:10]]}")

print("\n=== 2. Check Comm register usage ($8020..$802F on Sub, $A12020..$A1202F on Main) ===")
for fn in ["SUB_SYS.BIN", "PROLOGUE.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK", "WARASE0.TSK", "B_PRG00"]:
    d = (EXT / fn).read_bytes()
    sub_comm = sorted(set(f"${d[i+1]:02X}" for i in range(0, len(d)-2, 2) if d[i] == 0x80 and 0x0E <= d[i+1] <= 0x2F))
    main_comm = sorted(set(f"${d[i+3]:02X}" for i in range(0, len(d)-4, 2) if d[i:i+3] == b"\x00\xa1\x20" and 0x0E <= d[i+3] <= 0x2F))
    print(f"{fn:15s}: Sub $80xx={sub_comm}  Main $A120xx={main_comm}")

print("\n=== 3. Check where TANO0005 table (0x23DA in TANOMOSI) & BAKE0000 table (0x25AA in BAKETA) are referenced ===")
for fn, base, tbl_off in [("TANOMOSI.TSK", 0x14000, 0x23DA), ("BAKETA.TSK", 0x14000, 0x25AA)]:
    d = (EXT / fn).read_bytes()
    # Look for references near 0x14000 + tbl_off (or beginning of table)
    # Find start of filename table by walking backward in 8-byte steps
    pos = tbl_off
    while pos >= 8 and all(32 <= b < 127 for b in d[pos-8:pos]):
        pos -= 8
    print(f"{fn}: filename table starts at file off 0x{pos:X} (Sub addr 0x{base+pos:X}), first 64 bytes={d[pos:pos+64]}")
    addr = base + pos
    # Search for 4-byte address near addr (within +/- 0x100)
    hits = []
    for i in range(0, len(d)-4, 2):
        v = int.from_bytes(d[i:i+4], "big")
        if addr - 0x40 <= v <= addr + 0x40:
            hits.append((hex(i), hex(v)))
    print(f"  refs to table: {hits}")
