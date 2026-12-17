import os, struct, json
from pathlib import Path

EXT = Path(r"H:\salesman\work\extracted")

# 1. Compare MSCDM.BIN, B_MSCDM., TN_MSCDM.BIN!
m1 = (EXT / "MSCDM.BIN").read_bytes()
m2 = (EXT / "B_MSCDM.").read_bytes()
m3 = (EXT / "TN_MSCDM.BIN").read_bytes()
print("MSCDM sizes:", len(m1), len(m2), len(m3))
print("MSCDM == B_MSCDM.:", m1 == m2, "diffs:", sum(a!=b for a,b in zip(m1,m2)))
print("MSCDM == TN_MSCDM.BIN:", m1 == m3, "diffs:", sum(a!=b for a,b in zip(m1,m3)))

# 2. Check VDP register writes across ALL Main CPU executables!
# Specifically look for $82xx (Plane A), $83xx (Window), $84xx (Plane B), $85xx (SAT), $8Dxx (HScroll), $90xx (Plane size), $91xx/$92xx (Window pos)!
manifest = json.loads(Path(r"H:\salesman\work\manifest.json").read_text())
print("\n=== VDP Registers in Main CPU Modules ===")
for e in manifest["files"]:
    name = e["name"]
    if name.endswith((".PCM", ".CNS", ".SEQ", ".DAT", ".TXT", ".MSG")) or (name.startswith("BAKE") and name[4:5].isdigit()):
        continue
    raw = (EXT / e["local_name"]).read_bytes()
    if b"\x00\xc0\x00\x04" not in raw:
        continue
    # Find VDP init tables: sequences of 80xx 81xx 82xx 83xx 84xx 85xx ... OR immediate moves to VDP
    # Look for byte patterns 0x82, _, 0x83, _, 0x84, _ (consecutive VDP reg words) or 0x80, _, 0x81, _
    regs = {}
    for i in range(0, len(raw)-20, 2):
        # Check if we see a run of VDP reg writes 80..92
        if raw[i] == 0x80 and raw[i+2] == 0x81 and raw[i+4] == 0x82:
            tbl = {}
            for k in range(24):
                if i + k*2 + 2 <= len(raw) and raw[i+k*2] == 0x80 + k:
                    tbl[k] = raw[i+k*2+1]
            if len(tbl) >= 16:
                pa = (tbl[2] & 0x38) << 10
                win = (tbl[3] & 0x3E) << 10
                pb = (tbl[4] & 0x07) << 13
                sat = (tbl[5] & 0x7F) << 9
                hs = (tbl[13] & 0x3F) << 10
                sz = tbl[16]
                w_sz = {0:32, 1:64, 3:128}.get(sz & 3, sz & 3)
                h_sz = {0:32, 1:64, 3:128}.get((sz >> 4) & 3, (sz >> 4) & 3)
                regs[i] = f"A=${pa:04X} W=${win:04X} B=${pb:04X} SAT=${sat:04X} HS=${hs:04X} {w_sz}x{h_sz} r11=${tbl.get(17,0):02X} r12=${tbl.get(18,0):02X}"
    # Also check for ANY reference to $FFF400..$FFFC20 in raw!
    ram_refs = []
    for i in range(0, len(raw)-2, 2):
        w = struct.unpack(">H", raw[i:i+2])[0]
        if 0xF400 <= w <= 0xFC20:
            # Check if preceded by 00FF (long addr $00FFF400..$00FFFC20)
            if i >= 2 and raw[i-2:i] == b"\x00\xff":
                ram_refs.append((i-2, f"$00FF{w:04X}"))
    # Also check for $FD08 occurrences
    fd08_cnt = raw.count(b"\x00\xff\xfd\x08")
    if regs or ram_refs:
        print(f"{name:14s} (fd08={fd08_cnt:2d}) RAM_CONFLICTS={len(ram_refs):2d} {ram_refs[:4]}")
        for off, desc in list(regs.items())[:3]:
            print(f"    @0x{off:05X}: {desc}")
