import os, struct
from PIL import Image, ImageDraw
import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp, render_tilemap

OUT = r'H:\salesman\work\ui_audit\save_ui'

def dump_table(code_name, data_name, tbl_start, tbl_end):
    code = open(rf'H:\salesman\work\extracted\{code_name}', 'rb').read()
    dec = lz77_decomp(open(rf'H:\salesman\work\extracted\{data_name}', 'rb').read(), True)
    print(f'=== {code_name} table 0x{tbl_start:04X}..0x{tbl_end:04X} ===')
    # Inspect the bytes around each 0x0020xxxx / 0x0021xxxx pointer
    entries = []
    pos = tbl_start
    while pos < tbl_end:
        v = struct.unpack('>I', code[pos:pos+4])[0]
        if 0x0020C000 <= v <= 0x00212000:
            # Show 14 bytes starting at pos-2 or pos
            chunk = code[pos:pos+16]
            words = struct.unpack('>8H', chunk)
            dec_off = v - 0x00200200
            entries.append((pos, dec_off, words))
            print(f'  0x{pos:04X}: dec=0x{dec_off:05X} words={[hex(w) for w in words[2:7]]}')
            pos += 4
        else:
            pos += 2

    # Render all unique text-ish tilemaps (dec_off in 0xC3A0..0xD940 and 0x10000..end)
    # Wait: let's see what width/height fields are in `words[2:7]`!
    return dec, entries

dec_dc, ent_dc = dump_table('DCOPY.TSK', 'DCOPY0.TSK', 0x6190, 0x64F0)
dec_dl, ent_dl = dump_table('DLOAD.TSK', 'DLOAD0.TSK', 0x5DB8, 0x60A0)
