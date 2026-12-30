#!/usr/bin/env python3
"""scan_view.py — make readable previews / full-res zoom crops from huge archival scans.

Usage:
  python scripts/scan_view.py page <image>  [--max 1800] [--out DIR] [--rot 90]
  python scripts/scan_view.py crop <image> --box L,T,R,B [--scale 1.0] [--out DIR] [--rot 90]
  python scripts/scan_view.py grid <image> --cols 2 --rows 3 [--max 1600] [--out DIR]

  --box accepts absolute pixels (e.g. 1200,400,2600,900) or fractions of the
        image when every value is <= 1 (e.g. 0.1,0.2,0.5,0.35).
  crop --scale 2 upsamples the crop 2x for reading small hands.

Writes PNGs into --out (default: the scratchpad) and prints the paths + sizes.
"""
import argparse, os, sys
import kit
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

DEFAULT_OUT = os.environ.get(
    "SCAN_VIEW_OUT",
    kit.scratch_dir("scanview"),
)

def _open(path, rot):
    im = Image.open(path)
    if rot:
        im = im.rotate(rot, expand=True)
    return im

def _save(im, out, name):
    os.makedirs(out, exist_ok=True)
    p = os.path.join(out, name)
    im.save(p)
    print("%s  %dx%d  %.1f KB" % (p, im.width, im.height, os.path.getsize(p) / 1024))
    return p

def _parse_box(spec, w, h):
    v = [float(x) for x in spec.split(",")]
    if len(v) != 4:
        sys.exit("--box needs 4 values L,T,R,B")
    if all(0 <= x <= 1 for x in v):
        v = [v[0] * w, v[1] * h, v[2] * w, v[3] * h]
    l, t, r, b = (int(round(x)) for x in v)
    l, t = max(0, l), max(0, t)
    r, b = min(w, r), min(h, b)
    if r <= l or b <= t:
        sys.exit("empty box after clamping: %s" % ((l, t, r, b),))
    return l, t, r, b

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["page", "crop", "grid"])
    ap.add_argument("image")
    ap.add_argument("--max", type=int, default=1800)
    ap.add_argument("--box")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--rot", type=int, default=0)
    ap.add_argument("--out", default=DEFAULT_OUT)
    a = ap.parse_args()

    stem = os.path.splitext(os.path.basename(a.image))[0]
    im = _open(a.image, a.rot)
    print("source %s  %dx%d %s" % (a.image, im.width, im.height, im.mode))

    if a.mode == "page":
        c = im.copy()
        c.thumbnail((a.max, a.max), Image.LANCZOS)
        _save(c, a.out, "%s_page.png" % stem)

    elif a.mode == "crop":
        if not a.box:
            sys.exit("crop needs --box")
        l, t, r, b = _parse_box(a.box, im.width, im.height)
        c = im.crop((l, t, r, b))
        if a.scale != 1.0:
            c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
        if max(c.size) > 2200:
            c.thumbnail((2200, 2200), Image.LANCZOS)
        _save(c, a.out, "%s_crop_%d-%d-%d-%d.png" % (stem, l, t, r, b))

    elif a.mode == "grid":
        cw, ch = im.width // a.cols, im.height // a.rows
        for ry in range(a.rows):
            for cx in range(a.cols):
                c = im.crop((cx * cw, ry * ch, (cx + 1) * cw, (ry + 1) * ch))
                c.thumbnail((a.max, a.max), Image.LANCZOS)
                _save(c, a.out, "%s_g%d%d.png" % (stem, ry, cx))

if __name__ == "__main__":
    main()
