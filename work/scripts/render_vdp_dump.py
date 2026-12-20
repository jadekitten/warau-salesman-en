"""Render a shadow-VDP dump (vdp_shadow.lua format) to PNG and report layer usage.

Dump layout: 64 KiB VRAM, 128 B CRAM, 128 B VSRAM, 32 B registers.
Usage: python render_vdp_dump.py dump.bin out.png
"""
import struct
import sys

from PIL import Image


def load(path):
    b = open(path, "rb").read()
    vram = b[:0x10000]
    cram = struct.unpack(">64H", b[0x10000:0x10080])
    vsram = struct.unpack(">64H", b[0x10080:0x10100])
    regs = b[0x10100:0x10120]
    return vram, cram, vsram, regs


def colour(cram, pal, idx):
    c = cram[pal * 16 + idx]
    r, g, b = (c >> 1) & 7, (c >> 5) & 7, (c >> 9) & 7
    return (r * 36, g * 36, b * 36)


def tile_px(vram, t, x, y, hf, vf):
    if hf:
        x = 7 - x
    if vf:
        y = 7 - y
    b = vram[(t * 32 + y * 4 + x // 2) & 0xFFFF]
    return (b >> 4) if x % 2 == 0 else b & 15


def plane_dims(regs):
    sz = regs[16]
    w = {0: 32, 1: 64, 3: 128}.get(sz & 3, 32)
    h = {0: 32, 1: 64, 3: 128}.get((sz >> 4) & 3, 32)
    return w, h


def render(path, out=None, layers=("B", "A", "S")):
    vram, cram, vsram, regs = load(path)
    W, H = (320 if regs[12] & 1 else 256), 224
    a_base = (regs[2] & 0x38) << 10
    b_base = (regs[4] & 7) << 13
    s_base = (regs[5] & 0x7F) << 9
    hs_base = (regs[13] & 0x3F) << 10
    pw, ph = plane_dims(regs)
    img = Image.new("RGB", (W, H), colour(cram, (regs[7] >> 4) & 3, regs[7] & 15))
    px = img.load()
    hmode = regs[11] & 3

    def hscroll(plane, y):
        if hmode == 0:
            o = hs_base
        elif hmode == 2:
            o = hs_base + (y & ~7) * 4
        else:
            o = hs_base + y * 4
        v = struct.unpack_from(">HH", vram, o & 0xFFFF)
        return v[0] if plane == "A" else v[1]

    def draw_plane(plane, base):
        for y in range(H):
            vs = vsram[0 if plane == "A" else 1] & 0x3FF
            hs = hscroll(plane, y) & 0x3FF
            yy = (y + vs) % (ph * 8)
            for x in range(W):
                xx = (x - hs) % (pw * 8)
                e = struct.unpack_from(">H", vram, (base + ((yy // 8) * pw + xx // 8) * 2) & 0xFFFF)[0]
                c = tile_px(vram, e & 0x7FF, xx % 8, yy % 8, e & 0x800, e & 0x1000)
                if c:
                    px[x, y] = colour(cram, (e >> 13) & 3, c)

    if "B" in layers:
        draw_plane("B", b_base)
    if "A" in layers:
        draw_plane("A", a_base)
    sprites = []
    if "S" in layers:
        i = 0
        for _ in range(80):
            y, sz, attr, x = struct.unpack_from(">HHHH", vram, s_base + i * 8)
            sprites.append((i, y, sz, attr, x))
            i = sz & 0x7F
            if i == 0:
                break
        for (_, y, sz, attr, x) in reversed(sprites):
            w, h = ((sz >> 10) & 3) + 1, ((sz >> 8) & 3) + 1
            sx, sy = (x & 0x1FF) - 128, (y & 0x3FF) - 128
            hf, vf = attr & 0x800, attr & 0x1000
            for tx in range(w):
                for ty in range(h):
                    ctx = (w - 1 - tx) if hf else tx
                    cty = (h - 1 - ty) if vf else ty
                    t = (attr & 0x7FF) + ctx * h + cty
                    for yy in range(8):
                        for xx in range(8):
                            c = tile_px(vram, t, xx, yy, hf, vf)
                            X, Y = sx + tx * 8 + xx, sy + ty * 8 + yy
                            if c and 0 <= X < W and 0 <= Y < H:
                                px[X, Y] = colour(cram, (attr >> 13) & 3, c)
    if out:
        img.save(out)
    return img, dict(a=a_base, b=b_base, s=s_base, hs=hs_base, pw=pw, ph=ph, sprites=sprites, regs=regs.hex())


if __name__ == "__main__":
    _, info = render(sys.argv[1], sys.argv[2])
    print({k: (hex(v) if isinstance(v, int) else v) for k, v in info.items() if k != "sprites"},
          "sprites", len(info["sprites"]))
