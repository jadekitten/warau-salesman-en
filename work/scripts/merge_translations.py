r"""
Merges all translated voice subtitle batches into H:\salesman\work\translations_all.json,
validates every clip against the 256-byte SUB!WS93 packet encoder and constraints,
and exports a clean human-readable English script archive.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_patched_disc import build_sub_packet, wrap_cue_text

WORK = Path(r"H:\salesman\work")
BATCH_DIR = WORK / "trans_batches"
PROL_OPEN_PATH = WORK / "translations_prol_open.json"
OUT_ALL = WORK / "translations_all.json"
OUT_SCRIPT = WORK / "warau_salesman_en_script.txt"
INV_PATH = WORK / "voice_inventory.json"

BATCH_NAMES = [
    "yuki_1", "yuki_2",
    "tano_1", "tano_2",
    "bake_1", "bake_2", "bake_3", "bake_4", "bake_5", "bake_6",
]


def main():
    merged = {}
    errors = []
    warnings = []

    # 1. Load PROL + OPEN
    if not PROL_OPEN_PATH.exists():
        print(f"ERROR: Missing {PROL_OPEN_PATH}")
        sys.exit(1)
    po = json.loads(PROL_OPEN_PATH.read_text(encoding="utf-8"))
    print(f"Loaded translations_prol_open.json: {len(po)} entries")
    merged.update(po)

    # 2. Load and check every batch against its input batch
    for name in BATCH_NAMES:
        in_p = BATCH_DIR / f"in_{name}.json"
        out_p = BATCH_DIR / f"out_{name}.json"
        if not out_p.exists():
            errors.append(f"Missing output batch: {out_p.name}")
            continue
        in_data = json.loads(in_p.read_text(encoding="utf-8"))
        out_data = json.loads(out_p.read_text(encoding="utf-8"))

        in_keys = {item["name"] for item in in_data} if isinstance(in_data, list) else set(in_data.keys())
        out_keys = set(out_data.keys())

        missing = sorted(in_keys - out_keys)
        extra = sorted(out_keys - in_keys)
        if missing:
            errors.append(f"{out_p.name}: missing {len(missing)} keys (e.g. {missing[:5]})")
        if extra:
            warnings.append(f"{out_p.name}: extra {len(extra)} keys (e.g. {extra[:5]})")

        print(f"Loaded {out_p.name:18s}: {len(out_data):3d} entries (expected {len(in_keys):3d})")
        for k, v in out_data.items():
            if k in merged:
                warnings.append(f"Duplicate key {k} in {out_p.name}")
            merged[k] = v

    if errors:
        print("\nERRORS FOUND:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    # 3. Validate every single entry & packet encoding
    voiced = 0
    empty = 0
    truncated_packets = []
    long_lines = []
    non_ascii = []
    many_cues = []

    for fname in sorted(merged.keys()):
        entry = merged[fname]
        cues = entry.get("cues", [])
        if not cues:
            empty += 1
            continue
        voiced += 1
        if len(cues) > 4:
            many_cues.append((fname, len(cues)))
        total_bytes = 0
        for st, en, txt in cues:
            if any(ord(c) > 127 for c in txt):
                non_ascii.append((fname, txt))
            wrapped = wrap_cue_text(txt, 38)
            lines = wrapped.split("\n")
            if len(lines) > 2 or any(len(l) > 38 for l in lines):
                long_lines.append((fname, wrapped))
            total_bytes += len(wrapped.encode("ascii", errors="replace")) + 1

        if total_bytes > 234:
            truncated_packets.append((fname, total_bytes))

        pkt = build_sub_packet(entry)
        if pkt is None or len(pkt) != 256 or pkt[:8] != b"SUB!WS93":
            errors.append(f"{fname}: invalid packet built")

    # Sort merged keys for deterministic output
    merged_sorted = {k: merged[k] for k in sorted(merged.keys())}
    OUT_ALL.write_text(json.dumps(merged_sorted, indent=2, ensure_ascii=True), encoding="utf-8")

    # Export readable script
    lines_out = ["WARAU SALESMAN (SEGA MEGA-CD, 1993) - ENGLISH SUBTITLE SCRIPT", "=" * 68, ""]
    for fname, entry in merged_sorted.items():
        cues = entry.get("cues", [])
        if not cues:
            continue
        dur = entry.get("duration", 0.0)
        lines_out.append(f"[{fname}] ({dur:.2f}s)")
        for st, en, txt in cues:
            flat = txt.replace("\n", " / ")
            lines_out.append(f"  {st:5.2f}s - {en:5.2f}s : {flat}")
        lines_out.append("")
    OUT_SCRIPT.write_text("\n".join(lines_out), encoding="utf-8")

    print("\n=== MERGE & VALIDATION SUMMARY ===")
    print(f"Total entries in translations_all.json : {len(merged_sorted)}")
    print(f"  Voiced clips with English subtitles  : {voiced}")
    print(f"  Empty / non-speech clips             : {empty}")
    print(f"  Clips > 4 cues                       : {len(many_cues)}")
    print(f"  Clips with non-ASCII chars           : {len(non_ascii)}")
    print(f"  Clips with >2 lines or >38 chars     : {len(long_lines)}")
    print(f"  Clips > 234 packet string bytes      : {len(truncated_packets)}")
    if warnings:
        print(f"Warnings ({len(warnings)}):")
        for w in warnings[:10]:
            print("  -", w)
    if truncated_packets:
        print("Truncated packet warnings:", truncated_packets[:10])
    if non_ascii:
        print("Non-ASCII warnings:", non_ascii[:10])
    if many_cues:
        print("Many cues warnings:", many_cues[:10])
    if errors:
        print("PACKET ERRORS:", errors[:10])
        sys.exit(1)
    print(f"\nWrote {OUT_ALL}")
    print(f"Wrote {OUT_SCRIPT}")


if __name__ == "__main__":
    main()
