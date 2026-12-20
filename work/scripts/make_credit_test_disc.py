"""Build a throwaway test disc (work/credits/testdisc) from a base Track 1, with
SEQ_YSOP.SEQ's entry redirected to its ending branch so that choosing Episode 2
on the scenario map plays the Episode 2 ending/staff roll immediately.
Usage: python make_credit_test_disc.py [base_track1.bin] [extra NAME=path ...]"""
import json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from build_patched_disc import write_file_at_lba, read_sector

ROOT = Path(r"H:\salesman")
OUT = ROOT / "work" / "credits" / "testdisc"
base = Path(sys.argv[1]) if len(sys.argv) > 1 and "=" not in sys.argv[1] and not sys.argv[1].startswith("patch:") else ROOT / "Warau Salesman (Japan) (Track 1).bin"
extras = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a and not a.startswith("patch:"))
raw_patches = [a.split(":")[1:] for a in sys.argv[1:] if a.startswith("patch:")]  # patch:NAME:hexoff:hexbytes
man = {e["name"]: e for e in json.load(open(ROOT / "work" / "manifest.json"))["files"]}
man.update({e["local_name"]: e for e in list(man.values())})   # allow 'B_GRT01' for 'B_GRT01.' 
OUT.mkdir(parents=True, exist_ok=True)
t1 = OUT / "test (Track 1).bin"
shutil.copyfile(base, t1)
with open(t1, "r+b") as f:
    e = man["SEQ_YSOP.SEQ"]
    if "SEQ_YSOP.SEQ" in extras:
        data = bytearray(Path(extras.pop("SEQ_YSOP.SEQ")).read_bytes())
    else:
        data = bytearray(b"".join(read_sector(f, e["lba"] + i) for i in range((e["size"] + 2047) // 2048))[: e["size"]])
    assert data[0x44:0x4A] == bytes.fromhex("000f00ff5c1c"), data[0x44:0x4A].hex()
    if not os.getenv("WS_NO_ENDING_JUMP"):
        data[0x44:0x4A] = bytes.fromhex("00f000ff7580")
    write_file_at_lba(f, e["lba"], bytes(data))
    for name, p in extras.items():
        d = Path(p).read_bytes()
        assert len(d) <= ((man[name]["size"] + 2047) // 2048) * 2048, name
        write_file_at_lba(f, man[name]["lba"], d)
        print("patched", name)
with open(t1, "r+b") as f:
    for name, off, hx in raw_patches:
        e = man[name]
        data = bytearray(b"".join(read_sector(f, e["lba"] + i) for i in range((e["size"] + 2047) // 2048))[: e["size"]])
        o = int(off, 16)
        data[o:o + len(hx) // 2] = bytes.fromhex(hx)
        write_file_at_lba(f, e["lba"], bytes(data))
        print("raw patch", name, off, hx)
cue = (ROOT / "Warau Salesman (Japan).cue").read_text()
cue = cue.replace('"Warau Salesman (Japan) (Track 1).bin"', '"test (Track 1).bin"')
cue = cue.replace('"Warau Salesman (Japan) (Track 2).bin"', '"../../../Warau Salesman (Japan) (Track 2).bin"')
cue = cue.replace('"Warau Salesman (Japan) (Track 3).bin"', '"../../../Warau Salesman (Japan) (Track 3).bin"')
(OUT / "test.cue").write_text(cue)
print("built", OUT / "test.cue")
