r"""
Builds the patched Mega-CD disc image:
  H:\salesman\Warau Salesman (English Sub) (Track 1).bin
  H:\salesman\Warau Salesman (English Sub).cue
Features:
  - Copies original Track 1 BIN, preserving exact size (150,192 sectors) & Track 2/3 untouched!
  - Patches all 51 Main CPU modules ($FD08 -> $F400) in-place with exact MODE1/2352 EDC+ECC
  - Patches MSCDM.BIN, B_MSCDM., and TN_MSCDM.BIN (60Hz Sub CPU tick hook) in-place
  - Patches AUTOEXEC.BIN in-place & updates its ISO9660 size to 2048
  - Writes SUBSUB.BIN (LBA 149750) and SUBMAIN.BIN (LBA 149751) in unused trailing sectors
    and appends their ISO9660 directory entries into Root Dir LBA 94
  - Embeds 256-byte 'SUB!WS93' timed English subtitle headers into the start of every translated
    voice PCM file (re-encoding only sector 0 of each voice file!)
"""
import json
import shutil
import struct
import sys
import textwrap
from pathlib import Path

from font8x8 import encode_text
from iso_patcher import encode_mode1_sector

ORIG_BIN = Path(r"H:\salesman\Warau Salesman (Japan) (Track 1).bin")
OUT_BIN  = Path(r"H:\salesman\Warau Salesman (English Sub) (Track 1).bin")
OUT_CUE  = Path(r"H:\salesman\Warau Salesman (English Sub).cue")
MANIFEST = json.loads(Path(r"H:\salesman\work\manifest.json").read_text(encoding="utf-8"))
EXT_DIR  = Path(r"H:\salesman\work\extracted")
ENG_DIR  = Path(r"H:\salesman\work\engine")
# Scenes and lines whose letters must not go to the usual place in VRAM, because the picture uses it. Found by
# running every scene; see "Select collision-free VRAM slot" in build_engine.py. Slots are first tiles, multiples of 32.
#   "modules": {Episode 3 program: {plane size register, or "all": slot}},  "clips": {voice file, without its ending: slot}
_SLOTS = json.loads(Path(r"H:\salesman\work\tile_slots.json").read_text(encoding="utf-8"))
MODULE_SLOTS, CLIP_SLOTS = _SLOTS["modules"], _SLOTS["clips"]

SUBSUB_LBA  = 149750
SUBMAIN_LBA = 149751


def sanitize_ascii(s: str) -> str:
    rep = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2014": "--", "\u2013": "-", "\u2026": "...", "\u00a0": " ",
        "\u3000": " ", "\uff01": "!", "\uff1f": "?", "\uff0c": ",", "\uff0e": ".",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    return "".join(ch if (ch == "\n" or 32 <= ord(ch) <= 126) else " " for ch in s)


def wrap_cue_text(text: str, max_cols: int = 38) -> str:
    """Wrap text cleanly into at most 2 lines of <= max_cols ASCII chars."""
    text = sanitize_ascii(text).strip()
    if not text:
        return ""
    # Respect explicit \n if already <= 2 lines and each <= max_cols
    raw_lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if len(raw_lines) <= 2 and all(len(ln) <= max_cols for ln in raw_lines):
        return "\n".join(raw_lines)
    flat = " ".join(raw_lines)
    if len(flat) <= max_cols:
        return flat
    # Try balanced 2-line split near midpoint for nicer anime subtitle look!
    words = flat.split()
    best = None
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        if len(l1) <= max_cols and len(l2) <= max_cols:
            score = abs(len(l1) - len(l2))
            if best is None or score < best[0]:
                best = (score, l1 + "\n" + l2)
    if best is not None:
        return best[1]
    # Fallback: textwrap & trim to 2 lines
    wrapped = textwrap.wrap(flat, width=max_cols)
    if len(wrapped) <= 2:
        return "\n".join(wrapped)
    l1 = wrapped[0][:max_cols]
    l2 = " ".join(wrapped[1:])
    if len(l2) > max_cols:
        l2 = l2[:max_cols - 3].rstrip() + "..."
    return l1 + "\n" + l2


