import struct, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, r"H:\salesman\work\scripts")
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\final_leftovers")

# 1. Decode TN_OPEN0.TSK bio text map at 0x129F0..0x12B8E!
dec_tn = lz77_decomp((EXT / "TN_OPEN0.TSK").read_bytes(), True)
# Notice 0x12B8E - 0x129F0 = 0x19E = 414 bytes = 207 words. Wait: check where 0x129F0 starts in TANOMOSI.TSK!
tano = (EXT / "TANOMOSI.TSK").read_bytes()
for i in range(0, len(tano)-4, 2):
    v = struct.unpack(">I", tano[i:i+4])[0]
    if 0x00211000 <= v <= 0x00213650:
        print(f"TANOMOSI ptr @0x{i:04X}: dec=0x{v-0x200200:05X} next={tano[i+4:i+14].hex()}")

# 2. Decode YS_KIJI4.CNS, YS_KIJI7.CNS, KIJI_1.CNS (nametable + tiles format!)
for fn in ("YS_KIJI4.CNS", "YS_KIJI7.CNS", "KIJI_1.CNS"):
    d = lz77_decomp((EXT / fn).read_bytes(), False)
    # In SKYDIVER / YS_*, 40x28 nametable = 2240 bytes (0x8C0) at offset 0, followed by tiles at 0x8C0!
    ws = struct.unpack(">1120H", d[:2240])
    mx = max(w & 0x7FF for w in ws)
    print(f"{fn:14s}: len=0x{len(d):X}, map0..0x8C0 max_tid={mx}, 0x8C0+(mx+1)*32=0x{0x8C0+(mx+1)*32:X}")
    # Try tile_base = 0x8C0 - 32 (if tid 1 starts at 0x8C0) and 0x8C0 (if tid 0 starts at 0x8C0)
    for tbase_delta in (0, -32):
        toff0 = 0x8C0 + tbase_delta
        if toff0 + mx*32 + 32 <= len(d):
            img = Image.new("RGB", (320, 224), (10, 0, 20))
            px = img.load()
            for r in range(28):
                for c in range(40):
                    w = ws[r*40+c]
                    tid = w & 0x7FF
                    hf, vf = (w>>11)&1, (w>>12)&1
                    toff = toff0 + tid*32
                    if toff < 0 or toff+32 > len(d): continue
                    for y in range(8):
                        sy = 7-y if vf else y
                        for x in range(4):
                            b = d[toff + sy*4 + x]
                            x0 = (7-x*2) if hf else x*2
                            x1 = (7-(x*2+1)) if hf else x*2+1
                            px[c*8+x0, r*8+y] = ((b>>4)*17,)*3
                            px[c*8+x1, r*8+y] = ((b&0xF)*17,)*3
            img.save(OUT / f"{fn}_map_d{tbase_delta}.png")

# Also check YS_KIJI7.CNS after the first screen (len=0xF180!), and YS_KIJI8.CNS after 0x8C00!
d7 = lz77_decomp((EXT / "YS_KIJI7.CNS").read_bytes(), False)
d8 = lz77_decomp((EXT / "YS_KIJI8.CNS").read_bytes(), False)
print("YS_KIJI8 @0x8C00 first32:", d8[0x8C00:0x8C20].hex())

# 3. Inspect exact DCOPY.TSK vs DLOAD.TSK Moguro speech bubble script bytes!
dc = (EXT / "DCOPY.TSK").read_bytes()
dl = (EXT / "DLOAD.TSK").read_bytes()
s_dc = dc[0x53D0:0x5610]
s_dl = dl[0x5004:0x5244]
diffs = [(i, hex(s_dc[i]), hex(s_dl[i])) for i in range(len(s_dc)) if s_dc[i] != s_dl[i]]
print(f"DCOPY vs DLOAD bubble script diffs ({len(diffs)}):", diffs[:12])
# Find where Page 1 starts (800c ca04)
p1 = dc.find(b"\x80\x0c\xca\x04", 0x5380)
print(f"DCOPY Page 1 @0x{p1:04X}, DLOAD Page 1 @0x{dl.find(b'\x80\x0c\xca\x04', 0x4FC0):04X}")
# Dump all 16-bit words from 0x53DE..0x560E in DCOPY.TSK!
ws_dc = struct.unpack(f">{(0x560E-0x53DE)//2}H", dc[0x53DE:0x560E])
print("DCOPY bubble script words (0x53DE..0x560E):")
for i in range(0, len(ws_dc), 16):
    print(f"  0x{0x53DE+i*2:04X}: " + " ".join(f"{w:04X}" for w in ws_dc[i:i+16]))
