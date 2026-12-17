r"""
Localizes ALL 16 interactive story choices in Episode 1 (Costly Courage / Yukiko):
  - YS_FONT0.DAT (4,224 bytes = 66 8x16 cols = 4 choices)
  - YS_FONT1.DAT (15,104 bytes = 236 8x16 cols = 12 choices)
  - FONT.DAT     (6,528 bytes = 102 8x16 cols = 4 choices + 3x intro label)
Every English choice is rendered cleanly into the EXACT original pixel-column slice
using crisp 16px white typography (nibs 0 & 15, matching original bit-exact size!).
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORK = Path(r"H:\salesman\work")
EXT = WORK / "extracted"
ENG = WORK / "engine"
OUT_PREV = WORK / "ui_audit" / "ep1_choices"


def render_phrase_cols(text: str, n_cols: int, shadow_nib: int = 0) -> bytes:
    """Renders text cleanly centered/left-padded into (n_cols*8) x 16 pixels as 2-tile-tall column-major 4bpp."""
    w = n_cols * 8
    h = 16
    # Try crisp bold sans; shrink font size slightly if needed to fit comfortably inside w - 4 px!
    font = None
    for sz in (13, 12, 11, 10, 9):
        f = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", sz)
        tmp = Image.new("L", (w * 2, 24), 0)
        td = ImageDraw.Draw(tmp)
        bb = td.textbbox((0, 0), text, font=f)
        if bb[2] - bb[0] <= w - 4:
            font = f
            break
    assert font is not None, f"Text too wide for {w}px: {text}"

    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 2 - bb[0]
    ty = (h - th) // 2 - bb[1]
    d.text((tx, ty), text, font=font, fill=255)
    px = img.load()

    # Convert to nib grid (0 or 15; optional 1px drop shadow with shadow_nib)
    grid = [[0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if px[x, y] >= 112:
                grid[y][x] = 15
    if shadow_nib:
        for y in range(h - 1, 0, -1):
            for x in range(w - 1, 0, -1):
                if grid[y][x] == 0 and grid[y - 1][x - 1] == 15:
                    grid[y][x] = shadow_nib

    # Encode as column-major 2-tile-tall (top 8x8, bot 8x8) per column!
    out = bytearray(n_cols * 64)
    for ci in range(n_cols):
        for half in range(2):
            base = (ci * 2 + half) * 32
            for y in range(8):
                for x in range(0, 8, 2):
                    p0 = grid[half * 8 + y][ci * 8 + x]
                    p1 = grid[half * 8 + y][ci * 8 + x + 1]
                    out[base + y * 4 + (x >> 1)] = (p0 << 4) | p1
    return bytes(out)


def build_font_file(fn: str, phrases: list[tuple[int, str]], shadow_nib: int = 0):
    orig = (EXT / fn).read_bytes()
    total_cols = sum(c for c, _ in phrases)
    assert total_cols * 64 == len(orig), f"{fn}: {total_cols*64} != {len(orig)}"

    out = bytearray()
    for n_cols, txt in phrases:
        out.extend(render_phrase_cols(txt, n_cols, shadow_nib=shadow_nib))
    assert len(out) == len(orig)
    (ENG / fn).write_bytes(bytes(out))
    print(f"Wrote {ENG / fn} ({len(out)}B, {len(phrases)} English phrases)")

    # Save visual preview of all phrases stacked neatly!
    max_w = max(c for c, _ in phrases) * 8
    prev = Image.new("RGB", (max_w + 16, len(phrases) * 20 + 8), (16, 0, 24))
    ppx = prev.load()
    pal = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]
    off = 0
    for idx, (n_cols, _) in enumerate(phrases):
        for ci in range(n_cols):
            for half in range(2):
                base = off + (ci * 2 + half) * 32
                for y in range(8):
                    for x in range(8):
                        b = out[base + y * 4 + (x >> 1)]
                        nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                        ppx[8 + ci * 8 + x, 4 + idx * 20 + half * 8 + y] = pal[nib]
        off += n_cols * 64
    prev.resize((prev.width * 2, prev.height * 2), Image.Resampling.NEAREST).save(OUT_PREV / f"en_{fn}.png")


def main():
    ENG.mkdir(parents=True, exist_ok=True)
    OUT_PREV.mkdir(parents=True, exist_ok=True)

    f0_phrases = [
        (16, "I have no choice!"),
        (16, "Try talking it out."),
        (14, "I must help her!"),
        (20, "Just stand by and watch."),
    ]
    build_font_file("YS_FONT0.DAT", f0_phrases)

    f1_phrases = [
        (26, "Ask her to leave right now."),
        (20, "Hide her for now."),
        (16, "Try wearing it."),
        (14, "Better not."),
        (16, "I want to know."),
        (30, "Maybe I shouldn't know."),
        (20, "Tell the truth."),
        (18, "Lie to them."),
        (24, "Who is this weird guy?"),
        (20, "Offer him some tea."),
        (8,  "Look!"),
        (24, "Better not look..."),
    ]
    build_font_file("YS_FONT1.DAT", f1_phrases)

    font_dat_phrases = f0_phrases + [
        (12, "I'm Moguro."),
        (12, "I'm Moguro."),
        (12, "I'm Moguro."),
    ]
    build_font_file("FONT.DAT", font_dat_phrases, shadow_nib=2)


if __name__ == "__main__":
    main()
