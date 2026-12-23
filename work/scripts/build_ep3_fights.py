"""Episode 3 fist fights: English menus and fighter names (B_GRB00 tiles, B_PRG02/36/37/38 maps).

The four fight programs share one block of 4bpp tiles in B_GRB00 (decompressed offset 0x9C00).
Tiles 0x00-0x7C are the menu text and names (colour 15 on 1); 0x7D and up are the cursor and box and stay.
Each program holds the same uncompressed map table, with tile numbers relative to that block:
  names 4x2 cells (Isobe, big man, Shibume, Hidemi), then further on
  title 12x2, options 6x6, title 12x2, options 4x6, title 12x2
Run after build_second_pass_signs.py, which also edits B_GRB00 (this builds on the copy in work/engine)."""
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_patch import ENG, EXT, Pic

TILES, COUNT, BLANK = 0x9C00, 0x7D, 9
FONT = ImageFont.truetype("C:/Windows/Fonts/lucon.ttf", 13)          # Lucida Console: 8 px per letter
TITLES = ("What now?", "Aim where?", "Guard where?")
ACTIONS = ("Punch", "Kick", "Special")
TARGETS = ("Head", "Gut", "Legs")
NAMES = ("Isobe", "Big Man", "Shibume", "Hidemi")                     # in the order the table stores them
JP_NAMES = list(range(0x5F, 0x67))                                   # 磯部, the first name: finds the table
JP_TITLE = [0, 1, 2, 3, 4, 5, 6, 7, 8, 0x808, 9, 9, 10, 11, 12, 13]    # どうする?

# narrow name letters, 11 rows: capitals and ascenders 0-8, x-height 3-8, descender to 10
G = {
    "I": "111 010 010 010 010 010 010 010 111",
    "S": "0111 1000 1000 1000 0110 0001 0001 0001 1110",
    "H": "1001 1001 1001 1001 1111 1001 1001 1001 1001",
    "B": "1110 1001 1001 1001 1110 1001 1001 1001 1110",
    "M": "10001 11011 11011 10101 10101 10001 10001 10001 10001",
    "i": "1 0 0 1 1 1 1 1 1",
    "b": "1000 1000 1000 1110 1001 1001 1001 1001 1110",
    "d": "0001 0001 0001 0111 1001 1001 1001 1001 0111",
    "h": "1000 1000 1000 1110 1001 1001 1001 1001 1001",
    "s": "000 000 000 011 100 110 011 001 110",
    "o": "0000 0000 0000 0110 1001 1001 1001 1001 0110",
    "e": "0000 0000 0000 0110 1001 1111 1000 1001 0110",
    "u": "0000 0000 0000 1001 1001 1001 1001 1001 0111",
    "m": "00000 00000 00000 11110 10101 10101 10101 10101 10101",
    "a": "0000 0000 0000 0110 0001 0111 1001 1001 0111",
    "n": "0000 0000 0000 1110 1001 1001 1001 1001 1001",
    "g": "0000 0000 0000 0111 1001 1001 1001 1001 0111 0001 0110",
    " ": "0",
}


def text(s, w, adv=8):
    """one line of menu text, w cells wide, 16 px high"""
    a = np.zeros((16, w * 8), np.uint8)
    for k, c in enumerate(s):
        im = Image.new("1", (9, 16)); d = ImageDraw.Draw(im); d.fontmode = "1"; d.text((0, 1), c, 1, FONT)
        g = np.array(im, np.uint8)
        n = min(9, a.shape[1] - k * adv)
        assert not g[:, n:].any(), (s, c)
        a[:, k * adv:k * adv + n] |= g[:, :n]
    return a


def name(s, right):
    """a fighter's name in 32x16, towards the hearts' side"""
    rows = np.zeros((16, 64), np.uint8); x = 0
    for c in s:
        for y, r in enumerate(G[c].split()):
            for i, b in enumerate(r):
                rows[y + 3, x + i] |= int(b)
        x += len(G[c].split()[0]) + 1
    x -= 1
    assert x <= 32, (s, x)
    at = min(2, 32 - x) if right else max(0, 31 - x)
    out = np.zeros((16, 32), np.uint8); out[:, at:at + x] = rows[:, :x]
    return out


def main(save):
    pic = Pic("B_GRB00", chain=(ENG / "B_GRB00").exists())
    blank = bytes(pic.dec[TILES + BLANK * 32:TILES + BLANK * 32 + 32])
    assert blank == b"\x11" * 32
    slots, known = [t for t in range(COUNT) if t != BLANK], {blank: BLANK}

    def cells(a):
        """bitmap -> map words, making tiles as needed"""
        out = []
        for y in range(0, a.shape[0], 8):
            for x in range(0, a.shape[1], 8):
                p = np.where(a[y:y + 8, x:x + 8], 15, 1).astype(np.uint8)
                b = (p[:, ::2] << 4 | p[:, 1::2]).tobytes()
                if b not in known:
                    known[b] = slots.pop(0)
                    o = TILES + known[b] * 32; pic.dec[o:o + 32] = b
                out.append(known[b])
        return out

    names = [name(n, right=i in (1, 2)) for i, n in enumerate(NAMES)]
    titles = [text(t, 12) for t in TITLES]
    acts = np.vstack([text(t, 6) if len(t) < 7 else squeeze(t) for t in ACTIONS])
    tgts = np.vstack([text(t, 4) for t in TARGETS])
    nm = sum((cells(n) for n in names), [])
    mn = sum((cells(a) for a in (titles[0], acts, titles[1], tgts, titles[2])), [])
    print(f"{COUNT - 1 - len(slots)} tiles used, {len(slots)} free")
    for f in ("B_PRG02", "B_PRG36", "B_PRG37", "B_PRG38"):
        d = bytearray(next(p for p in (EXT / f, EXT / (f + ".")) if p.exists()).read_bytes())
        for key, words in ((JP_NAMES, nm), (JP_TITLE, mn)):
            k = struct.pack(">%dH" % len(key), *key)
            at = [m.start() for m in re.finditer(re.escape(k), bytes(d))]
            assert len(at) == 1, (f, at)
            struct.pack_into(">%dH" % len(words), d, at[0], *words)
            print(f, hex(at[0]), len(words), "words")
        if save:
            (ENG / f).write_bytes(d)
    sheet = Image.new("L", (110 * 5, 260 * 5), 60); y = 2
    for a in [*names, *titles, acts, tgts]:
        sheet.paste(Image.fromarray(a * 255).resize((a.shape[1] * 5, a.shape[0] * 5), 0), ((0 if a.shape[1] > 60 else 5), y))
        y += a.shape[0] * 5 + 4
    out = Path("H:/salesman/work/ui_audit/second_signs/fights.png"); sheet.save(out)
    if save:
        pic.save()


def squeeze(s):
    """7 letters in 6 cells"""
    a = text(s, 8)
    cols, x = np.zeros((16, 48), np.uint8), 0
    for k in range(len(s)):
        g = a[:, k * 8:k * 8 + 8]; on = np.flatnonzero(g.any(0)); g = g[:, on[0]:on[-1] + 1]
        cols[:, x:x + g.shape[1]] = g; x += g.shape[1] + 1
    assert x <= 49, x
    return cols


if __name__ == "__main__":
    main("--save" in sys.argv)