def encode_cue(text: str, slot: int | None) -> bytes:
    """Text for the engine. If slot is given, an extra byte (shown as a space) places the letters there."""
    lines = [encode_text(l) for l in text.split("\n")]
    if slot is not None:
        k = next((i for i, l in enumerate(lines) if len(l) % 2), len(lines) - 1)    # an odd line keeps its place
        lines[k] += bytes([slot_byte(slot)])
    return b"\n".join(lines) + b"\x00"


def slot_byte(tile: int) -> int:
    if tile % 32 or not 0 <= tile < 2048:
        raise ValueError(f"bad tile slot {tile}")
    return 0x80 + tile // 32


def build_sub_packet(entry: dict, name: str = "") -> bytes | None:
    """
    Encodes a 256-byte 'SUB!WS93' packet:
      [0..7]   = b"SUB!WS93"
      [8]      = num_cues (1..4)
      [9]      = total_ticks (uint8, units of 4 frames = 1/15s, max 255 = 17.0s)
      [10..21] = 4 * (start_tick, end_tick, text_off)
      [22..255]= null-terminated strings, characters coded by font8x8.encode_text (234 bytes)
    """
    slot = CLIP_SLOTS.get(name.split(".")[0])
    cues_in = entry.get("cues", [])
    dur = float(entry.get("duration", 3.0))
    # Filter & wrap non-empty cues
    cleaned = []
    for st, en, txt in cues_in:
        w = wrap_cue_text(txt, 38)
        if w:
            cleaned.append((float(st), float(en), w))
    if not cleaned:
        return None

    # Max 4 cues per clip; if >4, merge extras
    cleaned = cleaned[:4]
    total_ticks = min(255, max(10, int(round(dur * 15.0)) + 2))

    pkt = bytearray(256)
    pkt[0:8] = b"SUB!WS93"
    str_pos = 22
    actual_cues = 0

    for idx, (st, en, wtxt) in enumerate(cleaned):
        b = encode_cue(wtxt, slot)
        if str_pos + len(b) > 256:
            # Truncate to fit remaining room
            avail = 256 - str_pos - 1
            if avail < 8:
                break
            b = encode_text(wtxt[:avail]) + b"\x00"
        st_tick = max(0, min(253, int(round(st * 15.0))))
        en_tick = max(st_tick + 6, min(255, int(round(en * 15.0)) + 2))
        if en_tick > total_ticks:
            total_ticks = min(255, en_tick)
        # Ensure non-overlap with previous cue
        if actual_cues > 0:
            prev_en = pkt[10 + (actual_cues - 1) * 3 + 1]
            if st_tick < prev_en:
                pkt[10 + (actual_cues - 1) * 3 + 1] = st_tick
        pkt[10 + actual_cues * 3 + 0] = st_tick
        pkt[10 + actual_cues * 3 + 1] = en_tick
        pkt[10 + actual_cues * 3 + 2] = str_pos
        pkt[str_pos:str_pos + len(b)] = b
        str_pos += len(b)
        actual_cues += 1

    if actual_cues == 0:
        return None
    pkt[8] = actual_cues
    pkt[9] = total_ticks
    return bytes(pkt)


def make_iso_dir_record(name: str, lba: int, size: int) -> bytes:
    """Create a standard ISO9660 file directory record."""
    name_b = name.encode("ascii")
    rec_len = 33 + len(name_b)
    if rec_len % 2 == 1:
        rec_len += 1
    rec = bytearray(rec_len)
    rec[0] = rec_len
    rec[1] = 0  # ext attr len
    struct.pack_into("<I", rec, 2, lba)
    struct.pack_into(">I", rec, 6, lba)
    struct.pack_into("<I", rec, 10, size)
    struct.pack_into(">I", rec, 14, size)
    # Date/time (1993-08-23 17:04:49)
    rec[18:25] = bytes([93, 8, 23, 17, 4, 49, 0])
    rec[25] = 0x00  # file flags
    rec[26] = 0
    rec[27] = 0
    struct.pack_into("<H", rec, 28, 1)  # vol seq num LE
    struct.pack_into(">H", rec, 30, 1)  # vol seq num BE
    rec[32] = len(name_b)
    rec[33:33 + len(name_b)] = name_b
    return bytes(rec)


def write_sector(f, lba: int, user_data: bytes):
    assert len(user_data) == 2048
    f.seek(lba * 2352)
    f.write(encode_mode1_sector(lba, user_data))


