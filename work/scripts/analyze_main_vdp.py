from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
import struct

md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
EXT = Path(r"H:\salesman\work\extracted")

def inspect_vdp_regs(name):
    d = (EXT / name).read_bytes()
    # Find VDP register writes: 16-bit constants 0x8000..0x97FF immediately before or in tables
    # Specifically look for instructions moving immediate word #$8xxx/$9xxx to VDP ctrl or register tables
    # Also find sequences of 80xx 81xx 82xx 83xx 84xx 85xx ...
    tables = []
    for i in range(0, len(d) - 24, 2):
        w = struct.unpack(">12H", d[i:i+24])
        if (w[0] & 0xFF00) == 0x8000 and (w[1] & 0xFF00) == 0x8100 and (w[2] & 0xFF00) == 0x8200 and (w[3] & 0xFF00) == 0x8300:
            # Dump up to 24 regs
            regs = []
            for j in range(24):
                if i + j*2 + 2 <= len(d):
                    val = struct.unpack(">H", d[i+j*2:i+j*2+2])[0]
                    if 0x8000 <= val <= 0x97FF:
                        regs.append(val)
                    else:
                        break
            tables.append((i, regs))
    # Also check for reg $91/$92 writes (window H/V)
    win_writes = []
    for i in range(0, len(d) - 2, 2):
        val = struct.unpack(">H", d[i:i+2])[0]
        if (val & 0xFE00) == 0x9200 and (val & 0xFF) != 0:
            win_writes.append((hex(i), hex(val)))
    print(f"=== {name} (len=0x{len(d):X}) ===")
    for off, regs in tables[:3]:
        rdict = {((r >> 8) & 0x1F): (r & 0xFF) for r in regs}
        plane_a = (rdict.get(2, 0) & 0x38) << 10
        window  = (rdict.get(3, 0) & 0x3E) << 10
        plane_b = (rdict.get(4, 0) & 0x07) << 13
        sat     = (rdict.get(5, 0) & 0x7F) << 9
        hscroll = (rdict.get(13, 0) & 0x3F) << 10
        mode4   = rdict.get(12, 0)
        psz     = rdict.get(16, 0)
        wh      = rdict.get(17, 0)
        wv      = rdict.get(18, 0)
        bgcol   = rdict.get(7, 0)
        print(f"  VDP table @ 0x{off:X} ({len(regs)} regs): A=${plane_a:04X} W=${window:04X} B=${plane_b:04X} SAT=${sat:04X} HSC=${hscroll:04X} M4=${mode4:02X} SZ=${psz:02X} WH=${wh:02X} WV=${wv:02X} BG=${bgcol:02X}")
    if not tables:
        # Check for byte-based VDP reg tables (04 74 30 3C 07 ...)
        print("  No word-based 80xx/81xx/82xx/83xx table found.")
    # Find $FD08 writes
    fd08 = [hex(i) for i in range(0, len(d)-2, 2) if d[i:i+2] == b"\xfd\x08"]
    print(f"  $FD08 refs: {fd08[:10]}")

for fn in ["PROLOGUE.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK", "WARASE0.TSK", "B_PRG00", "B_PRG10", "B_PRG30"]:
    inspect_vdp_regs(fn)
