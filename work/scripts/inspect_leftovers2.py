import struct, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, r"H:\salesman\work\scripts")
from inspect_dcopy_dload_full import lz77_decomp, render_tiles

EXT = Path(r"H:\salesman\work\extracted")
OUT = Path(r"H:\salesman\work\ui_audit\final_leftovers")
OUT.mkdir(parents=True, exist_ok=True)

# 1. Decode TN_OPEN0.TSK bio card!
# Earlier TANOMOSI.TSK showed:
#   code 0x5DC2: dec=0x0E380 ...
#   code 0x5DCC: dec=0x0F360 ...
#   code 0x5E96: dec=0x0E900 ...
#   code 0x606A: dec=0x10320 extra=800c 280c e000 0000  (40x12! Wait: 0x10320 is inside 0xF820..0x10F5F?! No, check!)
#   code 0x609E: dec=0x10F60 extra=800c 281c e000 016e  (40x28 +0x16E)
#   code 0x60B4: dec=0x12130 extra=800c 281c e000 416e  (40x28 pal2 +0x16E)
# Let's check 0x10F60 and 0x12130 with tile_base=0 (and tile_add=0x16E)!
dec_tn = lz77_decomp((EXT / "TN_OPEN0.TSK").read_bytes(), True)
for tag, moff, tadd in [("bio_10F60", 0x10F60, 0x16E), ("bio_12130", 0x12130, 0x16E)]:
    img = Image.new("RGB", (320, 224), (15, 0, 25))
    px = img.load()
    for r in range(28):
        for c in range(40):
            w = struct.unpack(">H", dec_tn[moff + (r*40+c)*2 : moff + (r*40+c)*2 + 2])[0]
            tid = (w & 0x7FF) + tadd
            hf, vf = (w>>11)&1, (w>>12)&1
            toff = tid * 32
            if toff + 32 > len(dec_tn): continue
            for y in range(8):
                sy = 7-y if vf else y
                for x in range(4):
                    b = dec_tn[toff + sy*4 + x]
                    x0 = (7-x*2) if hf else x*2
                    x1 = (7-(x*2+1)) if hf else x*2+1
                    px[c*8+x0, r*8+y] = ((b>>4)*17,)*3
                    px[c*8+x1, r*8+y] = ((b&0xF)*17,)*3
    img.save(OUT / f"tn_{tag}.png")

# Check where the bio text tiles 0xE380..0xF820 are referenced in TN_OPEN0.TSK!
# Notice 0xE380 / 32 = 0x71C (1820), 0xF820 / 32 = 0x7C1 (1985).
# Let's check what maps sit between 0x10F60 and 0x12B8E!
# 0x10F60 + 2240 (0x8C0) = 0x11820!
# 0x11820 .. 0x12130 = 0x910 bytes!
# 0x12130 + 0x8C0 = 0x129F0!
# 0x129F0 .. 0x12B8E = 0x19E bytes = 414 bytes (207 words -> 20 cols x 10 rows or 40x5?!)
print("Gap 0x11820..0x12130 len:", hex(0x12130 - 0x11820), "first16w:", [hex(w) for w in struct.unpack(">16H", dec_tn[0x11820:0x11840])])
print("Gap 0x129F0..0x12B8E len:", hex(0x12B8E - 0x129F0), "first16w:", [hex(w) for w in struct.unpack(">16H", dec_tn[0x129F0:0x12A10])])
# Wait! Render 0x129F0 as a tilemap using tile_base 0xE380 / 0xE900 / 0xF360!
# Check max word in 0x129F0..0x12B8E:
ws_gap = struct.unpack(">207H", dec_tn[0x129F0:0x12B8E])
print("0x129F0 words min/max:", min(w&0x7FF for w in ws_gap), max(w&0x7FF for w in ws_gap))

# 2. Check YS_OP_00.CNS, YS_OP_01.CNS, YS_OP_02.CNS as 4-tile strips!
for fn in ("YS_OP_00.CNS", "YS_OP_01.CNS", "YS_OP_02.CNS"):
    d = lz77_decomp((EXT / fn).read_bytes(), False)
    # Check where strips start (maybe palette 128B or header, or raw 0x1400 strips!)
    # Notice YS_OP_00 = 0x9AA0, YS_OP_01 = 0xE860, YS_OP_02 = 0xEA90
    # Render first 0x8C00 bytes as 4-tile strips, and tail tiles!
    render_tiles(d, 0, min(len(d)//32, 1024), cols=32).save(OUT / f"{fn}_t0.png")
    if len(d) > 32768:
        render_tiles(d, 32768, min((len(d)-32768)//32, 1024), cols=32).save(OUT / f"{fn}_t1.png")

# 3. Check YS_KIJI4.CNS, YS_KIJI7.CNS, YS_KIJI8.CNS, KIJI_1.CNS structure!
for fn in ("YS_KIJI4.CNS", "YS_KIJI7.CNS", "YS_KIJI8.CNS", "KIJI_1.CNS"):
    d = lz77_decomp((EXT / fn).read_bytes(), False)
    print(f"{fn:14s}: dec=0x{len(d):X} ({len(d)}B) mod 0x1400 = 0x{len(d)%0x1400:X}, first32={d[:32].hex()}")
    # In YS_KIJI8.CNS_strip.png, row 0 was right at offset 0! Wait: what about strips 7..12 of YS_KIJI7/8?
    # 0xF180 / 0x1400 = 12 strips! Let's render ALL strips (width 320, height n_strips*32) for YS_KIJI4, 7, 8, KIJI_1!
    n_st = len(d) // 0x1400
    if n_st >= 1:
        img = Image.new("RGB", (320, n_st * 32))
        px = img.load()
        for strip in range(n_st):
            for col in range(40):
                for r in range(4):
                    base = strip*0x1400 + col*0x80 + r*0x20
                    for y in range(8):
                        for x in range(4):
                            b = d[base + y*4 + x]
                            px[col*8 + x*2, (strip*4+r)*8 + y] = ((b>>4)*17,)*3
                            px[col*8 + x*2+1, (strip*4+r)*8 + y] = ((b&0xF)*17,)*3
        img.save(OUT / f"{fn}_allstrips.png")
print("Done!")
