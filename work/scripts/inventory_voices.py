import json
from pathlib import Path
import numpy as np

EXT = Path(r"H:\salesman\work\extracted")
MANIFEST = json.loads(Path(r"H:\salesman\work\manifest.json").read_text(encoding="utf-8"))

VOICE_PREFIXES = ("PROL", "OPEN", "YUKI", "YS_BTL", "TANO", "BAKE", "B_V", "KARA", "B_OPV")

def is_voice_file(name: str) -> bool:
    base = name.rstrip(".")
    # Exclude BAKETA.TSK, BAKETA0.TSK, BAKETA1.TSK, BAKETA17.TSK, BA_S*, etc.
    if base.endswith((".TSK", ".CNS", ".BIN", ".COM", ".DAT", ".SEQ", ".TXT", ".MSG")):
        return False
    if base.endswith(".PCM"):
        return True
    # No-extension voice files: BAKE0000..1710, B_V0016.., KARA0010.., B_OPV06, OPEN0023
    for p in ("BAKE", "B_V", "KARA", "B_OPV", "OPEN"):
        if base.startswith(p) and len(base) > len(p) and base[len(p)].isdigit():
            return True
    return False

voices = []
silent = []
by_prefix = {}

for e in MANIFEST["files"]:
    name = e["name"]
    if not is_voice_file(name):
        continue
    p = EXT / e["local_name"]
    raw = p.read_bytes()
    # Decode RF5C164 sign-magnitude
    arr = np.frombuffer(raw, dtype=np.uint8)
    mag = (arr & 0x7F).astype(np.float32)
    rms = float(np.sqrt(np.mean(mag * mag))) if len(mag) > 0 else 0.0
    peak = int(np.max(mag)) if len(mag) > 0 else 0
    # 8-char key used by SP.bin lookup ($6202): first 8 chars of ISO name before ';'
    sp_key = e["raw_name"].split(";")[0][:8].ljust(8, "\x00")
    # Prefix group
    pref = ""
    for ch in name:
        if ch.isdigit(): break
        pref += ch
    by_prefix.setdefault(pref, {"total": 0, "audible": 0, "bytes": 0})
    by_prefix[pref]["total"] += 1
    by_prefix[pref]["bytes"] += len(raw)
    if rms < 1.5 and peak < 15:
        silent.append(name)
    else:
        by_prefix[pref]["audible"] += 1
        voices.append({
            "name": name,
            "local_name": e["local_name"],
            "sp_key": e["raw_name"].split(";")[0][:8],
            "size": len(raw),
            "rms": round(rms, 2),
            "peak": peak,
        })

print(f"Total voice files: {len(voices) + len(silent)} (audible={len(voices)}, silent/empty={len(silent)})")
for pref, st in sorted(by_prefix.items(), key=lambda kv: -kv[1]["total"]):
    print(f"  {pref:12s}: total={st['total']:5d}  audible={st['audible']:5d}  MB={st['bytes']/1048576:6.2f}")

Path(r"H:\salesman\work\voice_inventory.json").write_text(json.dumps(voices, indent=2), encoding="utf-8")
print("Wrote H:\\salesman\\work\\voice_inventory.json")
