import os, struct
from PIL import Image
def lz77_decomp(data, init_lit1=False):
    out = bytearray()
    ring = bytearray(256)
    d0 = 0
    pos = 0
    if init_lit1:
        b = data[pos]; pos += 1
        out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    while pos < len(data):
        cmd = data[pos]; pos += 1
        if cmd == 0:
            break
        if cmd < 0x80:
            for _ in range(cmd):
                b = data[pos]; pos += 1
                out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
        else:
            ln = (cmd & 0x7F) + 3
            dist = data[pos]; pos += 1
            src = (d0 - dist - 1) & 0xFF
            for _ in range(ln):
                b = ring[src]; src = (src + 1) & 0xFF
                out.append(b); ring[d0] = b; d0 = (d0 + 1) & 0xFF
    return bytes(out)

OUT = r'H:\salesman\work\ui_audit\save_ui'
os.makedirs(OUT, exist_ok=True)

def load_dec(fname):
    data = open(rf'H:\salesman\work\extracted\{fname}', 'rb').read()
    dec = lz77_decomp(data, init_lit1=True)
    return dec

def render_tilemap(dec, map_off, rows, cols, tile_base=0, pal=None):
    if pal is None:
        pal = [(i*17, i*17, i*17) for i in range(16)]
    img = Image.new('RGB', (cols*8, rows*8), (20, 0, 20))
    px = img.load()
    for r in range(rows):
        for c in range(cols):
            pos = map_off + (r*cols + c)*2
            if pos + 2 > len(dec): continue
            w = struct.unpack('>H', dec[pos:pos+2])[0]
            tid = w & 0x7FF
            hf = (w >> 11) & 1
            vf = (w >> 12) & 1
            toff = tile_base + tid*32
            if toff + 32 > len(dec): continue
            for y in range(8):
                sy = 7 - y if vf else y
                for x in range(4):
                    b = dec[toff + sy*4 + x]
                    n0, n1 = b >> 4, b & 0xF
                    x0 = (7 - (x*2)) if hf else (x*2)
                    x1 = (7 - (x*2 + 1)) if hf else (x*2 + 1)
                    px[c*8 + x0, r*8 + y] = pal[n0]
                    px[c*8 + x1, r*8 + y] = pal[n1]
    return img

def render_tiles(dec, start_off, num_tiles, cols=32):
    rows = (num_tiles + cols - 1) // cols
    img = Image.new('RGB', (cols*8, rows*8), (15, 0, 15))
    px = img.load()
    for t in range(num_tiles):
        toff = start_off + t*32
        if toff + 32 > len(dec): break
        tr, tc = divmod(t, cols)
        for y in range(8):
            for x in range(4):
                b = dec[toff + y*4 + x]
                for xi, n in enumerate((b>>4, b&0xF)):
                    v = n * 17
                    px[tc*8 + x*2 + xi, tr*8 + y] = (v, v, v)
    return img

for name in ('DCOPY0.TSK', 'DLOAD0.TSK'):
    dec = load_dec(name)
    print(f'=== {name}: dec len = {len(dec)} (0x{len(dec):X}) ===')
    # Find palette-like CRAM regions or tilemap regions
    # Map 0 starts at 0x0C3A0 in DCOPY0; check where 0002 0003 0004 occurs
    pat = b'\x00\x02\x00\x03\x00\x04'
    idx = 0
    hits = []
    while True:
        p = dec.find(pat, idx)
        if p < 0: break
        hits.append(p)
        idx = p + 2
    print('  0002 0003 0004 hits:', [hex(h) for h in hits])
    # Check size from 0xC3A0 to end
    print(f'  len - 0xC3A0 = {len(dec)-0xC3A0} (0x{len(dec)-0xC3A0:X})')
    # Check 0x0000..0xC3A0 in tiles (0xC3A0 / 32 = 1565 tiles)
    # Render full nametable from 0xC3A0 in chunks of 40x28 = 2240 bytes (0x8C0)
    # Wait: let's see where non-zero / repeating boundaries are in 0xC3A0..end
    base = 0xC3A0
    total_rows = (len(dec) - base) // 80
    print(f'  total 40-col rows from 0xC3A0: {total_rows}')
    img = render_tilemap(dec, base, total_rows, 40, tile_base=0)
    img.save(os.path.join(OUT, f'{name}_all_maps.png'))
    # Also check tiles from 0x5800 to 0xC3A0
    timg = render_tiles(dec, 0x6000, (0xC3A0 - 0x6000)//32, cols=32)
    timg.save(os.path.join(OUT, f'{name}_tiles_6000_c3a0.png'))
    # Check the last 256 bytes for CRAM palettes
    print('  tail 64 bytes:', dec[-64:].hex())

# Also inspect DCOPY.TSK and DLOAD.TSK code for offsets referencing 0xC3A0 or text strings
for cname in ('DCOPY.TSK', 'DLOAD.TSK'):
    code = open(rf'H:\salesman\work\extracted\{cname}', 'rb').read()
    print(f'=== {cname}: len = {len(code)} (0x{len(code):X}) ===')
    # Search for references to 0xC3A0 or 0xC380 or 0x0020xxxx (Word RAM) or filenames
    for s in [b'DCOPY', b'DLOAD', b'SKYDIVER', b'WS_MENU', b'RAM']:
        p = code.find(s)
        if p >= 0:
            print(f'  found {s} at 0x{p:X}: {code[p:p+24]!r}')
    # Search for 0x0000C3A0 or 0x0020C3A0 or 0xC3A0
    for val in [0xC3A0, 0xC380, 0xC340, 0xC320, 0xC300, 0xC2A0]:
        b2 = struct.pack('>H', val)
        ps = [i for i in range(0, len(code)-1, 2) if code[i:i+2] == b2]
        if ps:
            print(f'  word 0x{val:04X} at {[hex(x) for x in ps[:10]]}')
