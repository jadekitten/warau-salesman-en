"""cmd-lz (the .CNS 'lz77 init_lit1=False' format) compressor that can hit an exact byte length.
Format: cmd 1..127 = that many literal bytes follow; cmd 0x80|(n-3), dist = copy n (3..130) bytes from
ring[d0-dist-1] (256-byte ring); cmd 0 ends the stream.
Used where a file holds several streams back to back and later ones must not move."""


def tokens(raw, init_lit1=False):
    ring = bytearray(256); d0 = 0; pos = 0; n = len(raw); out = []
    if init_lit1:                      # ring format used by .TSK / B_GR*: first byte is a bare literal
        ring[0] = raw[0]; d0 = 1; pos = 1
    while pos < n:
        best_len = best_dist = 0
        maxl = min(130, n - pos)
        if maxl >= 3:
            for dist in range(256):
                s = (d0 - dist - 1) & 0xFF
                l = 0
                # the copy may overlap what it is writing, emulate that
                while l < maxl:
                    src = (s + l) & 0xFF
                    b = ring[src] if ((src - d0) & 0xFF) >= l or l == 0 else raw[pos + ((src - d0) & 0xFF)]
                    if b != raw[pos + l]:
                        break
                    l += 1
                if l > best_len:
                    best_len, best_dist = l, dist
                    if l == maxl:
                        break
        if best_len >= 3:
            out.append(("m", best_len, best_dist)); k = best_len
        else:
            out.append(("l", raw[pos])); k = 1
        for i in range(k):
            ring[d0] = raw[pos + i]; d0 = (d0 + 1) & 0xFF
        pos += k
    return out


def tokens_opt(raw, init_lit1=False):
    """minimum-size parse (dynamic programming). Same token format as tokens().
    The ring starts as zeros and its write position equals the output position mod 256, so a copy
    with field `dist` reads the byte D = dist + 1 back, with 256 zero bytes before the start."""
    import numpy as np
    n = len(raw)
    start = 1 if init_lit1 else 0
    buf = np.concatenate([np.zeros(256, np.uint8), np.frombuffer(bytes(raw), np.uint8)])
    N = len(buf)
    idx = np.arange(N)
    maxlen = np.zeros(n, np.int32); bestd = np.zeros(n, np.int32)
    for D in range(1, 257):
        eq = np.zeros(N, bool)
        eq[D:] = buf[D:] == buf[:-D]
        # run[j] = number of consecutive True from j
        nf = np.where(~eq, idx, N)
        nf = np.minimum.accumulate(nf[::-1])[::-1]
        run = (nf - idx)[256:]
        better = run > maxlen
        maxlen[better] = run[better]; bestd[better] = D - 1
    pos = np.arange(n)
    maxlen = np.minimum(np.minimum(maxlen, 130), n - pos).tolist()
    bestd = bestd.tolist()
    INF = 1 << 60
    A = [INF] * (n + 1); M = [INF] * (n + 1); choice = [None] * (n + 1)
    A[n] = 0; M[n] = 0
    for i in range(n - 1, start - 1, -1):
        ml = maxlen[i]
        if ml >= 3:
            seg = A[i + 3:i + ml + 1]
            m = min(seg); L = 3 + seg.index(m)
            M[i] = 2 + m; mc = ("m", L, bestd[i])
        else:
            mc = None
        best = M[i]; bc = mc
        hi = min(127, n - i)
        seg = [M[i + k] + k for k in range(1, hi + 1)]
        m = min(seg); k = 1 + seg.index(m)
        if 1 + m < best:
            best = 1 + m; bc = ("l", k)
        if hi == 127 and 128 + A[i + 127] < best:
            best = 128 + A[i + 127]; bc = ("l", 127)
        A[i] = best; choice[i] = bc
    out = []; i = start
    while i < n:
        c = choice[i]
        if c[0] == "m":
            out.append(c); i += c[1]
        else:
            out.extend(("l", raw[i + t]) for t in range(c[1])); i += c[1]
            if i < n and choice[i] is not None and choice[i][0] == "m":
                pass
    return out


def serialise(toks, splits=(), first=None):
    """splits: literal positions (token index) where a new literal run must start"""
    out = bytearray(b"" if first is None else bytes([first])); lit = bytearray(); splits = set(splits)

    def flush():
        i = 0
        while i < len(lit):
            ch = lit[i:i + 127]; out.append(len(ch)); out.extend(ch); i += len(ch)
        lit.clear()
    for i, t in enumerate(toks):
        if t[0] == "l":
            if i in splits and lit:
                flush()
            lit.append(t[1])
        else:
            flush(); out.append(0x80 | (t[1] - 3)); out.append(t[2])
    flush(); out.append(0)
    return bytes(out)


def compress_exact(raw, target, init_lit1=False):
    """compress raw to exactly `target` bytes (incl. the end byte)."""
    toks = tokens(raw, init_lit1)
    first = raw[0] if init_lit1 else None
    ser = lambda t, sp=(): serialise(t, sp, first)
    data = ser(toks)
    if len(data) > target:                       # greedy is not enough: use the optimal parse
        toks = tokens_opt(raw, init_lit1)
        data = ser(toks)
    if len(data) > target:
        raise ValueError(f"stream {len(data)}B is larger than the {target}B slot")
    # 1) expand matches into literals (from the end) until within 130 bytes of the target
    pos_of = []
    p = 1 if init_lit1 else 0
    for t in toks:
        pos_of.append(p); p += t[1] if t[0] == "m" else 1
    # size with everything from token i on turned into literals, worked out in one pass:
    # bytes up to the last literal run before i + that run joined with the literal tail + end byte
    run_cost = lambda k: k + (k + 126) // 127
    base = 1 if init_lit1 else 0; run = 0; size = []
    for t, q in zip(toks, pos_of):
        size.append(base + run_cost(run + len(raw) - q) + 1)
        if t[0] == "l":
            run += 1
        else:
            base += run_cost(run) + 2; run = 0
    size.append(base + run_cost(run) + 1)
    i = len(toks)
    while i > 0 and size[i] < target - 140:
        i -= 1
    tail = pos_of[i] if i < len(toks) else len(raw)
    toks = toks[:i] + [("l", b) for b in raw[tail:]]
    # 2) fine adjust: each extra literal-run split adds exactly one byte
    cur = len(ser(toks))
    need = target - cur
    splits = []
    if need > 0:
        prev_lit = False
        for j, t in enumerate(toks):
            if t[0] == "l" and prev_lit:
                splits.append(j)
                if len(splits) == need:
                    break
            prev_lit = t[0] == "l"
    data = ser(toks, splits[:need] if need > 0 else ())
    assert len(data) == target, (len(data), target)
    return data
