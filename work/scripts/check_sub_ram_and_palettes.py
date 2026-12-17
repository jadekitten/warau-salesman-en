from pathlib import Path
import struct

EXT = Path(r"H:\salesman\work\extracted")

# 1. Check exact Sub CPU RAM map across ALL Sub CPU programs!
# Remember:
#   $000000..$005FFF: Sub CPU BIOS
#   $006000..$0064E5: SP.bin code
#   $0064E6..$013FA5: SP.bin ISO9660 file table (3500 entries * 16 = $DAC0 bytes)
#   $014000..$01BFFF: Loaded module (SUB_SYS.BIN / TANOMOSI.TSK / BAKETA.TSK / MOGURO / WSTITLE)
#   $01C000..$01CFFF: AUTOEXEC.BIN + work RAM
#   $01D000..$01FFFF: MSCDM.BIN + PCM work RAM ($1F700..$1FFFF)
#   $020000..$07FFFF: 384 KB of data/PCM buffers!
# Let's check EVERY 32-bit address in $020000..$07FFFF referenced in SP.bin, AUTOEXEC, SUB_SYS, TANOMOSI, BAKETA, BAKETA17, MOGURO, WSTITLE!
print("=== Sub CPU RAM $020000..$07FFFF address references ===")
for fn in ["AUTOEXEC.BIN", "SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK", "MOGURO.TSK", "WSTITLE.TSK", "DCOPY.TSK", "DLOAD.TSK"]:
    d = (EXT / fn).read_bytes()
    # Only scan the Sub CPU portion (before Main CPU code, or scan all and filter)
    addrs = set()
    for i in range(0, len(d)-4, 2):
        v = struct.unpack(">I", d[i:i+4])[0]
        if 0x00020000 <= v <= 0x0007FFFF and (v & 0xFF) == 0:
            addrs.add(v)
    print(f"  {fn:15s}: {[hex(a) for a in sorted(addrs)]}")

# 2. Check SP.bin size & free space in SP.bin ($006000..$00DFFF on disc is 0x7800 bytes!)
sp = Path(r"H:\salesman\work\boot\SP.bin").read_bytes()
last_nz = max(i for i, b in enumerate(sp) if b != 0)
print(f"\nSP.bin total size = 0x{len(sp):X} ({len(sp)} bytes), last non-zero byte at 0x{last_nz:X} (Sub addr 0x{0x6000+last_nz:X})!")
print(f"Wait: SP.bin code ends at ~0x64E6, and $64E6..$13FA5 is zeroed & filled with ISO table (3500 entries, only 3292 used)!")
print(f"So entries 3292..3499 = 208 * 16 = 3,328 bytes at $132A6..$13FA5 are COMPLETELY FREE in Sub RAM!")
print(f"AND what about $013FA6..$013FFF? That's 90 bytes. What about $007000..$013FFF on disc? SP.bin has 0x7800 bytes loaded at $6000..$D7FF!")

# 3. Check IP.bin size & free space!
ip = Path(r"H:\salesman\work\boot\IP.bin").read_bytes()
ip_last_nz = max(i for i, b in enumerate(ip) if b != 0)
print(f"\nIP.bin total size = 0x{len(ip):X} ({len(ip)} bytes), last non-zero at 0x{ip_last_nz:X}")
# Remember IP copies 0x19C words (0x338 bytes) from IP+0x2A2 to $FFF000..$FFF337!
print(f"IP resident code ends at IP+0x{0x2A2+0x338:X} = 0x{0x2A2+0x338:X} (IP len = 0x{len(ip):X})")
print(f"And IP.bin in sector 0..15: SP starts at 0x800, so IP can be up to 0x600 bytes (currently 0x600), OR we can load our Main CPU subtitle engine from a file on CD via AUTOEXEC/SP!")
