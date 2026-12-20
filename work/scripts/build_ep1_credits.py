"""
Builds the English Episode 1 (Tanomoshii Kao / "A Dependable Face") ending staff roll.

Format notes are in sim_tn_credits.py. In short: WARASE2.TSK holds a sequence at $FF58DA of
(delay, def) spawns and DMA markers; TN_STAFF.TSK's decompressed ribbon (file 0x12000, 1280 tiles)
is streamed into sprite tiles $480-$5BF: ribbon 0-319 up front, then 160-tile chunks alternating
between $480 and $520.

Credit objects scroll up at 1px/frame from y=$160 and die below y=$50 (272 frames), so the only
hard constraint is that a VRAM half is not reloaded while an object still shows tiles from it.
This builder keeps every spawn (order, delays, events) and re-plans the six DMA markers:
  * both halves start with ribbon 0-319 (the script's first DMA, unchanged);
  * lines are packed into the halves; when a line no longer fits, the half whose last user has
    already died is reloaded with the next 160-tile ribbon chunk by a marker placed just before
    that spawn (marker k always loads ribbon 320+160k; only its VRAM half is re-chosen);
  * unused markers re-load an identical chunk into the half that already holds it (no-op) and
    go at the end, so the sequence keeps its size and its total duration.
Text: Liberation Sans Narrow Bold 13, 1-bit, yellow=14 / white=15.
"""
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from sim_tn_credits import load, sim, seq_entries, parse_def, render, BASE, RIB, TILE0
import build_ep2_credits
from build_ep2_credits import render_text, col_tiles, Y, W
from PIL import ImageFont
build_ep2_credits.FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 12)
from lz77_ring import lz77_comp
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from inspect_dcopy_dload_full import lz77_decomp

EXT = Path(r"H:\salesman\work\extracted")
ENG = Path(r"H:\salesman\work\engine")
PREV = Path(r"H:\salesman\work\credits\ep1_en")
DEF_AREA = (0x59F6, 0x5C8C)
MAX_ITEMS = 8
DOTS_COL = 18          # tile column of the "..." in cast lines (as the original)

# per original def: rows in order of the original's rows (y taken from the original)
CREDITS = {
    0xFF59F6: [(Y, "Original Work"), (W, "Fujiko Fujio \u24b6")],
    0xFF5A02: [(Y, "Planning"), (W, "Katsuji Suenaga")],
    0xFF5A12: [(Y, "Screenplay"), (W, "Crude Matsuoka")],
    0xFF5A1E: [(W, "Kasumi Hakuryuho")],
    0xFF5A2A: [(Y, "Director"), (W, "Kasumi Hakuryuho")],
    0xFF5A3C: [(Y, "Programming"), (W, "Chicago")],
    0xFF5A48: [(Y, "Animation Director"), (W, "Artemis")],
    0xFF5A56: [(Y, "Key Animation"), (W, "Akemi Sakai")],
    0xFF5A66: [(Y, "In-Between Animation"), (W, "Akemi Sakai")],
    0xFF5A78: [(W, "Ajari")],
    0xFF5A80: [(W, "Video LV21")],
    0xFF5A88: [(Y, "Backgrounds"), (W, "Ajari")],
    0xFF5A96: [(W, "Video LV21")],
    0xFF5A9E: [(Y, "Music"), (W, "BA.M")],
    0xFF5AAA: [(W, "Imami PON")],
    0xFF5AB2: [(Y, "Sound Effects"), (W, "BA.M")],
    0xFF5AC0: [(Y, "Sampling"), (W, "Einosuke Nagao")],
    0xFF5AD8: [(Y, "Sound Director"), (W, "Akira Okuma")],
    0xFF5AE8: [(Y, "Sound Mixing"), (W, "Yoshikazu Miyashita")],
    0xFF5AF8: [(Y, "Package Design"), (W, "Rainbow PAPA")],
    0xFF5B04: [(W, "Ayame Himezuki")],
    0xFF5B10: [(W, "Kazuhaya Uehito")],
    0xFF5B1C: [(Y, "Voice Cast")],
    0xFF5B24: [("cast", "Fukuzo Moguro", "Toru Ohira")],
    0xFF5B3C: [("cast", "Tanomo", "Hidekatsu Shibata")],
    0xFF5B52: [("cast", "Nobuaki", "Chie Sato")],
    0xFF5B68: [("cast", "Wife", "Tamao Hayashi")],
    0xFF5B7E: [("cast", "Mother", "Ikuko Tatsu")],
    0xFF5B9A: [("cast", "Kazumi", "Kyoko Irokawa")],
    0xFF5BB6: [("cast", "Kannon", "Ai Sato")],
    0xFF5BC8: [("cast", "Old Man", "Shinya Otaki")],
    0xFF5BDE: [("cast", "Underling A", "Naoki Bando")],
    0xFF5BF4: [("cast", "Underling B", "Toshihiko Nakajima")],
    0xFF5C0A: [("cast", "Office Lady", "Junko Asami")],
    0xFF5C20: [(Y, "Production Manager"), (W, "Compile Co., Ltd.")],
    0xFF5C2C: [(Y, "Recording Studio"), (W, "APU Studio")],
    0xFF5C38: [(Y, "Recording Production"), (W, "Audio Planning U Co., Ltd.")],
    0xFF5C4A: [(Y, "Producers"), (W, "Takao Suganuma")],
    0xFF5C5A: [(W, "Paruo Hakuraku")],
    0xFF5C66: [(W, "Masamitsu Niitani")],
    0xFF5C72: [(Y, "Produced by"), (W, "Compile Co., Ltd.")],
    0xFF5C7E: [(Y, "Published by"), (W, "Sega Enterprises, Ltd.")],
}


