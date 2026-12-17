r"""Maps exact tile ranges, widths, and pixel colors of every choice phrase in YS_FONT0.DAT, YS_FONT1.DAT, and FONT.DAT."""
from pathlib import Path
from PIL import Image

ext = Path(r"H:\salesman\work\extracted")
out = Path(r"H:\salesman\work\ui_audit\ep1_choices")
out.mkdir(parents=True, exist_ok=True)
pal = [(16, 0, 24)] + [(i * 17, i * 17, i * 17) for i in range(1, 16)]

for fn in ("YS_FONT0.DAT", "YS_FONT1.DAT", "FONT.DAT"):
    d = (ext / fn).read_bytes()
    n_cols = len(d) // 64
    nibs = set()
    for b in d:
        nibs.add(b >> 4); nibs.add(b & 0xF)
    print(f"\n=== {fn}: {len(d)}B = {n_cols} 8x16 columns (nibs={sorted(nibs)}) ===")
    # Render full strip with column index ticks every 4 columns so we can read exact start/end of every phrase!
    # Wrap at 48 columns per band for easy reading
    band_w = 48
    n_bands = (n_cols + band_w - 1) // band_w
    img = Image.new("RGB", (band_w * 8, n_bands * 24), (0, 0, 0))
    px = img.load()
    for ci in range(n_cols):
        br = ci // band_w
        bc = ci % band_w
        # Draw subtle column divider tick at top of each 2-col (16px kanji) boundary
        if ci % 2 == 0:
            for y in range(4):
                px[bc * 8, br * 24 + y] = (0, 200, 255) if (ci % 10 == 0) else (80, 80, 120)
        for half in range(2):
            base = (ci * 2 + half) * 32
            for y in range(8):
                for x in range(8):
                    b = d[base + y * 4 + (x >> 1)]
                    nib = (b >> 4) if (x & 1) == 0 else (b & 0xF)
                    px[bc * 8 + x, br * 24 + 6 + half * 8 + y] = pal[nib]
    img.resize((img.width * 2, img.height * 2), Image.Resampling.NEAREST).save(out / f"grid_{fn}.png")
    print(f"  Saved grid_{fn}.png")

# Check if YS_FONT0.DAT is literally a prefix of FONT.DAT!
f0 = (ext / "YS_FONT0.DAT").read_bytes()
fd = (ext / "FONT.DAT").read_bytes()
print(f"\nYS_FONT0.DAT == FONT.DAT[:len(YS_FONT0.DAT)]? {f0 == fd[:len(f0)]}")
# Check where YS_FONT0/1/FONT.DAT are referenced in WARASE0/1/2.TSK & SUB_SYS.BIN!
for fn in ("WARASE0.TSK", "WARASE1.TSK", "WARASE2.TSK", "SUB_SYS.BIN", "PROLOGUE.BIN"):
    b = (ext / fn).read_bytes()
    for key in (b"YS_FONT0", b"YS_FONT1", b"FONT.DAT"):
        if key in b:
            print(f"  {key.decode()} referenced in {fn}")
