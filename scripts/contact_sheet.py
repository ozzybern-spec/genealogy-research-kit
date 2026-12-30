#!/usr/bin/env python3
"""contact_sheet.py — tile many large scans into one readable-at-a-glance sheet.

  python scripts/contact_sheet.py --dir DIR --glob '*.jpg' --start 1 --end 12 \
      --cols 4 --cell 620 --out sheet.png [--reverse]
"""
import argparse, glob, os, re
import kit
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None

OUT = kit.scratch_dir("scanview")

def num(p):
    m = re.findall(r"(\d+)", os.path.basename(p))
    return int(m[-1]) if m else -1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--glob", default="*.jpg")
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--cell", type=int, default=620)
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--out", default="sheet.png")
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(a.dir, a.glob)), key=num)
    if a.start is not None:
        files = [f for f in files if num(f) >= a.start]
    if a.end is not None:
        files = [f for f in files if num(f) <= a.end]
    if a.reverse:
        files = files[::-1]
    if not files:
        raise SystemExit("no files matched")

    cols = a.cols
    rows = (len(files) + cols - 1) // cols
    cw = a.cell
    ch = int(a.cell * 0.78) + 18
    sheet = Image.new("L", (cols * cw, rows * ch), 255)
    d = ImageDraw.Draw(sheet)

    for i, f in enumerate(files):
        im = Image.open(f).convert("L")
        im.thumbnail((cw - 8, ch - 26), Image.LANCZOS)
        x = (i % cols) * cw + (cw - im.width) // 2
        y = (i // cols) * ch + 18
        sheet.paste(im, (x, y))
        d.text(((i % cols) * cw + 6, (i // cols) * ch + 3), "f%04d" % num(f), fill=0)

    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, a.out)
    sheet.save(p)
    print(p, sheet.size, "%d frames" % len(files), "%.0f KB" % (os.path.getsize(p) / 1024))

if __name__ == "__main__":
    main()
