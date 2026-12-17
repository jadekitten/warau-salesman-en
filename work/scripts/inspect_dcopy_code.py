import struct

dc0 = open(r'H:\salesman\work\extracted\DCOPY0.TSK', 'rb').read()
dl0 = open(r'H:\salesman\work\extracted\DLOAD0.TSK', 'rb').read()
dc = open(r'H:\salesman\work\extracted\DCOPY.TSK', 'rb').read()
dl = open(r'H:\salesman\work\extracted\DLOAD.TSK', 'rb').read()

import sys
sys.path.insert(0, r'H:\salesman\work\scripts')
from inspect_dcopy_dload_full import lz77_decomp

dec_dc = lz77_decomp(dc0, True)
dec_dl = lz77_decomp(dl0, True)

print('dec_dc len:', hex(len(dec_dc)), 'dec_dl len:', hex(len(dec_dl)))
# Find first diff between dec_dc and dec_dl
diffs = [i for i in range(min(len(dec_dc), len(dec_dl))) if dec_dc[i] != dec_dl[i]]
print('diffs in shared prefix:', len(diffs), 'first 20:', [hex(x) for x in diffs[:20]])

# Find all occurrences of 0x0020xxxx or 0x0021xxxx in DCOPY.TSK and DLOAD.TSK (Word RAM pointers!)
for name, code in [('DCOPY.TSK', dc), ('DLOAD.TSK', dl)]:
    print(f'\n=== {name} Word RAM / Offset references ===')
    ptrs = []
    for i in range(0, len(code)-3, 2):
        v = struct.unpack('>I', code[i:i+4])[0]
        if 0x00200000 <= v <= 0x00220000:
            ptrs.append((i, v - 0x00200000))
    for off, rel in ptrs:
        print(f'  code 0x{off:04X} -> WordRAM+0x{rel:05X}')

    # Also check where DCOPY.TSK vs DLOAD.TSK differ!
cdiffs = [i for i in range(min(len(dc), len(dl))) if dc[i] != dl[i]]
print(f'\nDCOPY.TSK vs DLOAD.TSK byte diffs: {len(cdiffs)}')
if cdiffs:
    print('  first diff:', hex(cdiffs[0]), 'last diff:', hex(cdiffs[-1]))
