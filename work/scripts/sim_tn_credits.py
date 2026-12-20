"""Episode 1 (Tanomoshii Kao) ending staff roll: decoder / simulator.

Lives in WARASE2.TSK (Main CPU module at $FF0000), chapter 0x17 script at $FF8740.
  * TN_STAFF.TSK decompresses (lz77, first byte literal) into Word RAM; its text ribbon is
    file offset 0x12000..0x1C000 (1280 tiles, 16px tall, column-major, 2 tiles per 8px column).
  * The script DMAs ribbon tiles 0..319 to VRAM $9000 (sprite tiles $480-$5BF) up front.
  * A sequence at $FF58DA drives the roll, one word per entry:
      0x00xx/0x01xx d, L def  -> wait d frames, then spawn a scrolling credit object using def
      0x8000+n                -> DMA ribbon tiles 320+160n.. (160 tiles) to $9000 (n even) / $A400 (n odd)
      0xC000+n                -> special event n (page-wait etc.)
      0x0000                  -> end
  * A def: W count-1, then count items; an item is either a tile word (bit 15 set, 0x8000|tile)
    which sets the current tile, or 4 bytes (x/8, y/8, w, h) - a w x h block of sprite tiles
    starting at the current tile; the current tile advances by w*h.
    Compiled into a 0x28-byte slot ($FF5CAA): at most 8 items (tile words included).
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
BASE = 0xFF0000
SEQ = 0xFF58DA
RIB = 0x12000
TILE0 = 0x480


def load():
    w = (EXT / "WARASE2.TSK").read_bytes()
    st = lz77_decomp((EXT / "TN_STAFF.TSK").read_bytes(), True)
    return w, st


def parse_def(w, addr):
    o = addr - BASE
    cnt = struct.unpack_from(">H", w, o)[0] + 1
    o += 2
    items = []
    tile = None
    for _ in range(cnt):
        if w[o] & 0x80:
            tile = struct.unpack_from(">H", w, o)[0] & 0x7FFF
            o += 2
            items.append(("tile", tile))
        else:
            x, y, ww, hh = w[o:o + 4]
            o += 4
            items.append(("blk", x, y, ww, hh))
    return items, o - (addr - BASE)


def seq_entries(w):
    o = SEQ - BASE
    out = []
    while True:
        v = struct.unpack_from(">H", w, o)[0]
        if v == 0:
            out.append(("end", o))
            break
        top = v >> 14
        if top in (0, 1):
            ptr = struct.unpack_from(">I", w, o + 2)[0]
            out.append(("spawn", o, v, ptr))
            o += 6
        elif top == 2:
            out.append(("dma", o, v & 0x7FFF))
            o += 2
        else:
            out.append(("evt", o, v & 0x3FFF))
            o += 2
    return out


DMA_TAB = 0xFF5442      # 6 entries: W words, W vram dest, L word-RAM src
RIB_SRC0 = 0x212200     # word-RAM address of ribbon tile 0 (as the script's first DMA)


def dma_entry(w, n):
    words, dest, src = struct.unpack_from(">HHI", w, DMA_TAB - BASE + n * 8)
    return words // 16, dest // 32, (src - RIB_SRC0) // 32


INIT_DMA = 0x876E       # script op 0d (W vram dest, W words, L src) that loads the first ribbon tiles


def init_dma(w):
    dest, words, src = struct.unpack_from(">HHI", w, INIT_DMA + 2)
    return words // 16, dest // 32, (src - RIB_SRC0) // 32


def sim(w, st):
    """yield (entry, items, size, vram dict tile->ribbon index) for each spawn"""
    n0, d0, r0 = init_dma(w)
    vram = {d0 + i: r0 + i for i in range(n0)}
    res = []
    for e in seq_entries(w):
        if e[0] == "dma":
            ntiles, dst, rib = dma_entry(w, e[2])
            for i in range(ntiles):
                vram[dst + i] = rib + i
        elif e[0] == "spawn":
            items, size = parse_def(w, e[3])
            res.append((e, items, size, dict(vram)))
    return res


def render(st, items, vram, scale=1):
    from PIL import Image
    pal = {0: (0, 0, 0), 14: (255, 230, 0), 15: (255, 255, 255)}
    blocks = []
    tile = None
    for it in items:
        if it[0] == "tile":
            tile = it[1]
            continue
        _, x, y, ww, hh = it
        blocks.append((x, y, ww, hh, tile))
        tile += ww * hh
    if not blocks:
        return None
    y0 = min(b[1] for b in blocks)
    W = 320
    H = (max(b[1] + b[3] for b in blocks) - y0) * 8
    im = Image.new("RGB", (W, H))
    px = im.load()
    for (x, y, ww, hh, t) in blocks:
        for cx in range(ww):
            for cy in range(hh):
                rib = vram.get(t + cx * hh + cy)
                if rib is None:
                    continue
                for yy in range(8):
                    for xx in range(8):
                        b = st[RIB + rib * 32 + yy * 4 + xx // 2]
                        c = (b >> 4) if xx % 2 == 0 else b & 15
                        X, Y = x * 8 + cx * 8 + xx, (y - y0) * 8 + cy * 8 + yy
                        if c and X < W:
                            px[X, Y] = pal.get(c, (c * 17,) * 3)
    return im


if __name__ == "__main__":
    from PIL import Image
    w, st = load()
    for e in seq_entries(w):
        print(e[0], hex(e[1] + BASE), *[hex(v) for v in e[2:]])
    res = sim(w, st)
    ims = [render(st, items, vram) for (_, items, _, vram) in res]
    H = sum(i.height + 6 for i in ims if i)
    sheet = Image.new("RGB", (320, H), (40, 0, 40))
    y = 0
    for i in ims:
        if i:
            sheet.paste(i, (0, y))
            y += i.height + 6
    out = Path(r"H:\salesman\work\credits\ep1_jp_defs.png")
    sheet.save(out)
    print(len(res), "spawns ->", out)
