"""
Translates Moguro's 6-page Backup RAM Cartridge commercial speech bubbles in:
  - DCOPY0.TSK & DLOAD0.TSK (replaces 81 16x16 Japanese glyphs at tiles 452..775 with 2-char 8x16 English pairs!)
  - DCOPY.TSK & DLOAD.TSK (patches the 6-page speech bubble script in-place, preserving exact byte lengths!)
Notice: builds on top of the ALREADY-localized work/engine/DCOPY0.TSK and DLOAD0.TSK!
"""
import struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_title_screen import comp_wsttl
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\save_ui")

FONT = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 13)

# Exact 6 pages & line word-counts (each word = 1 16x16 glyph = 2 ASCII chars!)
# Verified from DCOPY.TSK 0x53E2..0x560C & DLOAD.TSK 0x5016..0x5240:
#   Page 1: L1=10w (20ch) @+0x08, L2=9w  (18ch) @+0x20
#   Page 2: L1=18w (36ch) @+0x54
#   Page 3: L1=10w (20ch) @+0x9A, L2=16w (32ch) @+0xB2, L3=10w (20ch) @+0xD6
#   Page 4: L1=15w (30ch) @+0x104, L2=12w (24ch) @+0x126, L3=12w (24ch) @+0x142
#   Page 5: L1=14w (28ch) @+0x17E
#   Page 6: L1=7w  (14ch) @+0x1BE, L2=15w (30ch) @+0x1D0, L3=14w (28ch) @+0x1F2
# Carefully worded to fit exact widths AND stay <= 80 unique 2-char pairs (plus 0x00="  ")!
PAGES_EN = [
    # Page 1: (10w, 9w)
    ["No RAM Cartridge    ", "is inserted.      "],
    # Page 2: (18w)
    ["If you really must have one...      "],
    # Page 3: (10w, 16w, 10w)
    ["Please buy a        ", "Mega-CD Backup RAM Cartridge.   ", "                    "],
    # Page 4: (15w, 12w, 12w)
    ["No worries! A local toy store ", "should have one in stock", "near you.               "],
    # Page 5: (14w)
    ["Go buy one today!           "],
    # Page 6: (7w, 15w, 13w)
    ["Mega-CD       ", "Backup RAM Cartridge          ", "6,300 yen (+tax)          "],
]

# Verify lengths and count unique 2-char pairs!
pairs = ["  "]  # index 0 = blank space ("  ")
pair_to_id = {"  ": 0}
page_ids = []
for pi, lines in enumerate(PAGES_EN):
    pl = []
    for ln in lines:
        assert len(ln) % 2 == 0, f"Odd len: {ln!r}"
        ids = []
        for i in range(0, len(ln), 2):
            p = ln[i:i+2]
            if p not in pair_to_id:
                pair_to_id[p] = len(pairs)
                pairs.append(p)
            ids.append(pair_to_id[p])
        pl.append(ids)
    page_ids.append(pl)

print(f"Unique 2-char digrams used: {len(pairs)} / 81 (max 81!)")
if len(pairs) > 81:
    # Optimize wording slightly if > 81!
    raise SystemExit(f"Need <= 81 pairs, got {len(pairs)}: {pairs}")

