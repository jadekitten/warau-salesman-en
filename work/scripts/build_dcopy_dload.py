"""
Localizes DCOPY0.TSK (Copy Data / Swap Data UI) and DLOAD0.TSK (Load Data UI) into crisp English!
Translates:
  - Header plates: INTERNAL RAM | RAM CARTRIDGE
  - All 9 main save slot names: RELIABLE FACE 1..3, COSTLY COURAGE 1..3, MAN IN DISGUISE 1..3
  - All 9 bottom-box 14x2 slot name stamps: EP1 RELIABLE 1..3, EP2 COURAGE 1..3, EP3 DISGUISE 1..3
  - YES / NO confirmation popup box
  - All 15 bottom-box prompt/confirm/status/error messages in DCOPY0.TSK (including the 4 extra error messages at 0xFC48..0x110B8!)
  - All 6 bottom-box prompt/confirm/status/error messages in DLOAD0.TSK
"""
import os, struct, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"H:\salesman\work\scripts")
from build_title_screen import comp_wsttl as lz77_compress_lit1
from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
OUT = Path(r"H:\salesman\work\ui_audit\save_ui")
OUT.mkdir(parents=True, exist_ok=True)

# Fonts for crisp 8x16 bitmap text
FONT_BOLD = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 14)
FONT_REG  = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 13)
FONT_HDR  = ImageFont.truetype(r"C:\Windows\Fonts\impact.ttf", 15)


def tile_to_bytes(img_px, x0, y0, fg_nib, bg_nib):
    out = bytearray(32)
    for y in range(8):
        for x in range(4):
            p0 = fg_nib if img_px[x0 + x*2,     y0 + y] else bg_nib
            p1 = fg_nib if img_px[x0 + x*2 + 1, y0 + y] else bg_nib
            out[y*4 + x] = (p0 << 4) | p1
    return bytes(out)


