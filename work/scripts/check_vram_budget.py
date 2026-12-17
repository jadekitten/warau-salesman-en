from pathlib import Path
import struct

EXT = Path(r"H:\salesman\work\extracted")

# 1. Check all VDP VRAM write commands in PROLOGUE.BIN, TANOMOSI, BAKETA, B_PRG00, WARASE0
# A VDP VRAM write command longword is: bits 31..30 = 01, bits 29..16 = addr[13:0], bits 1..0 = addr[15:14]
# i.e. 0x40000000..0x7FFF0003
def decode_vdp_vram_cmd(val):
    if (val & 0xC000FFFC) == 0x40000000:
        addr = ((val >> 16) & 0x3FFF) | ((val & 0x0003) << 14)
        return addr
    return None

for fn in ["PROLOGUE.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "B_PRG00", "WARASE0.TSK", "MOGURO.TSK"]:
    d = (EXT / fn).read_bytes()
    addrs = sorted(set(
        a for i in range(0, len(d)-4, 2)
        if (a := decode_vdp_vram_cmd(struct.unpack(">I", d[i:i+4])[0])) is not None
    ))
    print(f"{fn:15s}: static VRAM write addrs = {[hex(a) for a in addrs]}")

# 2. Check max decompressed graphic sizes of HAIKEI*.CNS, YS_*.CNS, BA_S*.CNS, B_GR*
# Look at PROLOGUE.BIN's VRAM layout: SAT=$F800, HSC=$FC00, A=$C000, B=$E000, W=$F000
# Let's check PROLOGUE.BIN around VDP init & DMA routines!
pro = (EXT / "PROLOGUE.BIN").read_bytes()
print("\nPROLOGUE.BIN VDP reg table @ 0x53A8:")
for j in range(19):
    w = struct.unpack(">H", pro[0x53A8+j*2:0x53AA+j*2])[0]
    print(f"  reg ${(w>>8)&0x1F:02X} = ${w&0xFF:02X}")

# 3. Check how many bytes of tiles are typically in B_GR* or decompressed CNS files
# Remember TANOMOSI/BAKETA LZ decompressor at 0x15D32:
# byte b: 0 = end; bit7=0 -> copy b literals; bit7=1 -> match len=(b&0x7f)+2, dist=next_byte+1
def lz_decomp_len(buf):
    pos = 0
    out_len = 0
    n = len(buf)
    while pos < n:
        b = buf[pos]; pos += 1
        if b == 0: break
        if b & 0x80:
            if pos >= n: break
            pos += 1
            out_len += (b & 0x7F) + 2
        else:
            pos += b
            out_len += b
    return out_len

print("\nSample decompressed sizes of CNS/TSK scene packs:")
for pat in ["HAIKEI1.CNS", "HAIKEI5.CNS", "YS_S0102.CNS", "BA_S2101.CNS", "TN_SC00.TSK", "BK_SC00.TSK"]:
    p = EXT / pat
    if p.exists():
        d = p.read_bytes()
        print(f"  {pat:15s}: compressed={len(d):6d}, lz_len={lz_decomp_len(d):6d}")
