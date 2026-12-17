import os, struct
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp

dec = lz77_decomp(open(r'H:\salesman\work\extracted\DCOPY0.TSK', 'rb').read(), True)
dc = open(r'H:\salesman\work\extracted\DCOPY.TSK', 'rb').read()
dl = open(r'H:\salesman\work\extracted\DLOAD.TSK', 'rb').read()

# Find where the 16x16 font tiles start in DCOPY0.TSK!
# Let's check tile_add values in the table:
# 0x0000..0x00D5 = main UI + 9 save slot names + box borders
# 0x00D6..0x0172 = bottom box messages
# 0x0173..0x01B2 = 14x2 slot names for bottom box
# 0x01B3..0x01C7? = YES/NO box (`はい / いいえ`)
# Let's check exact tile IDs used in 0x0D740 (10x6 +0x1B3) and find where the 16x16 font starts!
def max_tid(dec, off, count, add):
    ws = struct.unpack(f'>{count}H', dec[off:off+count*2])
    return min((w & 0x7FF) + add for w in ws if w), max((w & 0x7FF) + add for w in ws if w)

print('main 0xC3A0:', max_tid(dec, 0xC3A0, 40*28, 0))
print('msgs 0xCC60..0xD548:', max_tid(dec, 0xCC60, (0xD548-0xCC60)//2, 0xD6))
print('slots 0xD548..0xD740:', max_tid(dec, 0xD548, (0xD740-0xD548)//2, 0x173))
print('yesno 0xD740 (10x6):', max_tid(dec, 0xD740, 60, 0x1B3))
print('bubble 0xD7B8 (40x9):', max_tid(dec, 0xD7B8, 360, 0x308))

# So tiles 0x01C5..0x0307 (wait: 0x0308 - 0x01C0 = 0x148 = 328 tiles = 82 16x16 chars?!)
# Let's render tiles 0x01C0..0x0310 arranged as 16x16 chars (4 tiles per char? Wait: check layout!)
# In dc_tiles_0000_6800.png, the 16x16 font was arranged as:
# Row of top halves, or column-major 2x2? Look at dc_tiles_0000_6800.png!
# Let's check `DCOPY.TSK` around 0x5400..0x5700 to see how it draws the bubble text!
print('\n--- DCOPY.TSK 0x5400..0x5680 ---')
for off in range(0x5400, 0x5680, 16):
    print(f'0x{off:04X}: {dc[off:off+16].hex()}')

# Also look for strings of 16-bit indices or Shift-JIS or custom tables in DCOPY.TSK!
# Check 0x54C0..0x5640: earlier we saw 800c cc04 0016 004e 0013 0045...
# Wait: `800c` = command? `cc04` = VRAM address ($CC04 = inside $C900 speech bubble!!)!
# OMG!! $C900 is row 18 of Plane A ($C000 + 18*128 = $C900)!
# $CC04 is row 24 col 2!!
# Wait: let's search for ALL `800c` commands in DCOPY.TSK and DLOAD.TSK!
for name, code in [('DCOPY.TSK', dc), ('DLOAD.TSK', dl)]:
    hits = [i for i in range(0x4500, 0x6200, 2) if code[i:i+2] == b'\x80\x0c']
    print(f'\n{name} 0x800C hits in 0x4500..0x6200:', [hex(h) for h in hits[:30]])