def read_sector(f, lba: int) -> bytes:
    f.seek(lba * 2352 + 16)
    return f.read(2048)


def write_file_at_lba(f, lba: int, data: bytes):
    n_sec = (len(data) + 2047) // 2048
    padded = data + b"\x00" * (n_sec * 2048 - len(data))
    for i in range(n_sec):
        write_sector(f, lba + i, padded[i * 2048:(i + 1) * 2048])


def patch_main_fd08(data: bytes, name: str) -> tuple[bytes, int]:
    """Redirect Main CPU $FD08 VBlank writes -> $F400."""
    buf = bytearray(data)
    count = 0
    # 1. All 32-bit references 00FFFD08 -> 00FFF400
    pos = 0
    while True:
        idx = buf.find(b"\x00\xff\xfd\x08", pos)
        if idx == -1:
            break
        if idx % 2 == 0:
            buf[idx:idx + 4] = b"\x00\xff\xf4\x00"
            count += 1
        pos = idx + 2
    # 2. PROLOGUE.BIN short writes: 21c8 fd08 -> 21c8 f400
    if name == "PROLOGUE.BIN":
        pos = 0
        while True:
            idx = buf.find(b"\x21\xc8\xfd\x08", pos)
            if idx == -1:
                break
            if idx % 2 == 0:
                buf[idx + 2:idx + 4] = b"\xf4\x00"
                count += 1
            pos = idx + 2
    return bytes(buf), count


def mark_slots(data: bytes, slots: dict) -> bytes:
    """Write the letters' place into the module's register tables: reg 8 does nothing in mode 5, and the game
    keeps a shadow copy of it at $FFD08C, where the subtitle engine looks before it places its letters."""
    head, tail = bytes.fromhex("88008900"), bytes.fromhex("8a008b008c818d2e8e008f0290")
    for size, tile in slots.items():
        new = bytes((0x88, slot_byte(tile))) + head[2:] + tail
        key = b"" if size == "all" else bytes([int(size, 16)])
        assert data.count(head + tail + key) >= 1, size
        data = data.replace(head + tail + key, new + key)
    return data


def patch_sub_5f78(data: bytes, name: str) -> tuple[bytes, int]:
    """Redirect Sub CPU $5F78 INT2 vector accesses -> $6014."""
    buf = bytearray(data)
    count = 0
    # Exact verified opcodes referencing $5f78.w in the 8 Sub CPU modules:
    # 21c8 5f78, 21c9 5f78, 21f9 xxxx xxxx 5f78, 21fc xxxx xxxx 5f78, 23f8 5f78
    # Every single occurrence of 5F78 at even offset in these 8 Sub CPU files was verified in task-303!
    pos = 0
    while True:
        idx = buf.find(b"\x5f\x78", pos)
        if idx == -1:
            break
        if idx % 2 == 0:
            # Verify preceding opcode is a valid move.l involving $5f78.w
            ok = False
            if idx >= 2 and buf[idx - 2:idx] in (b"\x21\xc8", b"\x21\xc9", b"\x23\xf8"):
                ok = True
            elif idx >= 6 and buf[idx - 6:idx - 4] in (b"\x21\xf9", b"\x21\xfc"):
                ok = True
            if ok:
                buf[idx:idx + 2] = b"\x60\x14"
                count += 1
        pos = idx + 2
    return bytes(buf), count


