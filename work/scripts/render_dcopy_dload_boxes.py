import os, struct
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp

OUT = r'H:\salesman\work\ui_audit\save_ui'

def render_entry(dec, dec_off, w, h, tile_add):
    # tile_add & 0x7FF is added to each word's tile id
    img = Image.new('RGB', (w*8, h*8), (15, 0, 25))
    px = img.load()
    tbase = tile_add & 0x7FF
    for r in range(h):
        for c in range(w):
            pos = dec_off + (r*w + c)*2
            if pos + 2 > len(dec): continue
            word = struct.unpack('>H', dec[pos:pos+2])[0]
            # Wait: check if word == 0 means blank or adds tbase
            tid = (word + tbase) & 0x7FF
            hf = (word >> 11) & 1
            vf = (word >> 12) & 1
            toff = tid * 32
            if toff + 32 > len(dec): continue
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(4):
                    b = dec[toff + sy*4 + x]
                    n0, n1 = b >> 4, b & 0xF
                    x0 = (7 - (x*2)) if hf else (x*2)
                    x1 = (7 - (x*2 + 1)) if hf else (x*2 + 1)
                    px[c*8 + x0, r*8 + y] = (n0*17, n0*17, n0*17)
                    px[c*8 + x1, r*8 + y] = (n1*17, n1*17, n1*17)
    return img

def render_sheet(code_name, data_name, tbl_start, tbl_end, out_png):
    code = open(rf'H:\salesman\work\extracted\{code_name}', 'rb').read()
    dec = lz77_decomp(open(rf'H:\salesman\work\extracted\{data_name}', 'rb').read(), True)
    items = []
    seen = set()
    pos = tbl_start
    while pos < tbl_end:
        v = struct.unpack('>I', code[pos:pos+4])[0]
        if 0x0020C000 <= v <= 0x00212000:
            cmd, wh, vram, tadd = struct.unpack('>4H', code[pos+4:pos+12])
            dec_off = v - 0x00200200
            w, h = wh >> 8, wh & 0xFF
            key = (dec_off, w, h, tadd & 0x7FF)
            if key not in seen and w > 0 and h > 0 and w <= 40 and h <= 28:
                # Skip Moguro animation sprites (0x0DA88..0x0F9C8) to focus on text & UI first, or include all!
                if not (0x0DA88 <= dec_off <= 0x0F9C8):
                    seen.add(key)
                    im = render_entry(dec, dec_off, w, h, tadd)
                    items.append((f'0x{dec_off:05X} {w}x{h} +0x{tadd&0x7FF:03X} vram={vram:04X}', im))
            pos += 4
        else:
            pos += 2
    # Also include the full main screen 0xC3A0 (40x28 +0x000)
    items.insert(0, ('MAIN 0x0C3A0 40x28 +0x000', render_entry(dec, 0xC3A0, 40, 28, 0)))

    total_h = sum(im.height + 16 for _, im in items) + 10
    canvas = Image.new('RGB', (340, total_h), (0, 20, 40))
    dr = ImageDraw.Draw(canvas)
    y = 4
    for label, im in items:
        dr.text((4, y), label, fill=(255, 255, 100))
        y += 12
        canvas.paste(im, (4, y))
        y += im.height + 4
    canvas.save(out_png)
    print(f'Saved {out_png}: {len(items)} items, {canvas.size}')

render_sheet('DCOPY.TSK', 'DCOPY0.TSK', 0x6190, 0x64F0, os.path.join(OUT, 'dcopy_all_text_boxes.png'))
render_sheet('DLOAD.TSK', 'DLOAD0.TSK', 0x5DB8, 0x60A0, os.path.join(OUT, 'dload_all_text_boxes.png'))
