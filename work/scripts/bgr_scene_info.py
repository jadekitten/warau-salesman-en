"""For an Episode 3 B_GRxxx file: which B_PRG scripts load it, and the tile DMA ops that follow
(VRAM destination, tile count, source tile index in the decompressed file)."""
import re, struct, sys, glob
from pathlib import Path
EXT = Path(r"H:\salesman\work\extracted")


def names():
    t = (EXT / "BAKETA.TSK").read_bytes()
    p, out = 0x211A, []
    while all(32 < b < 127 for b in t[p:p + 8]):
        out.append(t[p:p + 8].decode()); p += 8
    return out


def info(target):
    nm = names()
    res = []
    for k in [i for i, n in enumerate(nm) if n.rstrip(".") == target]:
        for f in sorted(glob.glob(str(EXT / "B_PRG*"))):
            d = open(f, "rb").read()
            for m in re.finditer(re.escape(struct.pack(">HH", 0x0B, k)), d):
                start = m.start()
                if start % 2:
                    continue
                nxt = [x.start() for x in re.finditer(b"\x00\x0b\x00", d) if x.start() > start + 2 and x.start() % 2 == 0]
                end = nxt[0] if nxt else len(d)
                dmas = []
                for q in re.finditer(b"\x00\x0c", d[start:end]):
                    o = start + q.start()
                    if o % 2:
                        continue
                    vram, words, src = struct.unpack_from(">HHI", d, o + 2)
                    if 0x200000 <= src < 0x240000:
                        dmas.append((vram // 32, words // 16, (src - 0x200200) // 32))
                res.append((Path(f).name, hex(start), dmas))
    return res


if __name__ == "__main__":
    for t in sys.argv[1:]:
        for f, o, dm in info(t):
            print(t, f, o, ["vram %d <- %d tiles from %d" % x for x in dm])
