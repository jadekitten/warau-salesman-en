import json, struct
from pathlib import Path
from PIL import Image

EXT = Path(r"H:\salesman\work\extracted")
m = json.load(open(r"H:\salesman\work\manifest.json"))

for pref in ("TN_", "YS_", "BK_", "B_", "MOGURO", "OPT"):
    fs = [e for e in m["files"] if e["name"].startswith(pref) and not e["name"].endswith(".PCM")]
    print(f"=== {pref}* ({len(fs)}) ===")
    print(" ", ", ".join(f"{e['name']}({e['size']})" for e in fs[:35]))

with open(r"H:\salesman\Warau Salesman (Japan) (Track 1).bin", "rb") as f:
    raw = b"".join(f.read(2352)[16:2064] for _ in range(4))
sp = raw[0x800:0x1000]
print("\n=== SP.bin usercall table ===")
for k in range(10):
    off = 0x3A + k*4
    op, disp = struct.unpack(">Hh", sp[off:off+4])
    print(f"  d0={k}: @0x{0x6000+off:04X} op=0x{op:04X} target=0x{0x6000+off+2+disp:04X}")
