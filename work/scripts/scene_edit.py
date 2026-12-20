"""Edit one 40x28 screen of a scene-graphics file in place.

Formats:
  cns : cmd-lz (lz77 init_lit1=False); the screen's map at `map_off`, tiles at `tile_off`.
  ring: ring lz77 (first byte literal); tiles from 0, map at `map_off`.
Only the file's first compressed stream is decoded; it is re-encoded to exactly its original
length and everything after it is copied unchanged, so later streams keep their offsets.

Tiles: a changed cell may use a tile slot that no unchanged cell uses. Every map word in the
whole map region (`map_words` words from `region_off`) that lies outside the edited cells pins its
raw tile index, so tiles shared with other maps or frames in the file are never overwritten.
"""
import struct
from pathlib import Path

from paper_maps import lz77_decomp
from cmdlz_exact import compress_exact

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")


def first_stream_len(data, init_lit1):
    pos = 1 if init_lit1 else 0
    while True:
        c = data[pos]; pos += 1
        if c == 0:
            return pos
        pos += 1 if c & 0x80 else c


class Screen:
    def __init__(self, name, fmt, map_off, tile_off=0, width=40, rows=28, region=None, tile_limit=None):
        self.name, self.fmt = name, fmt
        self.il1 = fmt == "ring"
        self.raw = (EXT / name).read_bytes()
        self.dec = bytearray(lz77_decomp(self.raw, self.il1))
        self.map_off, self.tile_off, self.w, self.h = map_off, tile_off, width, rows
        # region: (byte offset, word count) of all map data that may reference this tile set
        self.region = region or (map_off, width * rows)
        self.tile_limit = tile_limit or (len(self.dec) - tile_off) // 32
        self.words = list(struct.unpack_from(">%dH" % (width * rows), self.dec, map_off))
        self.grid = self.decode()
        self.orig = [row[:] for row in self.grid]

    def tile_px(self, t):
        o = self.tile_off + t * 32
        return [[(self.dec[o + y * 4 + x // 2] >> (4 if x % 2 == 0 else 0)) & 15 for x in range(8)] for y in range(8)]

    def decode(self):
        g = [[0] * (self.w * 8) for _ in range(self.h * 8)]
        for i, v in enumerate(self.words):
            r, c = divmod(i, self.w)
            px = self.tile_px(v & 0x7FF)
            for y in range(8):
                for x in range(8):
                    g[r * 8 + y][c * 8 + x] = px[7 - y if v & 0x1000 else y][7 - x if v & 0x800 else x]
        return g

    def save(self, label=""):
        changed = {(r, c) for r in range(self.h) for c in range(self.w)
                   if any(self.grid[r * 8 + y][c * 8:c * 8 + 8] != self.orig[r * 8 + y][c * 8:c * 8 + 8] for y in range(8))}
        ro, rn = self.region
        all_words = struct.unpack_from(">%dH" % rn, self.dec, ro)
        first = (self.map_off - ro) // 2
        pinned = {0}
        for k, v in enumerate(all_words):
            j = k - first
            if 0 <= j < self.w * self.h and divmod(j, self.w) in changed:
                continue
            pinned.add(v & 0x7FF)
        free = [t for t in range(1, self.tile_limit) if t not in pinned]
        cache = {bytes(self.dec[self.tile_off + t * 32:self.tile_off + t * 32 + 32]): t for t in pinned if t < self.tile_limit}
        for (r, c) in sorted(changed):
            tb = bytes((self.grid[r * 8 + y][c * 8 + x * 2] << 4) | self.grid[r * 8 + y][c * 8 + x * 2 + 1]
                       for y in range(8) for x in range(4))
            if tb not in cache:
                if not free:
                    raise RuntimeError(f"{self.name}: out of tile slots at row {r} col {c}")
                t = free.pop(0)
                self.dec[self.tile_off + t * 32:self.tile_off + t * 32 + 32] = tb
                cache[tb] = t
            i = r * self.w + c
            struct.pack_into(">H", self.dec, self.map_off + i * 2, (self.words[i] & 0xE000) | cache[tb])
        slot = first_stream_len(self.raw, self.il1)
        comp = compress_exact(bytes(self.dec), slot, self.il1)
        assert lz77_decomp(comp, self.il1) == bytes(self.dec)
        out = comp + self.raw[slot:]
        assert len(out) == len(self.raw)
        (ENG / self.name).write_bytes(out)
        print(f"{self.name}{label}: {len(changed)} cells re-tiled, {len(free)} tile slots left, "
              f"stream {slot}B re-encoded exactly; rest kept")
        return out