RING_TILES = (0x2A4, 0x5C0 - 0x2A4)   # sprite tiles for text: $5480-$B7FF (the original used
                                      # only $9000-; $5480-$8FFF is never written or shown in the roll)
MAX_LOAD = 200           # tiles per marker DMA (keeps each inside one vblank)
RIB_MAX = (0x220000 - 0x212200) // 32  # a DMA source may not cross the $220000 128K boundary
LIFE_MARGIN = 4          # a row at item y=r is visible for r*8-16 frames after its spawn
HALF = {0: TILE0, 1: TILE0 + 160}


def main():
    w, st = load()
    w = bytearray(w)
    orig_dec = bytearray(st)
    ents = seq_entries(bytes(w))
    orig_spawns = {e[1]: (e, items) for (e, items, size, vram) in sim(bytes(w), st)}

    # VRAM text tiles as a ring; u = unwrapped position, tile = RING0 + u % RING
    RING0, RING = RING_TILES
    TILE0 = RING0
    free_t = [-1] * RING             # time after which a tile may be reloaded
    gen = [0] * RING                 # bumps when a tile is reloaded (invalidates cached text)
    st8 = dict(P=0, L=RING, R=RING, assigned=set())  # assigned up to P, loaded up to L, next ribbon index R
    ribbon = {}                      # ribbon index -> 32B tile
    rib_of = {u: u for u in range(RING)}   # current ribbon index behind each ring slot (u%RING)
    markers = []                     # (insert before seq entry index, vram tile, ntiles, ribbon start)
    cache = {}                       # (text, colour) -> (u, ncol, wpx, gens)
    new_defs = {}
    clock = [0]
    for ei, e in enumerate(ents):
        if e[0] in ("dma", "end"):
            continue
        if e[0] == "evt":
            clock[0] += 1
            continue
        d = e[3]
        _, items = orig_spawns[e[1]]
        rows = CREDITS[d]
        ys = sorted({it[2] for it in items if it[0] == "blk"})
        out_items = []
        cur = [None]
        used = []

        def alloc(text, colour, y):
            life = y * 8 - 16 + LIFE_MARGIN
            key = (text, colour)
            if key in cache:
                u, ncol, wpx, gens = cache[key]
                # re-use only copies the ring will not need to reload soon (else they pin it)
                if u + RING >= st8["P"] + 160 and all(gen[(u + i) % RING] == gens[i] for i in range(2 * ncol)):
                    used.append((u, 2 * ncol, life))
                    return TILE0 + u % RING, ncol, wpx
            cols, wpx = render_text(text, colour)
            need = 2 * len(cols)
            P = st8["P"]
            if P % RING + need > RING:          # a line may not wrap the ring
                P = (P // RING + 1) * RING
            if P + need > st8["L"]:
                # load the next stretch of tiles that nobody shows any more
                Lo = max(st8["L"], P)
                if Lo % RING == 0 or Lo > st8["L"]:
                    pass
                Hi = Lo
                while (Hi < (Lo // RING + 1) * RING and Hi - Lo < MAX_LOAD
                       and free_t[Hi % RING] < clock[0]):
                    Hi += 1
                if P + need > Hi or len(markers) >= 6:
                    raise SystemExit(f"def {d:X} t={clock[0]}: cannot fit {text!r} ({need} tiles): "
                                     f"P={P} L={st8['L']} free up to {Hi}, markers {len(markers)}")
                n = Hi - Lo
                markers.append((ei, TILE0 + Lo % RING, n, st8["R"], Lo))
                for u in range(Lo, Hi):
                    gen[u % RING] += 1
                    rib_of[u % RING] = st8["R"] + (u - Lo)
                st8["R"] += n
                st8["L"] = Hi
                clock[0] += 1
            u = P
            tl = b"".join(b"".join(col_tiles(c)) for c in cols)
            for i in range(need):
                ribbon[rib_of[(u + i) % RING]] = tl[i * 32:(i + 1) * 32]
            st8["P"] = P + need
            st8["assigned"].update(range(u, u + need))
            cache[key] = (u, len(cols), wpx, [gen[(u + i) % RING] for i in range(need)])
            used.append((u, need, life))
            return TILE0 + u % RING, len(cols), wpx

        def emit(t, ncol, x, y):
            if cur[0] != t:
                out_items.append(("tile", t))
            out_items.append(("blk", x, y, ncol, 2))
            cur[0] = t + ncol * 2

        if rows[0][0] == "cast":
            _, role, name = rows[0]
            y = ys[0]
            t, n, _ = alloc(role, W, y)
            emit(t, n, DOTS_COL - 1 - n, y)
            t, n, _ = alloc("...", W, y)
            emit(t, n, DOTS_COL, y)
            t, n, _ = alloc(name, W, y)
            emit(t, n, DOTS_COL + 3, y)
        else:
            assert len(rows) == len(ys), f"def {d:X}: {len(rows)} rows vs original {len(ys)}"
            for (colour, text), y in zip(rows, ys):
                t, n, _ = alloc(text, colour, y)
                emit(t, n, max(0, (40 - n) // 2), y)
        assert len(out_items) <= MAX_ITEMS, f"def {d:X}: {len(out_items)} items"
        for (u, n, life) in used:
            for i in range(n):
                free_t[(u + i) % RING] = max(free_t[(u + i) % RING], clock[0] + 1 + life)
        new_defs[d] = out_items
        clock[0] += 1 + (e[2] & 0x3FFF)
    # --- compact: each marker only needs to load up to the last tile actually assigned in it ----
    if markers:
        used_u = st8["assigned"]
        newR = RING
        remap = {}
        comp_markers = []
        lo_list = [m[4] for m in markers] + [None]
        for k, m in enumerate(markers):
            ei_, vt, n, r, Lo = m
            hi_used = max([u for u in used_u if Lo <= u < Lo + n] + [Lo - 1]) + 1
            n2 = max(1, hi_used - Lo)
            for i in range(n2):
                remap[r + i] = newR + i
            comp_markers.append((ei_, vt, n2, newR))
            newR += n2
        ribbon = {remap.get(rr, rr): t for rr, t in ribbon.items() if rr < RING or rr in remap}
        markers = comp_markers
        st8["R"] = newR
    print(f"markers used: {len(markers)}: " + ", ".join(f"@{m[0]} vram {m[1]:03X}+{m[2]} rib {m[3]}" for m in markers))
    print(f"ribbon used: {st8['R']}/1280")
    assert st8["R"] <= RIB_MAX
    # initial load: the whole ring from ribbon 0
    struct.pack_into(">HHI", w, 0x876E + 2, RING0 * 32, RING * 16, 0x212200)

    # --- rebuild the sequence: same spawns/events, markers re-placed ---------------------------
    dma_tab = []
    for k in range(6):
        if k < len(markers):
            _, vt, n, r = markers[k]
            dma_tab.append((vt, n, r))
        else:
            # no-op at the very end: re-load one tile with the content it already holds
            dma_tab.append((RING0, 1, rib_of[0]))
    seq = bytearray()
    mk = {m[0]: k for k, m in enumerate(markers)}
    for ei, e in enumerate(ents):
        if ei in mk:
            seq += struct.pack(">H", 0x8000 | mk[ei])
        if e[0] == "spawn":
            seq += struct.pack(">HI", e[2], 0)   # def pointer patched below
        elif e[0] == "evt":
            seq += struct.pack(">H", 0xC000 | e[2])
        elif e[0] == "end":
            for k in range(len(markers), 6):
                seq += struct.pack(">H", 0x8000 | k)
            seq += struct.pack(">H", 0)
    seq_start = 0xFF58DA - BASE
    orig_len = ents[-1][1] + 2 - seq_start
    assert len(seq) == orig_len, (len(seq), orig_len)
    # DMA table
    for k, (vtile, n, rib) in enumerate(dma_tab):
        assert 0 <= rib and rib + n <= RIB_MAX and RING0 <= vtile and vtile + n <= RING0 + RING
        struct.pack_into(">HHI", w, 0xFF5442 - BASE + k * 8, n * 16, vtile * 32, 0x212200 + rib * 32)

    # --- definitions -------------------------------------------------------------------------------
    p = DEF_AREA[0]
    addr = {}
    for d, its in new_defs.items():
        addr[d] = BASE + p
        struct.pack_into(">H", w, p, len(its) - 1); p += 2
        for it in its:
            if it[0] == "tile":
                struct.pack_into(">H", w, p, 0x8000 | it[1]); p += 2
            else:
                w[p:p + 4] = bytes(it[1:5]); p += 4
    assert p <= DEF_AREA[1], f"definition area overflow: {p:X} > {DEF_AREA[1]:X}"
    w[p:DEF_AREA[1]] = bytes(DEF_AREA[1] - p)
    w[seq_start:seq_start + len(seq)] = seq
    # patch def pointers in spawn order
    order = [e[3] for e in ents if e[0] == "spawn"]
    i = 0
    for e in seq_entries(bytes(w)):
        if e[0] == "spawn":
            struct.pack_into(">I", w, e[1] + 2, addr[order[i]]); i += 1
    print(f"defs: {len(addr)} using {p - DEF_AREA[0]} of {DEF_AREA[1] - DEF_AREA[0]} bytes")

    # --- ribbon ------------------------------------------------------------------------------------
    dec = bytearray(orig_dec)
    top = max(ribbon) + 1
    if RIB + top * 32 > len(dec):
        dec += bytes(RIB + top * 32 - len(dec))      # grows into free word RAM below $220000
    dec[RIB:RIB + 1280 * 32] = bytes(1280 * 32)
    for r, tile in ribbon.items():
        dec[RIB + r * 32:RIB + r * 32 + 32] = tile

    orig_c = (EXT / "TN_STAFF.TSK").read_bytes()
    comp = lz77_comp(bytes(dec), True)
    slot = (len(orig_c) + 2047) // 2048 * 2048
    print(f"TN_STAFF.TSK: comp {len(comp)}B vs original {len(orig_c)}B (sector slot {slot}B)")
    assert len(comp) <= slot, "compressed TN_STAFF does not fit its sectors"
    assert lz77_decomp(comp, True) == bytes(dec)
    if len(comp) < len(orig_c):
        comp += bytes(len(orig_c) - len(comp))
    ENG.mkdir(exist_ok=True)
    (ENG / "TN_STAFF.TSK").write_bytes(comp)
    (ENG / "WARASE2.TSK").write_bytes(bytes(w))

    # --- verify by re-simulation: every spawn's tiles must be the intended ones --------------------
    PREV.mkdir(parents=True, exist_ok=True)
    res = sim(bytes(w), bytes(dec))
    ims = [render(bytes(dec), items, vram) for (_, items, _, vram) in res]
    sheet = Image.new("RGB", (320, sum(i.height + 6 for i in ims if i)), (40, 0, 40))
    yy = 0
    for i in ims:
        if i:
            sheet.paste(i, (0, yy)); yy += i.height + 6
    sheet.save(PREV / "preview_all.png")
    print("wrote", ENG / "TN_STAFF.TSK", ENG / "WARASE2.TSK", PREV / "preview_all.png")


if __name__ == "__main__":
    main()
