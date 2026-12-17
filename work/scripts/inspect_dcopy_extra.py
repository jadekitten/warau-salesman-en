import os, struct
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp

dec = lz77_decomp(open(r'H:\salesman\work\extracted\DCOPY0.TSK', 'rb').read(), True)
dc = open(r'H:\salesman\work\extracted\DCOPY.TSK', 'rb').read()
dl = open(r'H:\salesman\work\extracted\DLOAD.TSK', 'rb').read()

# Check bytes around 0x10D28 in DCOPY0.TSK — notice earlier tail 64 bytes had:
# 70 00 71 00 72 00 ... THAT'S ODD-ALIGNED! Wait: why is 0x10D28 odd-aligned?
# Because DLOAD0.TSK len is 0xFC49 (odd!), and DCOPY0.TSK appended tiles + maps at 0xFC49?
# Let's check 0xFC40..0xFC70 and 0x10D10..0x10D40!
print('0xFC40..0xFC80:', dec[0xFC40:0xFC80].hex())
print('0x10D18..0x10D50:', dec[0x10D18:0x10D50].hex())
# Check if 0x10D28+1 (or -1) has clean big-endian tilemap words!
for delta in (-2, -1, 0, 1, 2):
    ws = struct.unpack('>16H', dec[0x10D28+delta : 0x10D28+delta+32])
    print(f'delta={delta:+d}: {[hex(w) for w in ws]}')

# Wait: earlier in DCOPY.TSK we saw:
# code 0x476C -> WordRAM+0x0FE48
# code 0x54CA -> WordRAM+0x1001C
# code 0x590A -> WordRAM+0x10DE0
# code 0x619C -> WordRAM+0x10F28 (minus 0x200 = 0x10D28!)
# WAIT! Where are the tiles for 0x10D28..0x110B8?!
# Let's check if 0xFC48..0x10D28 are 4bpp tiles (length = 0x10E0 = 135 tiles = 4320 bytes?!)
# WAIT: 0x0FE48 - 0x0200 = 0x0FC48!!
# OMG!! 0x0FC48..0x10D27 IS EXTRA TILES IN DCOPY0.TSK!!
# Let's check what tile_base DCOPY.TSK loads 0x0FC48 to in VRAM!
for addr in [0x476C, 0x54CA, 0x590A, 0x58AE, 0x58F4, 0x5916]:
    print(f'DCOPY code around 0x{addr:04X}:', dc[addr-16:addr+32].hex())

# Render 0x10D28..0x110B8 using tiles starting at 0x0FC48 (Wait: +0x0D6? Let's check!)
# Notice 0x10D28+1 has big-endian words? Let's test both dec[0xFC49:] and dec[0xFC48:]!
OUT = r'H:\salesman\work\ui_audit\save_ui'
def render_extra(tile_off, map_off, w, h, word_delta=0, tsub=0):
    img = Image.new('RGB', (w*8, h*8), (15, 0, 25))
    px = img.load()
    for r in range(h):
        for c in range(w):
            pos = map_off + (r*w + c)*2 + word_delta
            if pos + 2 > len(dec): continue
            word = struct.unpack('>H', dec[pos:pos+2])[0]
            tid = (word & 0x7FF) - tsub
            if tid < 0: continue
            toff = tile_off + tid * 32
            if toff + 32 > len(dec): continue
            for y in range(8):
                for x in range(4):
                    b = dec[toff + y*4 + x]
                    px[c*8 + x*2, r*8 + y] = ((b>>4)*17,)*3
                    px[c*8 + x*2+1, r*8 + y] = ((b&0xF)*17,)*3
    return img

# Wait: check 0xFC49..0x10D29 (length = 0x10E0 = 135 tiles!) vs 0xFC48..0x10D28!
# Check the first 32 bytes at 0xFC48 vs 0xFC49
print('0xFC48[:32]:', dec[0xFC48:0xFC68].hex())
print('0xFC49[:32]:', dec[0xFC49:0xFC69].hex())
# Check the last byte of dec!
print('last 8 bytes:', dec[-8:].hex())
# Check if dec[0xFC49:] has the 135 tiles (0x10E0 bytes -> ends at 0x10D29!)
# Wait: 0x10D29 + 0x98 + 0x98 + 0x130 + 0x130 = 0x10D29 + 0x390 = 0x110B9 == len(dec)!!
print('0x10D29 + 0x390 =', hex(0x10D29 + 0x390), 'len(dec) =', hex(len(dec)))

canvas = Image.new('RGB', (320, 400), (0, 20, 40))
y = 4
for off, w, h in [(0x10D29, 38, 2), (0x10DC1, 38, 2), (0x10E59, 38, 4), (0x10F89, 38, 4)]:
    im = render_extra(0xFC49, off, w, h, 0, 0)
    canvas.paste(im, (4, y))
    y += im.height + 8
# Also test off-1 with tile_off=0xFC48 just in case
for off, w, h in [(0x10D28, 38, 2), (0x10DC0, 38, 2), (0x10E58, 38, 4), (0x10F88, 38, 4)]:
    im = render_extra(0xFC48, off, w, h, 0, 0)
    canvas.paste(im, (4, y))
    y += im.height + 8
canvas.save(os.path.join(OUT, 'dcopy_extra_4msgs.png'))
print('Saved dcopy_extra_4msgs.png')
