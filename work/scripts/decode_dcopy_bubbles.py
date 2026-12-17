import os, struct
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp

dec = lz77_decomp(open(r'H:\salesman\work\extracted\DCOPY0.TSK', 'rb').read(), True)
dc = open(r'H:\salesman\work\extracted\DCOPY.TSK', 'rb').read()
dl = open(r'H:\salesman\work\extracted\DLOAD.TSK', 'rb').read()

# Check exact byte comparison between DCOPY 0x53D0..0x5610 and DLOAD 0x5004..0x5244
print('script identical?', dc[0x53D0:0x560E] == dl[0x5004:0x5242])

# Render all 81 16x16 glyphs starting at tile 452 (0x1C4) - test both row-major (TL,TR,BL,BR) and col-major (TL,BL,TR,BR)
OUT = r'H:\salesman\work\ui_audit\save_ui'
def draw_glyph(px, x0, y0, tid0, order='col'):
    # order='col': 0=TL, 1=BL, 2=TR, 3=BR; order='row': 0=TL, 1=TR, 2=BL, 3=BR
    offs = [(0,0),(0,8),(8,0),(8,8)] if order == 'col' else [(0,0),(8,0),(0,8),(8,8)]
    for i, (dx, dy) in enumerate(offs):
        toff = (tid0 + i) * 32
        for y in range(8):
            for x in range(4):
                b = dec[toff + y*4 + x]
                px[x0+dx+x*2, y0+dy+y] = ((b>>4)*17,)*3
                px[x0+dx+x*2+1, y0+dy+y] = ((b&0xF)*17,)*3

for order in ('col', 'row'):
    img = Image.new('RGB', (16*16, 6*16), (0, 20, 40))
    px = img.load()
    for ch in range(81):
        r, c = divmod(ch, 16)
        draw_glyph(px, c*16, r*16, 452 + ch*4, order)
    img.save(os.path.join(OUT, f'dcopy_font_{order}.png'))

# Parse the script from 0x53C0..0x560E in DCOPY.TSK
pos = 0x53C0
pages = []
cur_lines = []
cur_line = []
while pos < 0x560E:
    w = struct.unpack('>H', dc[pos:pos+2])[0]
    pos += 2
    if w >= 0x8000:
        if w == 0x800C:
            arg = struct.unpack('>H', dc[pos:pos+2])[0]; pos += 2
            if cur_line:
                cur_lines.append(cur_line); cur_line = []
            if arg == 0xCA04 and cur_lines:
                pages.append(cur_lines); cur_lines = []
            cur_line = [f'@{arg:04X}']
        elif w in (0x8004, 0x8008, 0x8010, 0x8018):
            arg = struct.unpack('>H', dc[pos:pos+2])[0]; pos += 2
            # control code
        elif w in (0x8000, 0x8014):
            pass
    else:
        cur_line.append(w)
if cur_line: cur_lines.append(cur_line)
if cur_lines: pages.append(cur_lines)

print(f'Found {len(pages)} speech bubble pages:')
for pi, pg in enumerate(pages):
    print(f'  Page {pi}:', [(ln[0], len(ln)-1) for ln in pg])

# Render all pages with BOTH col and row order
for order in ('col', 'row'):
    canvas = Image.new('RGB', (320, len(pages)*64 + 20), (0, 15, 30))
    px = canvas.load()
    dr = ImageDraw.Draw(canvas)
    y = 4
    for pi, pg in enumerate(pages):
        dr.text((4, y), f'Page {pi}', fill=(255, 255, 0))
        y += 12
        for ln in pg:
            x = 8
            for ch in ln[1:]:
                if ch < 81:
                    draw_glyph(px, x, y, 452 + ch*4, order)
                x += 16
            y += 16
        y += 4
    canvas.save(os.path.join(OUT, f'dcopy_bubble_pages_{order}.png'))
print('Saved bubble pages!')
