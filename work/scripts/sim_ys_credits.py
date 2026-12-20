"""Linear simulation of the Episode 2 staff-roll section of SEQ_YSOP.SEQ.
Tracks which YS_MOJI atlas tile sits in each sprite VRAM tile ($400-$5FF) when each
credit sprite definition is spawned (op c1)."""
import json, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
SZ = json.load(open(Path(__file__).parent / "seq_opsizes.json"))
BASE = 0xFF5400
ATLAS_SRC = 0x230000

def sim(seq, start=0x2180, stop=0x2640):
    pc = start
    vram = {}          # vram tile -> atlas tile
    events = []
    frame = 0
    while pc < stop:
        op = struct.unpack_from(">H", seq, pc)[0]
        assert op < 0x100, f"bad op {op:04X} at {pc:04X}"
        n = SZ[str(op)]
        args = seq[pc + 2: pc + 2 + n]
        if op == 0xA2 or op == 0x47:
            src, cmd, ln = struct.unpack(">IIH", args)
            addr = ((cmd >> 16) & 0x3FFF) | ((cmd & 3) << 14)
            t0 = addr // 32
            nt = ln * 2 // 32 if op == 0xA2 else ln + 1
            a0 = (src - ATLAS_SRC) // 32
            for i in range(nt):
                vram[t0 + i] = a0 + i
            events.append(dict(kind="dma", pc=pc, frame=frame, vram=t0, atlas=a0, n=nt))
        elif op == 0xC1:
            kind, x, y, dptr, mover = struct.unpack(">HHHII", args)
            events.append(dict(kind="spawn", pc=pc, frame=frame, x=x, y=y, def_off=dptr - BASE, mover=mover,
                               vram=dict(vram)))
        elif op == 0x00:
            frame += struct.unpack(">H", args)[0]
        pc += 2 + n
    return events

if __name__ == "__main__":
    seq = Path(r"H:\salesman\work\extracted\SEQ_YSOP.SEQ").read_bytes()
    for e in sim(seq):
        if e["kind"] == "dma":
            print(f"{e['pc']:04X} t={e['frame']:5d} DMA atlas {e['atlas']:4d}..{e['atlas']+e['n']-1:4d} -> vram {e['vram']:03X}..{e['vram']+e['n']-1:03X}")
        else:
            print(f"{e['pc']:04X} t={e['frame']:5d} SPAWN def {e['def_off']:04X} x={e['x']:3X} y={e['y']:3X} mover={e['mover']:06X}")
