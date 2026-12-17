from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import struct

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

def disasm_slice(data, base, start, count=80):
    for i, ins in enumerate(md.disasm(data[start:], base + start)):
        if i >= count:
            break
        print(f"  {ins.address:06X}: {ins.bytes.hex():16s} {ins.mnemonic:10s} {ins.op_str}")

print("=== Check if MSCDS.BIN == B_MSCDS == TN_MSCDS.BIN ===")
m1 = (EXT / "MSCDS.BIN").read_bytes()
m2 = (EXT / "B_MSCDS").read_bytes()
m3 = (EXT / "TN_MSCDS.BIN").read_bytes()
print("MSCDS == B_MSCDS:", m1 == m2, "MSCDS == TN_MSCDS:", m1 == m3)
print("Disasm MSCDS.BIN (assuming loaded at some Sub RAM addr, base=0):")
disasm_slice(m1, 0, 0, 80)

print("\n=== Check SP.bin usercall table ($6032..$6280) ===")
sp = Path(r"H:\salesman\work\boot\SP.bin").read_bytes()
disasm_slice(sp, 0x6000, 0x202, 80)

print("\n=== Find where PCM voice filenames are referenced in SUB_SYS, TANOMOSI, BAKETA ===")
for fn in ["SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK"]:
    d = (EXT / fn).read_bytes()
    print(f"\n--- {fn} ---")
    for pat in [b"OPEN0001", b"PROL0001", b"YUKI0001", b"TANO0005", b"BAKE0000", b"B_OPV06", b"KARA0010"]:
        idx = d.find(pat)
        if idx != -1:
            print(f"  {pat.decode()} at file offset 0x{idx:X}")
    # Also find all 0xFF0001..0xFF001F (Sub PCM) or 0x00FF0000? Let's search for 0x00FF00xx and $8000..$802F
    # Search for calls to $5f3a
    pos = 0
    calls = []
    while True:
        idx = d.find(b"\x4e\xb8\x5f\x3a", pos)
        if idx == -1: break
        calls.append(hex(idx))
        pos = idx + 2
    print(f"  jsr $5f3a offsets: {calls[:20]} (total {len(calls)})")
