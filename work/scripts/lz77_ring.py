"""Compressor for the 256-byte-ring LZ77 used by the TANOMOSI/BAKETA sub modules
(decompressor: inspect_dcopy_dload_full.lz77_decomp).

Stream: [first byte literal if init_lit1], then commands:
  0x00            end
  0x01-0x7F n     n literal bytes follow
  0x80-0xFF       copy (cmd & 0x7F) + 3 bytes from ring[(pos - dist - 1) & 0xFF], dist = next byte
"""


def lz77_comp(data: bytes, init_lit1: bool = True) -> bytes:
    out = bytearray()
    n = len(data)
    pos = 0
    if init_lit1:
        out.append(data[0])
        pos = 1
    lits = bytearray()
    heads = {}

    def flush():
        i = 0
        while i < len(lits):
            k = min(0x7F, len(lits) - i)
            out.append(k)
            out.extend(lits[i:i + k])
            i += k
        lits.clear()

    def add(p):
        if p + 3 <= n:
            heads.setdefault(data[p:p + 3], []).append(p)

    for p in range(pos):
        add(p)
    while pos < n:
        best_len, best_src = 0, 0
        cands = heads.get(data[pos:pos + 3])
        if cands:
            # drop candidates outside the 256-byte ring
            while cands and cands[0] < pos - 256:
                cands.pop(0)
            for s in reversed(cands):
                L = 0
                mx = min(130, n - pos)
                while L < mx and data[s + L] == data[pos + L]:
                    L += 1
                if L > best_len:
                    best_len, best_src = L, s
                    if L == mx:
                        break
        if best_len >= 3:
            flush()
            dist = pos - best_src - 1
            out.append(0x80 | (best_len - 3))
            out.append(dist & 0xFF)
            for p in range(pos, pos + best_len):
                add(p)
            pos += best_len
        else:
            lits.append(data[pos])
            add(pos)
            pos += 1
    flush()
    out.append(0)
    return bytes(out)


if __name__ == "__main__":
    import sys, io, contextlib
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    with contextlib.redirect_stdout(io.StringIO()):
        from inspect_dcopy_dload_full import lz77_decomp
    raw = Path(sys.argv[1]).read_bytes()
    dec = lz77_decomp(raw, True)
    c = lz77_comp(dec)
    assert lz77_decomp(c, True) == dec
    print(len(raw), "orig file;", len(c), "recompressed; dec", len(dec))