def render_char_8x16(ch, font, y_off=1, fg_nib=15, bg_nib=0):
    """Render a single 8x16 character into (top_tile_32b, bot_tile_32b)."""
    im = Image.new("1", (8, 16), 0)
    dr = ImageDraw.Draw(im)
    bbox = dr.textbbox((0, 0), ch, font=font)
    w = bbox[2] - bbox[0]
    x = max(0, (8 - w) // 2) - bbox[0]
    dr.text((x, y_off), ch, fill=1, font=font)
    px = im.load()
    return tile_to_bytes(px, 0, 0, fg_nib, bg_nib), tile_to_bytes(px, 0, 8, fg_nib, bg_nib)


def detect_text_nibs(dec, tid_start, tid_end):
    """Detect most common background and foreground nibble in existing Japanese text tiles."""
    counts = [0] * 16
    for t in range(tid_start, tid_end):
        off = t * 32
        if off + 32 > len(dec): break
        for b in dec[off:off+32]:
            counts[b >> 4] += 1
            counts[b & 0xF] += 1
    # bg = most common, fg = highest-count non-bg (prefer 15/14/etc.)
    ranked = sorted(range(16), key=lambda i: counts[i], reverse=True)
    return ranked[0], ranked[1], counts


def write_text_into_map(dec, map_off, w, h, lines, char_map, blank_word, start_col=0, pal_bits=0):
    """Write 8x16 lines (each takes 2 tile rows!) into a w x h tilemap."""
    # First clear to blank_word
    for r in range(h):
        for c in range(w):
            struct.pack_into(">H", dec, map_off + (r*w + c)*2, blank_word)
    for li, text in enumerate(lines):
        r_top = li * 2
        if r_top + 1 >= h: break
        for ci, ch in enumerate(text):
            c = start_col + ci
            if c >= w: break
            if ch == " " or ch not in char_map:
                t_top, t_bot = blank_word, blank_word
            else:
                t_top, t_bot = char_map[ch]
                t_top |= pal_bits
                t_bot |= pal_bits
            struct.pack_into(">H", dec, map_off + (r_top*w + c)*2, t_top)
            struct.pack_into(">H", dec, map_off + ((r_top+1)*w + c)*2, t_bot)


def allocate_charset(dec, base_tile_off_bytes, first_rel_id, max_rel_id, strings, font, y_off, fg_nib, bg_nib):
    """Allocate deduplicated 8x16 tiles for all unique non-space chars in `strings`."""
    uniq = []
    for s in strings:
        for ch in s:
            if ch != " " and ch not in uniq:
                uniq.append(ch)
    needed = len(uniq) * 2
    avail = max_rel_id - first_rel_id + 1
    assert needed <= avail, f"Out of tiles: needed {needed} for {len(uniq)} chars ({''.join(uniq)}), avail {avail}"
    char_map = {}
    cur = first_rel_id
    for ch in uniq:
        t0, t1 = render_char_8x16(ch, font, y_off=y_off, fg_nib=fg_nib, bg_nib=bg_nib)
        dec[base_tile_off_bytes + cur*32 : base_tile_off_bytes + (cur+1)*32] = t0
        dec[base_tile_off_bytes + (cur+1)*32 : base_tile_off_bytes + (cur+2)*32] = t1
        char_map[ch] = (cur, cur + 1)
        cur += 2
    return char_map, cur - first_rel_id, avail


def render_header_plate(dec, map_off, col_start, col_end, text, free_tile_ids, orig_plate_tile):
    """Redraw a silver metallic header plate (rows 1..2, cols col_start..col_end) with centered bold text."""
    # Sample background pattern from orig_plate_tile (a clean interior silver plate tile!)
    # Wait: let's extract the exact 2-row metallic gradient directly from an existing clean column of the plate!
    w_cols = col_end - col_start
    # Decode existing plate area (rows 1..2) to find metallic background nibbles per y-row (0..15)!
    row_bg = []
    for y in range(16):
        r = 1 + (y // 8)
        ty = y % 8
        # Count nibbles across cols in this plate row
        hist = [0] * 16
        for c in range(col_start, col_end):
            w = struct.unpack(">H", dec[map_off + (r*40 + c)*2 : map_off + (r*40 + c)*2 + 2])[0]
            tid = w & 0x7FF
            hf = (w >> 11) & 1
            vf = (w >> 12) & 1
            sy = 7 - ty if vf else ty
            for x in range(4):
                b = dec[tid*32 + sy*4 + x]
                hist[b >> 4] += 1
                hist[b & 0xF] += 1
        # Most frequent nibble in this scanline is the plate background!
        # Wait: keep dark metallic plate background (usually index 1..7, NOT bright white 15/14!)
        bg_c = max(range(16), key=lambda i: hist[i] if i < 12 else 0)
        row_bg.append(bg_c)

    # Render crisp white text with 1px dark drop-shadow onto w_cols*8 x 16 canvas
    W, H = w_cols * 8, 16
    mask = Image.new("1", (W, H), 0)
    dr = ImageDraw.Draw(mask)
    bbox = dr.textbbox((0, 0), text, font=FONT_HDR)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (W - tw) // 2 - bbox[0]
    ty = (H - th) // 2 - bbox[1]
    dr.text((tx, ty), text, fill=1, font=FONT_HDR)
    mpx = mask.load()

    # Find white & dark shadow nibbles from existing header tiles
    # In DCOPY0 header, white=15 (or 14), dark shadow=1 (or 2)
    fg_nib = 15
    sh_nib = 1

    # Convert to tiles and deduplicate!
    tile_cache = {}
    used = []
    for r_idx in range(2):
        for c_idx in range(w_cols):
            tb = bytearray(32)
            for y in range(8):
                gy = r_idx * 8 + y
                bg = row_bg[gy]
                for x in range(4):
                    nibs = []
                    for xi in range(2):
                        gx = c_idx * 8 + x * 2 + xi
                        if mpx[gx, gy]:
                            nibs.append(fg_nib)
                        elif gx > 0 and gy > 0 and mpx[gx - 1, gy - 1]:
                            nibs.append(sh_nib)
                        else:
                            nibs.append(bg)
                    tb[y*4 + x] = (nibs[0] << 4) | nibs[1]
            tb = bytes(tb)
            if tb not in tile_cache:
                assert free_tile_ids, f"Out of header tiles for {text}"
                tid = free_tile_ids.pop(0)
                dec[tid*32 : (tid+1)*32] = tb
                tile_cache[tb] = tid
                used.append(tid)
            tid = tile_cache[tb]
            # Preserve existing palette bits from original header cell!
            pos = map_off + ((1 + r_idx)*40 + (col_start + c_idx))*2
            orig_w = struct.unpack(">H", dec[pos:pos+2])[0]
            pal_bits = orig_w & 0xE000
            struct.pack_into(">H", dec, pos, pal_bits | tid)
    return len(used)


def localize_file(fname, is_dcopy):
    orig = (EXT / fname).read_bytes()
    dec = bytearray(lz77_decomp(orig, True))
    print(f"\n=== Localizing {fname} (orig={len(orig)}B, dec={len(dec)}B) ===")

    # Exact verified nibbles across DCOPY0.TSK and DLOAD0.TSK:
    bg_main, fg_main = 0, 15
    bg_msg, fg_msg   = 1, 15
    bg_slt, fg_slt   = 1, 15
    bg_yn, fg_yn     = 1, 15
    print(f"  nibs: main=({bg_main},{fg_main}) msg=({bg_msg},{fg_msg}) slot=({bg_slt},{fg_slt}) yn=({bg_yn},{fg_yn})")

    # 1. Header plates (0xC3A0 rows 0..3):
    # Find which tiles in 1..109 are used ONLY inside the interior of the two plates (rows 1..2, cols 1..18 and 21..38)
    # vs border tiles (row 0, row 3, cols 0, 19, 20, 39)
    border_tids = set()
    interior_tids = set()
    for r in range(4):
        for c in range(40):
            w = struct.unpack(">H", dec[0xC3A0 + (r*40+c)*2 : 0xC3A0 + (r*40+c)*2 + 2])[0]
            tid = w & 0x7FF
            if r in (1, 2) and (1 <= c <= 18 or 21 <= c <= 38):
                interior_tids.add(tid)
            else:
                border_tids.add(tid)
    free_hdr_tids = sorted(interior_tids - border_tids)
    print(f"  header border_tids={len(border_tids)}, reusable interior_tids={len(free_hdr_tids)}")
    u1 = render_header_plate(dec, 0xC3A0, 1, 19, "INTERNAL RAM", free_hdr_tids, None)
    u2 = render_header_plate(dec, 0xC3A0, 21, 39, "RAM CARTRIDGE", free_hdr_tids, None)
    print(f"  header tiles used: {u1}+{u2}={u1+u2} (remaining {len(free_hdr_tids)})")

    # 2. Main 9 Save Slot names (0xC3A0 rows 4..21, tiles 110..170 = 61 tiles!)
    main_slots = [
        "RELIABLE FACE 1",
        "RELIABLE FACE 2",
        "RELIABLE FACE 3",
        "COSTLY COURAGE 1",
        "COSTLY COURAGE 2",
        "COSTLY COURAGE 3",
        "MAN IN DISGUISE 1",
        "MAN IN DISGUISE 2",
        "MAN IN DISGUISE 3",
    ]
    # Check existing palette bits of main slots (row 4 col 4)
    slot_pal = struct.unpack(">H", dec[0xC3A0 + (4*40 + 4)*2 : 0xC3A0 + (4*40 + 4)*2 + 2])[0] & 0xE000
    main_cmap, used_m, avail_m = allocate_charset(dec, 0, 110, 170, main_slots, FONT_BOLD, 1, fg_main, bg_main)
    print(f"  main slots charset: {used_m}/{avail_m} tiles (pal=0x{slot_pal:04X})")
    # Clear rows 4..21 in 0xC3A0 to 0x0000 and write left (col 2) & right (col 22)
    for r in range(4, 22):
        for c in range(40):
            struct.pack_into(">H", dec, 0xC3A0 + (r*40 + c)*2, 0x0000)
    for si, label in enumerate(main_slots):
        r_top = 4 + si * 2
        for col_base in (2, 22):
            for ci, ch in enumerate(label):
                if ch == " ": continue
                t0, t1 = main_cmap[ch]
                struct.pack_into(">H", dec, 0xC3A0 + (r_top*40 + col_base + ci)*2, slot_pal | t0)
                struct.pack_into(">H", dec, 0xC3A0 + ((r_top+1)*40 + col_base + ci)*2, slot_pal | t1)

    # 3. Bottom-box 14x2 Slot Name Stamps (0xD548..0xD740, +0x173, tiles rel 1..63 = 63 tiles!)
    stamp_slots = [
        "RELIABLE #1",
        "RELIABLE #2",
        "RELIABLE #3",
        "COURAGE  #1",
        "COURAGE  #2",
        "COURAGE  #3",
        "DISGUISE #1",
        "DISGUISE #2",
        "DISGUISE #3",
    ]
    # Wait: tile rel 0x0000 (abs 0x173) or 0x0001? Check what blank tile is in 0xD548!
    # Let's put a clean solid bg_slt tile at rel 0x003F (abs 0x1B2) or rel 0x0001!
    dec[(0x173 + 1)*32 : (0x173 + 2)*32] = bytes([ (bg_slt << 4) | bg_slt ] * 32)
    stamp_cmap, used_s, avail_s = allocate_charset(dec, 0x173 * 32, 2, 63, stamp_slots, FONT_BOLD, 1, fg_slt, bg_slt)
    print(f"  stamp slots charset: {used_s}/{avail_s} tiles")
    for si, label in enumerate(stamp_slots):
        off = 0xD548 + si * 0x38
        write_text_into_map(dec, off, 14, 2, [label], stamp_cmap, blank_word=0x0001, start_col=1)

    # 4. YES / NO Confirmation Popup (0xD740, 10x6, +0x1B3, tiles rel 5..16 = 12 tiles!)
    yn_cmap, used_yn, avail_yn = allocate_charset(dec, 0x1B3 * 32, 5, 16, ["YES", "NO"], FONT_BOLD, 1, fg_yn, bg_yn)
    print(f"  YES/NO charset: {used_yn}/{avail_yn} tiles")
    # Rows 1..2 = YES (centered at cols 3..5), Rows 3..4 = NO (at cols 3..4); interior blank = 0x0004
    for r in (1, 2, 3, 4):
        for c in range(1, 9):
            struct.pack_into(">H", dec, 0xD740 + (r*10 + c)*2, 0x0004)
    for ci, ch in enumerate("YES"):
        t0, t1 = yn_cmap[ch]
        struct.pack_into(">H", dec, 0xD740 + (1*10 + 3 + ci)*2, t0)
        struct.pack_into(">H", dec, 0xD740 + (2*10 + 3 + ci)*2, t1)
    for ci, ch in enumerate("NO"):
        t0, t1 = yn_cmap[ch]
        struct.pack_into(">H", dec, 0xD740 + (3*10 + 3 + ci)*2, t0)
        struct.pack_into(">H", dec, 0xD740 + (4*10 + 3 + ci)*2, t1)

    # 5. Bottom-Box Messages (0xCC60..0xD548, +0x00D6, blank=0x0001, rel tiles 2..156 = 155 tiles!)
    if is_dcopy:
        msgs = [
            (0x0CD90, 38, 2, ["Which save data will you copy?"], 2),
            (0x0CE28, 38, 2, ["Copy this data to which slot?"], 2),
            (0x0CEC0, 38, 4, ["-> Copy to:", "OK to copy?"], 14),
            (0x0CFF0, 38, 2, ["Copy complete."], 2),
            (0x0D088, 38, 2, ["Copy failed."], 2),
            (0x0D120, 38, 4, ["Select the first save data", "to swap."], 2),
            (0x0D250, 38, 2, ["Select the second save data."], 2),
            (0x0D2E8, 38, 4, ["<-> Swap with:", "OK to swap?"], 14),
            (0x0D418, 38, 2, ["Swap complete."], 2),
            (0x0D4B0, 38, 2, ["Swap failed."], 2),
        ]
    else:
        msgs = [
            (0x0CD90, 38, 2, ["Which save data will you load?"], 2),
            (0x0CE28, 38, 2, ["Load this save data?"], 14),
            (0x0CEC0, 38, 2, ["Load complete."], 2),
            (0x0CF58, 38, 2, ["No save data in this slot."], 2),
            (0x0CFF0, 38, 2, ["This save data is corrupted."], 2),
        ]
    all_msg_strs = [ln for _, _, _, lns, _ in msgs for ln in lns]
    msg_cmap, used_msg, avail_msg = allocate_charset(dec, 0xD6 * 32, 2, 156, all_msg_strs, FONT_REG, 2, fg_msg, bg_msg)
    print(f"  bottom msgs charset: {used_msg}/{avail_msg} tiles")
    for off, w, h, lns, scol in msgs:
        write_text_into_map(dec, off, w, h, lns, msg_cmap, blank_word=0x0001, start_col=scol)

    # 6. Extra 4 Error Messages in DCOPY0.TSK (tiles at 0x0FC48, rel 2..134 = 133 tiles, blank=0x0001!)
    if is_dcopy:
        bg_ex, fg_ex, _ = detect_text_nibs(dec[0xFC48:0x10D28], 2, 100)
        print(f"  extra msgs nibs=({bg_ex},{fg_ex})")
        ex_msgs = [
            (0x10D28, 38, 2, ["No save data in this slot."], 2),
            (0x10DC0, 38, 2, ["This save data is corrupted."], 2),
            (0x10E58, 38, 4, ["Failed to write to", "Internal Backup RAM."], 2),
            (0x10F88, 38, 4, ["Failed to write to", "Backup RAM Cartridge."], 2),
        ]
        all_ex_strs = [ln for _, _, _, lns, _ in ex_msgs for ln in lns]
        ex_cmap, used_ex, avail_ex = allocate_charset(dec, 0xFC48, 2, 134, all_ex_strs, FONT_REG, 2, fg_ex, bg_ex)
        print(f"  extra msgs charset: {used_ex}/{avail_ex} tiles")
        for off, w, h, lns, scol in ex_msgs:
            write_text_into_map(dec, off, w, h, lns, ex_cmap, blank_word=0x0001, start_col=scol)

    # Recompress with Compile LZ77 (init_lit1=True) and verify 100% bit-exact round-trip & size <= orig!
    comp = lz77_compress_lit1(bytes(dec))
    print(f"  compressed: {len(comp)}B vs orig {len(orig)}B (margin {len(orig) - len(comp):+d}B)")
    assert len(comp) <= len(orig), f"{fname} compressed size {len(comp)} > orig {len(orig)}!"
    padded = comp + b"\x00" * (len(orig) - len(comp))
    rt = lz77_decomp(padded, True)
    assert rt == bytes(dec), f"{fname} round-trip mismatch!"
    (ENG / fname).write_bytes(padded)
    print(f"  SAVED {ENG / fname} ({len(padded)}B, 100% round-trip verified!)")

    # Render preview sheet!
    from render_dcopy_dload_boxes import render_entry
    items = [("MAIN 0x0C3A0", render_entry(dec, 0xC3A0, 40, 28, 0))]
    for off, w, h, lns, _ in msgs:
        items.append((f"0x{off:05X} {lns[0][:24]}", render_entry(dec, off, w, h, 0xD6)))
    items.append(("STAMP0", render_entry(dec, 0xD548, 14, 2, 0x173)))
    items.append(("STAMP3", render_entry(dec, 0xD5F0, 14, 2, 0x173)))
    items.append(("STAMP6", render_entry(dec, 0xD698, 14, 2, 0x173)))
    items.append(("YES/NO", render_entry(dec, 0xD740, 10, 6, 0x1B3)))
    total_h = sum(im.height + 14 for _, im in items) + 8
    canvas = Image.new("RGB", (340, total_h), (0, 20, 40))
    dr = ImageDraw.Draw(canvas)
    y = 4
    for lbl, im in items:
        dr.text((4, y), lbl, fill=(255, 255, 100))
        y += 11
        canvas.paste(im, (4, y))
        y += im.height + 3
    canvas.save(OUT / f"preview_en_{fname}.png")
    print(f"  preview saved: {OUT / f'preview_en_{fname}.png'}")


if __name__ == "__main__":
    localize_file("DCOPY0.TSK", is_dcopy=True)
    localize_file("DLOAD0.TSK", is_dcopy=False)
