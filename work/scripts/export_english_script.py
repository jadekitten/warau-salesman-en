r"""
Validates work/translations_all.json and regenerates the human-readable
work/warau_salesman_en_script.txt archive from it.

This is the authoritative export step after any subtitle edit; the older
merge_translations.py helper only covers the original translation batches
and must not be used to overwrite the finished database.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_patched_disc import build_sub_packet, wrap_cue_text

WORK = Path(r"H:\salesman\work")
TRANSLATIONS = WORK / "translations_all.json"
INVENTORY = WORK / "voice_inventory.json"
SCRIPT_OUT = WORK / "warau_salesman_en_script.txt"


def main():
    merged = json.loads(TRANSLATIONS.read_text(encoding="utf-8"))
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    inventory_names = {item["name"] for item in inventory}

    errors = []
    missing_inventory = sorted(inventory_names - set(merged))
    unknown_entries = sorted(set(merged) - inventory_names)
    if missing_inventory:
        errors.append(f"{len(missing_inventory)} inventory clips have no database entry: {missing_inventory[:10]}")
    if unknown_entries:
        errors.append(f"{len(unknown_entries)} database entries are not voice clips: {unknown_entries[:10]}")

    voiced = 0
    total_cues = 0
    non_ascii = []
    long_lines = []
    too_many_cues = []
    oversized_packets = []
    invalid_packets = []

    for fname in sorted(merged):
        entry = merged[fname]
        cues = entry.get("cues", [])
        if not cues:
            continue
        voiced += 1
        total_cues += len(cues)
        if len(cues) > 4:
            too_many_cues.append(fname)

        total_bytes = 0
        for st, en, text in cues:
            if not (0 <= st < en):
                errors.append(f"{fname}: invalid cue range {st}..{en}")
            if any(ord(c) > 127 or (ord(c) < 32 and c != "\n") for c in text):
                non_ascii.append((fname, text))
            wrapped = wrap_cue_text(text, 38)
            lines = wrapped.split("\n")
            if len(lines) > 2 or any(len(line) > 38 for line in lines):
                long_lines.append((fname, wrapped))
            total_bytes += len(wrapped.encode("ascii", errors="replace")) + 1

        if total_bytes > 234:
            oversized_packets.append((fname, total_bytes))
        pkt = build_sub_packet(entry)
        if pkt is None or len(pkt) != 256 or pkt[:8] != b"SUB!WS93" or pkt[8] != len(cues):
            invalid_packets.append(fname)

    if non_ascii:
        errors.append(f"non-ASCII subtitles: {non_ascii[:5]}")
    if long_lines:
        errors.append(f"subtitle lines exceed 2x38 columns: {long_lines[:5]}")
    if too_many_cues:
        errors.append(f"clips have more than 4 cues: {too_many_cues[:5]}")
    if oversized_packets:
        errors.append(f"subtitle packets exceed 234 string bytes: {oversized_packets[:5]}")
    if invalid_packets:
        errors.append(f"invalid subtitle packets: {invalid_packets[:5]}")

    # Export the complete archive to match the database exactly.
    lines_out = [
        "WARAU SALESMAN (SEGA MEGA-CD, 1993) - ENGLISH SUBTITLE SCRIPT",
        "=" * 68,
        "",
    ]
    for fname, entry in merged.items():
        cues = entry.get("cues", [])
        if not cues:
            continue
        lines_out.append(f"[{fname}] ({entry.get('duration', 0.0):.2f}s)")
        for st, en, text in cues:
            lines_out.append(f"  {st:5.2f}s - {en:5.2f}s : {text.replace(chr(10), ' / ')}")
        lines_out.append("")
    SCRIPT_OUT.write_text("\n".join(lines_out), encoding="utf-8", newline="\n")

    print(f"Database entries       : {len(merged)}")
    print(f"Inventory voice clips  : {len(inventory)}")
    print(f"Subtitled clips        : {voiced}")
    print(f"Subtitle cues          : {total_cues}")
    print(f"Clips without cues     : {len(merged) - voiced}")
    print(f"Wrote {SCRIPT_OUT} ({SCRIPT_OUT.stat().st_size} bytes)")
    if errors:
        print("\nERRORS:")
        for err in errors:
            print("  - " + err)
        sys.exit(1)
    print("Validation: OK")


if __name__ == "__main__":
    main()