def main():
    trans_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"H:\salesman\work\translations_all.json")
    translations = json.loads(trans_path.read_text(encoding="utf-8"))
    print(f"Loaded {len(translations)} translated entries from {trans_path}")

    # Copy original Track 1 BIN -> output Track 1 BIN
    print(f"Copying {ORIG_BIN} -> {OUT_BIN}...")
    shutil.copy2(ORIG_BIN, OUT_BIN)

    # Write matching .cue file
    cue_text = (
        'CATALOG 0000000000000\r\n'
        'FILE "Warau Salesman (English Sub) (Track 1).bin" BINARY\r\n'
        '  TRACK 01 MODE1/2352\r\n'
        '    INDEX 01 00:00:00\r\n'
        'FILE "Warau Salesman (Japan) (Track 2).bin" BINARY\r\n'
        '  TRACK 02 AUDIO\r\n'
        '    INDEX 00 00:00:00\r\n'
        '    INDEX 01 00:02:00\r\n'
        'FILE "Warau Salesman (Japan) (Track 3).bin" BINARY\r\n'
        '  TRACK 03 AUDIO\r\n'
        '    INDEX 00 00:00:00\r\n'
        '    INDEX 01 00:01:74\r\n'
    )
    OUT_CUE.write_bytes(cue_text.encode("ascii"))

    sub_mod_names = {
        "SUB_SYS.BIN", "TANOMOSI.TSK", "BAKETA.TSK", "BAKETA17.TSK",
        "MOGURO.TSK", "WSTITLE.TSK", "DCOPY.TSK", "DLOAD.TSK"
    }

    by_name = {e["name"]: e for e in MANIFEST["files"]}
    subsub_bin = (ENG_DIR / "SUBSUB.BIN").read_bytes()
    submain_bin = (ENG_DIR / "SUBMAIN.BIN").read_bytes()
    auto_patched = (ENG_DIR / "AUTOEXEC.BIN").read_bytes()
    mscdm_patched = (ENG_DIR / "MSCDM.BIN").read_bytes()

    with open(OUT_BIN, "r+b") as f:
        # 1. Write SUBSUB.BIN & SUBMAIN.BIN to unused trailing LBAs
        write_file_at_lba(f, SUBSUB_LBA, subsub_bin)
        write_file_at_lba(f, SUBMAIN_LBA, submain_bin)
        print(f"Wrote SUBSUB.BIN ({len(subsub_bin)}B) @ LBA {SUBSUB_LBA} and SUBMAIN.BIN ({len(submain_bin)}B) @ LBA {SUBMAIN_LBA}")

        # 2. Append SUBSUB.BIN;1 and SUBMAIN.BIN;1 to Root Dir LBA 94
        rd94 = bytearray(read_sector(f, 94))
        pos = 0
        while pos < 2048 and rd94[pos] != 0:
            pos += rd94[pos]
        rec1 = make_iso_dir_record("SUBSUB.BIN;1", SUBSUB_LBA, len(subsub_bin))
        rec2 = make_iso_dir_record("SUBMAIN.BIN;1", SUBMAIN_LBA, len(submain_bin))
        assert pos + len(rec1) + len(rec2) <= 2048
        rd94[pos:pos + len(rec1)] = rec1
        pos += len(rec1)
        rd94[pos:pos + len(rec2)] = rec2
        write_sector(f, 94, bytes(rd94))
        print(f"Added SUBSUB.BIN;1 and SUBMAIN.BIN;1 to Root Dir LBA 94")

        # 3. Patch AUTOEXEC.BIN in-place & update its ISO directory size to 2048
        ae = by_name["AUTOEXEC.BIN"]
        write_file_at_lba(f, ae["lba"], auto_patched)
        ae_sec = bytearray(read_sector(f, ae["dir_sector"]))
        ae_off = ae["dir_offset"]
        struct.pack_into("<I", ae_sec, ae_off + 10, len(auto_patched))
        struct.pack_into(">I", ae_sec, ae_off + 14, len(auto_patched))
        write_sector(f, ae["dir_sector"], bytes(ae_sec))
        print(f"Patched AUTOEXEC.BIN @ LBA {ae['lba']} (size updated 1992 -> 2048)")

        # 3b. Patch MSCDM.BIN, B_MSCDM., TN_MSCDM.BIN in-place (60Hz Sub CPU subtitle tick!)
        for mname in ("MSCDM.BIN", "B_MSCDM.", "TN_MSCDM.BIN"):
            me = by_name[mname]
            assert me["size"] == len(mscdm_patched)
            write_file_at_lba(f, me["lba"], mscdm_patched)
        print("Patched MSCDM.BIN, B_MSCDM., TN_MSCDM.BIN (60Hz Sub CPU tick hook)")

        # 3c. Patch localized English graphics & UI assets
        for asset_name, desc in (
            ("WSTTL1.TSK",   "localized English Title Screen"),
            ("SKYDIVER.DAT", "localized English Backup RAM screens"),
            ("WS_MENU1.CNS", "localized English Bar Ma no Su Main Menu"),
            ("WS_MENU2.CNS", "localized English Scenario Select Map & Plates"),
            ("DCOPY0.TSK",   "localized English Copy / Swap Data UI & Commercial"),
            ("DLOAD0.TSK",   "localized English Load Data UI & Commercial"),
            ("TN_OPT0.TSK",  "localized English Episode 1 in-game options / save screen"),
            ("TN_OPT1.TSK",  "localized English Episode 2 in-game options / save screen"),
            ("TN_OPT2.TSK",  "localized English Episode 3 in-game options / save screen"),
            ("TN_OPEN0.TSK", "localized English Episode 1 Title Card & Character Bio (RELIABLE FACE)"),
            ("YS_OP_02.CNS", "localized English Episode 2 Title Card & Character Bio (COSTLY COURAGE)"),
            ("B_GR000.",     "localized English Episode 3 Title Card & Character Bio (MAN IN DISGUISE)"),
            ("YS_FONT0.DAT", "localized English Episode 2 Choices (Part 1)"),
            ("YS_FONT1.DAT", "localized English Episode 2 Choices (Part 2)"),
            ("FONT.DAT",     "localized English Episode 2 Opening Choices"),
            ("KIJI_1.CNS",   "localized English Episode 2 Newspaper (Knight)"),
            ("YS_KIJI4.CNS", "localized English Episode 2 Newspaper Collage (Hero Clippings)"),
            ("YS_KIJI7.CNS", "localized English Episode 2 Newspaper (Robbers)"),
            ("YS_KIJI8.CNS", "localized English Episode 2 Newspaper (Crossfire)"),
            ("HAIKEI12.CNS", "localized English Prologue Business Card (Held)"),
            ("HAIKEI19.CNS", "localized English Prologue Business Card (Bar Counter)"),
            ("WS_TITLE.CNS", "localized English Prologue Ending Title Logo Card"),
            ("YS_MOJI.CNS",  "localized English Episode 2 Staff Roll atlas"),
            ("SEQ_YSOP.SEQ", "localized English Episode 2 Staff Roll sprite layout"),
            ("TN_STAFF.TSK", "localized English Episode 1 Staff Roll text ribbon"),
            ("WARASE2.TSK",  "localized English Episode 1 Staff Roll sequence"),
            ("B_GRT01",      "localized English Episode 3 Staff Roll tiles + map"),
            ("B_PRG39",      "localized English Episode 3 Staff Roll tile DMA plan"),
            ("YS_S0401.CNS", "localized English Episode 2 Newspaper (Thug Arrested)"),
            ("YS_S0502.CNS", "localized English Episode 2 Newspaper (Tag-Team Assailants)"),
            ("YS_S1102.CNS", "localized English Episode 2 Newspaper (Strike Out on Thief, page)"),
            ("B_GR021",      "localized English Episode 3 Magazine (PM to Quit)"),
            ("HAIKEI3.CNS",  "localized English Prologue Bar Ma no Su signboard"),
            ("TN_SC02.TSK",  "localized English Episode 1 night-city signs (Palace, Michinoku)"),
            ("TN_SC14.TSK",  "localized English Episode 1 office poster (No wasteful copying)"),
            ("YS_S1101.CNS", "localized English Episode 2 hospital sign"),
            ("YS_S0524.CNS", "localized English Episode 2 copy-paper box"),
            ("YS_S0901.CNS", "localized English Episode 2 copy-paper box"),
            ("B_GR161",      "localized English Episode 3 Bar Ma no Su signboard"),
            ("B_GR144",      "localized English Episode 3 Bar Ma no Su signboard (pan), map card and Kita Kaze So plate"),
            ("B_GR082",      "localized English Episode 3 Bar Ma no Su signboard (pan), map card and Kita Kaze So plate"),
            ("B_GR010",      "localized English Episode 3 station sign"),
            ("B_GR100",      "localized English Episode 3 stock board + choice menus"),
            ("B_GR130",      "localized English Episode 3 stock board"),
            ("B_GR150",      "localized English Episode 3 street signs (Tarot, Tele Club, Hotel, Yum!) + choice menus"),
            ("B_GR160",      "localized English Episode 3 street signs (Tarot, Tele Club) + choice menus"),
            ("B_GR077",      "localized English Episode 3 street signs (Tarot, Tele Club) + choice menus"),
            ("B_GR131",      "localized English Episode 3 street signs (Tarot, Tele Club) + choice menus"),
            ("BK_SC02.TSK",  "localized English Episode 3 street signs (Sweet Heart, Tarot)"),
            ("BK_SC03.TSK",  "localized English Episode 3 street signs (Sweet Heart, Tarot)"),
            ("BK_SC04.TSK",  "localized English Episode 3 street signs (Sweet Heart, Tarot)"),
            ("BK_SC05.TSK",  "localized English Episode 3 street signs (Sweet Heart, Tarot)"),
            ("BK_SC06.TSK",  "localized English Episode 3 street signs (Sweet Heart, Tarot)"),
            ("B_GR011",      "localized English Episode 3 choice menus, magazine spreads and newspaper"),
            ("B_GR030",      "localized English Episode 3 choice menus"),
            ("B_GR051",      "localized English Episode 3 choice menus"),
            ("B_GR052",      "localized English Episode 3 choice menus, oden box"),
            ("B_GR053",      "localized English Episode 3 choice menus, magazine pile and desk plate"),
            ("B_GR070",      "localized English Episode 3 yakitori stall, cabaret, stock board + choice menus"),
            ("B_GR072",      "localized English Episode 3 choice menus"),
            ("B_GR074",      "localized English Episode 3 choice menus"),
            ("B_GR075",      "localized English Episode 3 choice menus and CRUNCH sound effect"),
            ("B_GR076",      "localized English Episode 3 yakitori curtain + choice menus"),
            ("B_GR081",      "localized English Episode 3 choice menus"),
            ("B_GR090",      "localized English Episode 3 apartment door name plates"),
            ("B_GR091",      "localized English Episode 3 choice menus"),
            ("B_GR102",      "localized English Episode 3 choice menus"),
            ("B_GR103",      "localized English Episode 3 choice menus"),
            ("B_GR110",      "localized English Episode 3 choice menus"),
            ("B_GR120",      "localized English Episode 3 choice menus and alley hotel sign"),
            ("B_GR140",      "localized English Episode 3 choice menus"),
            ("B_GR141",      "localized English Episode 3 choice menus"),
            ("B_GR300",      "localized English Episode 3 choice menus"),
            ("B_GR320",      "localized English Episode 3 choice menus"),
            ("B_GR321",      "localized English Episode 3 choice menus"),
            ("HAIKEI1.CNS",   "localized English Prologue shop signs"),
            ("YS_S0205.CNS",  "localized English Episode 2 hospital pillar"),
            ("YS_S0500.CNS",  "localized English Episode 2 apartment sign"),
            ("YS_S0701.CNS",  "localized English Episode 2 video shop sign"),
            ("YS_S0526.CNS",  "localized English Episode 2 Moguro business card"),
            ("BA_S2120.CNS",  "localized English Episode 3 hotel pillars"),
            ("BA_S2132.CNS",  "localized English Episode 3 hotel pillars"),
            ("BK_OPEN.TSK",   "localized English Episode 3 stock board"),
            ("PRO_C02.CNS",   "localized English Prologue alley sign (Bar Ma no Su)"),
            ("B_GR020",       "localized English Episode 3 stock board and Hasegawa tower"),
            ("B_GR041",       "localized English Episode 3 Moguro business card and ticket gates"),
            ("B_GR050",       "localized English Episode 3 Bar Ma no Su signboard"),
            ("B_GR080",       "localized English Episode 3 street signs (Tarot, Tele Club)"),
            ("B_GR290",       "localized English Episode 3 hotel pillars"),
            ("B_GR340",       "localized English Episode 3 hotel pillars and neon signs"),
            ("B_GRB00",       "localized English Episode 3 street sign (Tele Club), fight menus and names"),
            ("B_PRG02",       "localized English Episode 3 fight menu layout"),
            ("B_PRG36",       "localized English Episode 3 fight menu layout"),
            ("B_PRG37",       "localized English Episode 3 fight menu layout"),
            ("B_PRG38",       "localized English Episode 3 fight menu layout"),
            ("B_GRT02",       "localized English Episode 3 street sign (Tele Club), Hasegawa tower and magazine spread"),
            ("TN_SC031.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC05.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC06.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC08.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC081.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC09.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC10.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC11.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC111.TSK", "localized English Episode 1 choice menus"),
            ("TN_SC12.TSK", "localized English Episode 1 choice menus"),
        ):
            asset_path = ENG_DIR / asset_name
            if asset_path.exists():
                asset_data = asset_path.read_bytes()
                ae_ent = by_name[asset_name] if asset_name in by_name else by_name[asset_name + "."]
                assert len(asset_data) == ae_ent["size"], f"Size mismatch for {asset_name}: {len(asset_data)} vs {ae_ent['size']}"
                write_file_at_lba(f, ae_ent["lba"], asset_data)
                print(f"Patched {desc} {asset_name} @ LBA {ae_ent['lba']} ({len(asset_data)}B)")

        # 4. Patch all Main CPU ($FD08 -> $F400) modules (no Sub INT2 patches needed!)
        main_patched_files = 0
        main_patched_sites = 0

        for e in MANIFEST["files"]:
            name = e["name"]
            if name in ("AUTOEXEC.BIN", "MSCDM.BIN", "B_MSCDM.", "TN_MSCDM.BIN"):
                continue
            if name.startswith("BAKE") and name[4:5].isdigit():
                continue
            if name.endswith((".PCM", ".CNS", ".SEQ", ".DAT", ".TXT", ".MSG")):
                continue
            # Use localized Main CPU executable (e.g. DCOPY.TSK / DLOAD.TSK commercial bubbles) if present!
            # (the staff-roll programs WARASE2.TSK / B_PRG39 and the fight programs are localized too: patch on top of those)
            if e["local_name"] in ("DCOPY.TSK", "DLOAD.TSK", "WARASE2.TSK", "B_PRG39", "B_PRG02", "B_PRG36", "B_PRG37", "B_PRG38") and (ENG_DIR / e["local_name"]).exists():
                raw = (ENG_DIR / e["local_name"]).read_bytes()
            else:
                raw = (EXT_DIR / e["local_name"]).read_bytes()
            if b"\x00\xc0\x00\x04" in raw:
                mod, mc = patch_main_fd08(raw, name)
                if e["local_name"] in MODULE_SLOTS:
                    mod = mark_slots(mod, MODULE_SLOTS[e["local_name"]])
                if name == "WSTITLE.TSK":
                    # Disable the +48px Plane B HScroll shift (y=72..135) used for the old Japanese 笑+ウ logo
                    mbuf = bytearray(mod)
                    assert mbuf[0x4698:0x469C] == b"\x54\x69\x00\x02", f"Unexpected WSTITLE @ 0x4698: {mbuf[0x4698:0x469C].hex()}"
                    mbuf[0x4698:0x469C] = b"\x4e\x71\x4e\x71"
                    mod = bytes(mbuf)
                if mc:
                    assert len(mod) == len(raw)
                    write_file_at_lba(f, e["lba"], mod)
                    main_patched_files += 1
                    main_patched_sites += mc

        print(f"Patched {main_patched_files} Main CPU modules ({main_patched_sites} VBlank sites)")

        # 5. Embed 'SUB!WS93' 256-byte subtitle packets into sector 0 of each translated voice file!
        # Exclude non-dialogue system SFX banks loaded by SUB_SYS.BIN (e.g. YUKI0100.PCM)
        sfx_exclude = {"YUKI0100.PCM"}
        stale = set(CLIP_SLOTS) - {name.split(".")[0] for name in translations}
        if stale:
            raise SystemExit(f"tile_slots.json names clips that do not exist: {stale}")
        embedded = 0
        skipped_empty = 0
        for name, entry in translations.items():
            if name not in by_name or name in sfx_exclude:
                if name in sfx_exclude:
                    skipped_empty += 1
                continue
            pkt = build_sub_packet(entry, name)
            if pkt is None:
                skipped_empty += 1
                continue
            e = by_name[name]
            sec0 = bytearray(read_sector(f, e["lba"]))
            sec0[0:256] = pkt
            write_sector(f, e["lba"], bytes(sec0))
            embedded += 1

        print(f"Embedded {embedded} English subtitle packets into voice PCM files ({skipped_empty} silent/SFX clips skipped)")

    print(f"DONE! Patched disc ready: {OUT_CUE}")


if __name__ == "__main__":
    main()
