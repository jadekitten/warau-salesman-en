"""Contact sheets of work/ui_audit/bg_maps for review: 4 x 3 maps per sheet, labelled."""
import glob, sys
from pathlib import Path
from PIL import Image, ImageDraw
SRC = Path(r"H:\salesman\work\ui_audit\bg_maps"); OUT = Path(r"H:\salesman\work\ui_audit\bg_sheets")
fs = sorted(glob.glob(str(SRC / (sys.argv[1] if len(sys.argv) > 1 else "*.png"))))
CW, CH, COLS, ROWS = 320, 300, 4, 3
for s in range(0, len(fs), COLS * ROWS):
    sheet = Image.new("L", (CW * COLS, (CH + 12) * ROWS), 60); d = ImageDraw.Draw(sheet)
    for k, f in enumerate(fs[s:s + COLS * ROWS]):
        im = Image.open(f); im = im.crop((0, 0, min(im.width, CW), min(im.height, CH)))
        x, y = (k % COLS) * CW, (k // COLS) * (CH + 12)
        sheet.paste(im, (x, y + 12)); d.text((x + 2, y), Path(f).stem, fill=255)
    sheet.save(OUT / f"sheet_{s // (COLS * ROWS):03d}.png")
print(len(fs), "maps")