# Render a 16x16 digram (2 chars, 8x16 each) into 4 column-major tiles (TL, BL, TR, BR)
# using exact nibbles from DCOPY0 tiles 452..775!
def render_digram_4tiles(pair_str, fg_nib=15, bg_nib=1):
    im = Image.new("1", (16, 16), 0)
    dr = ImageDraw.Draw(im)
    for ci, ch in enumerate(pair_str):
        if ch == " ": continue
        bbox = dr.textbbox((0, 0), ch, font=FONT)
        w = bbox[2] - bbox[0]
        x = ci * 8 + max(0, (8 - w) // 2) - bbox[0]
        dr.text((x, 2), ch, fill=1, font=FONT)
    px = im.load()
    # Order confirmed earlier in decode_dcopy_bubbles.py: col-major -> (0,0), (0,8), (8,0), (8,8)!
    out = bytearray()
    for dx, dy in ((0, 0), (0, 8), (8, 0), (8, 8)):
        for y in range(8):
            for x in range(4):
                p0 = fg_nib if px[dx + x*2,     dy + y] else bg_nib
                p1 = fg_nib if px[dx + x*2 + 1, dy + y] else bg_nib
                out.append((p0 << 4) | p1)
    assert len(out) == 128
    return bytes(out)

# Check original nibbles in DCOPY0 tiles 452..775
dec_chk = lz77_decomp((ENG / "DCOPY0.TSK").read_bytes(), True)
hist = [0]*16
for b in dec_chk[452*32 : (452+81*4)*32]:
    hist[b>>4] += 1; hist[b&0xF] += 1
print("Original bubble glyph nibbles:", {i: hist[i] for i in range(16) if hist[i]})
bg_nib = 1 if hist[1] > hist[0] else 0
fg_nib = 15

# 1. Patch tiles 452..775 in BOTH ENG/DCOPY0.TSK and ENG/DLOAD0.TSK!
glyph_blob = bytearray()
for i in range(81):
    p = pairs[i] if i < len(pairs) else "  "
    glyph_blob.extend(render_digram_4tiles(p, fg_nib=fg_nib, bg_nib=bg_nib))

for fname in ("DCOPY0.TSK", "DLOAD0.TSK"):
    orig_len = len((EXT / fname).read_bytes())
    dec = bytearray(lz77_decomp((ENG / fname).read_bytes(), True))
    dec[452*32 : 452*32 + len(glyph_blob)] = glyph_blob
    comp = comp_wsttl(bytes(dec))
    print(f"{fname}: compressed {len(comp)}B vs orig {orig_len}B (margin {orig_len - len(comp):+d}B)")
    assert len(comp) <= orig_len
    padded = comp + b"\x00" * (orig_len - len(comp))
    assert lz77_decomp(padded, True) == bytes(dec)
    (ENG / fname).write_bytes(padded)
    print(f"  UPDATED {ENG / fname}!")

# 2. Patch the 6-page script in BOTH DCOPY.TSK (base 0x53E6) and DLOAD.TSK (base 0x501A)!
# Locate each line by scanning for 800C CA04 / CB04 / CC04 in 0x53E6..0x560C!
def patch_script(code_bytes, start_off, end_off):
    buf = bytearray(code_bytes)
    pos = start_off
    flat_lines = [ids for pg in page_ids for ids in pg]
    li = 0
    while pos < end_off:
        w = struct.unpack(">H", buf[pos:pos+2])[0]
        pos += 2
        if w == 0x800C:
            vram = struct.unpack(">H", buf[pos:pos+2])[0]
            pos += 2
            # Skip any optional control codes right after 800C (e.g. 8010 xxxx or 8004 xxxx)
            while pos < end_off:
                nw = struct.unpack(">H", buf[pos:pos+2])[0]
                if nw in (0x8010, 0x8004, 0x8008, 0x8018):
                    pos += 4
                elif nw in (0x8000, 0x8014):
                    pos += 2
                else:
                    break
            # Count how many glyph words (< 0x8000) follow!
            g_start = pos
            while pos < end_off and struct.unpack(">H", buf[pos:pos+2])[0] < 0x8000:
                pos += 2
            g_cnt = (pos - g_start) // 2
            assert li < len(flat_lines), f"More lines in script than expected!"
            new_ids = flat_lines[li]
            assert len(new_ids) == g_cnt, f"Line {li} len mismatch: new {len(new_ids)} vs orig {g_cnt}"
            for k, gid in enumerate(new_ids):
                struct.pack_into(">H", buf, g_start + k*2, gid)
            li += 1
        elif w in (0x8004, 0x8008, 0x8010, 0x8018):
            pos += 2
    assert li == len(flat_lines), f"Patched {li} lines, expected {len(flat_lines)}"
    return bytes(buf)

for cname, s_off, e_off in [("DCOPY.TSK", 0x53E6, 0x560C), ("DLOAD.TSK", 0x501A, 0x5240)]:
    raw = (EXT / cname).read_bytes()
    patched = patch_script(raw, s_off, e_off)
    (ENG / cname).write_bytes(patched)
    print(f"SAVED {ENG / cname} ({len(patched)}B, all 6 commercial pages patched!)")

# Render visual preview of all 6 English pages!
canvas = Image.new("RGB", (310, 6*64 + 16), (0, 15, 30))
px = canvas.load()
dr = ImageDraw.Draw(canvas)
y = 4
for pi, pg in enumerate(page_ids):
    dr.text((4, y), f"Page {pi+1}", fill=(255, 255, 0))
    y += 12
    for ids in pg:
        x = 8
        for gid in ids:
            tblob = glyph_blob[gid*128 : (gid+1)*128]
            for ti, (dx, dy) in enumerate(((0,0),(0,8),(8,0),(8,8))):
                for ty in range(8):
                    for tx in range(4):
                        b = tblob[ti*32 + ty*4 + tx]
                        px[x+dx+tx*2,   y+dy+ty] = ((b>>4)*17,)*3
                        px[x+dx+tx*2+1, y+dy+ty] = ((b&0xF)*17,)*3
            x += 16
        y += 16
    y += 4
canvas.save(OUT / "preview_en_bubbles.png")
print("Saved preview_en_bubbles.png!")
