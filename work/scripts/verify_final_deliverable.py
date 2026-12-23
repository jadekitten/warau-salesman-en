r"""
Reproducible verification of the built English Track 1 image and patch.

Checks:
  * input/output/patch sizes and SHA-256/MD5 against README.md
  * every modified MODE1/2352 sector re-encodes bit-exactly (EDC + ECC P/Q)
  * every subtitled clip in translations_all.json is embedded byte-for-byte
    as its expected SUB!WS93 packet, and uncaptioned clips have no packet
  * the human-readable script archive is synchronized with the database

Run from the repository root after build_patched_disc.py and after generating
the xdelta patch:
    python work/scripts/verify_final_deliverable.py
"""
import hashlib
import json
import mmap
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from build_patched_disc import build_sub_packet
from iso_patcher import encode_mode1_sector

ROOT = Path(r"H:\salesman")
WORK = ROOT / "work"
ORIG = ROOT / "Warau Salesman (Japan) (Track 1).bin"
BUILT = ROOT / "Warau Salesman (English Sub) (Track 1).bin"
PATCH = ROOT / "patch" / "Warau Salesman (English Sub) (Track 1).xdelta"
README = ROOT / "README.md"
SECTOR = 2352

# Values expected in README.md for the final working build.
EXPECTED = {
    ORIG: (353251584, "15A701219C1096B21BF6934414A55AF2F8ADDC17F354D360631722779553450E", "A849844819BDA782314CADE7469408E8"),
    BUILT: (353251584, "85C6DB60E2525F60385374778BB35ADCDE8776167488839C55A2AD50AEC60DEE", "E002BF06717FE5A749F71B41895C7313"),
    PATCH: (3138828, "A94CE1B94D95CB94771D771E22F3972CB2ACF3AC40AC345278579F23AEB019AF", "0F6B0EBB49C2174DE3BD1108EB3CB464"),
}


def digest(path: Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main():
    errors = []
    readme = README.read_text(encoding="utf-8").upper()
    for path, (size, sha256, md5) in EXPECTED.items():
        actual_sha, actual_md5 = digest(path, "sha256"), digest(path, "md5")
        actual_size = path.stat().st_size
        ok = (actual_size, actual_sha, actual_md5) == (size, sha256, md5)
        in_readme = actual_sha in readme and actual_md5 in readme and f"{size:,} B".upper() in readme
        print(f"{path.name}: size={actual_size} sha256={actual_sha} md5={actual_md5} "
              f"expected={ok} documented={in_readme}")
        if not ok or not in_readme:
            errors.append(f"artifact hash/size mismatch or stale README: {path}")

    translations = json.loads((WORK / "translations_all.json").read_text(encoding="utf-8"))
    manifest = json.loads((WORK / "manifest.json").read_text(encoding="utf-8"))
    by_name = {e["name"]: e for e in manifest["files"]}

    with ORIG.open("rb") as fo, BUILT.open("rb") as fb:
        o = mmap.mmap(fo.fileno(), 0, access=mmap.ACCESS_READ)
        b = mmap.mmap(fb.fileno(), 0, access=mmap.ACCESS_READ)
        sectors = len(o) // SECTOR
        changed = []
        for lba in range(sectors):
            off = lba * SECTOR
            if o[off : off + SECTOR] != b[off : off + SECTOR]:
                changed.append(lba)
        ecc_bad = []
        for lba in changed:
            raw = bytes(b[lba * SECTOR : (lba + 1) * SECTOR])
            if raw != encode_mode1_sector(lba, raw[16:2064]):
                ecc_bad.append(lba)
        print(f"MODE1/2352: {sectors} sectors, {len(changed)} modified, {len(ecc_bad)} EDC/ECC mismatches")
        if ecc_bad:
            errors.append(f"{len(ecc_bad)} changed sectors fail EDC/ECC")

        matched = 0
        missing = []
        unexpected = []
        for name, entry in translations.items():
            lba = by_name[name]["lba"]
            off = lba * SECTOR + 16
            first = bytes(b[off : off + 256])
            expected_packet = build_sub_packet(entry, name)
            if expected_packet is None or name == "YUKI0100.PCM":
                if first.startswith(b"SUB!WS93"):
                    unexpected.append(name)
            elif first == expected_packet:
                matched += 1
            else:
                missing.append(name)
        print(f"SUB!WS93 packets: matched={matched} missing_or_bad={len(missing)} "
              f"unexpected={len(unexpected)}")
        if missing or unexpected:
            errors.append(f"packet mismatch missing={missing[:5]} unexpected={unexpected[:5]}")
        o.close()
        b.close()

    archive = (WORK / "warau_salesman_en_script.txt").read_text(encoding="utf-8")
    blocks = re.findall(r"^\[([^\]]+)\] \((\d+\.\d+)s\)\r?\n(.*?)(?=\r?\n\[|\Z)", archive, re.M | re.S)
    bad_blocks = []
    for name, duration, body in blocks:
        expected_lines = [
            f"  {st:5.2f}s - {en:5.2f}s : {text.replace(chr(10), ' / ')}"
            for st, en, text in translations.get(name, {}).get("cues", [])
        ]
        actual_lines = [line.rstrip("\r") for line in body.splitlines() if line.strip()]
        if actual_lines != expected_lines or abs(float(duration) - translations.get(name, {}).get("duration", 0)) > 0.006:
            bad_blocks.append(name)
    archive_cued = {name for name, _, _ in blocks}
    database_cued = {name for name, e in translations.items() if e.get("cues")}
    print(f"Script archive: blocks={len(blocks)} cued_database={len(database_cued)} "
          f"mismatched={len(bad_blocks)} missing={len(database_cued - archive_cued)}")
    if bad_blocks or archive_cued != database_cued:
        errors.append("script archive is stale or differs from translations_all.json")

    print(f"Database: entries={len(translations)} subtitled={len(database_cued)} uncaptioned={len(translations)-len(database_cued)}")
    if errors:
        print("\nFAILED:")
        for error in errors:
            print("  - " + error)
        sys.exit(1)
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    main()
