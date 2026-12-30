# -*- coding: utf-8 -*-
"""recrop.py - regenerate the sweep images for a frame from the ledger's own CROP lines.

The crop JPGs are working artifacts and get cleaned up; the MANIFEST is the denominator
and must never be written twice.  Re-running sweep.py to get the pictures back appends a
second manifest for the same act, which inflates what the frame owes and leaves two rival
denominators in the ledger.  So this regenerates the images from the boxes already
recorded, writing nothing to the ledger.

  python scripts/recrop.py --unit REEL-12 --frame 41 --region main2

With no --region it takes the LAST manifest of each act in the ledger, which is the live
one after any SUPERSEDE.
"""
import sys, os, re, argparse
import kit
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading

DL = kit.intake_dir()
VIEW_MAX = 2000
OVER, GAP = 15, 6

_MAN = re.compile(r"MANIFEST act=(\S+) region=(\S+) src=(\S+) box=(\d+),(\d+),(\d+),(\d+)(?: mode=\S+)? lines=\d+ ids=(\S+)")
_CROP = re.compile(r"CROP (\S+) src=(\S+) box=(\d+),(\d+),(\d+),(\d+) shown=([\d.]+)x")


def build(im, xa, xb, t0, t1, scale, pad, contrast=False):
    segs, x = [], xa
    seg = int(VIEW_MAX / scale) - OVER
    while x < xb:
        c = im.crop((max(x - OVER, 0), max(0, t0 - pad), min(x + seg, xb),
                     min(im.height, t1 + pad)))
        c = c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS)
        if contrast:
            c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
        segs.append(c)
        x += seg
    W = max(s.width for s in segs)
    H = sum(s.height for s in segs) + GAP * (len(segs) - 1)
    shown = scale * min(1.0, float(VIEW_MAX) / max(W, H))
    canvas = Image.new("RGB", (W, H), "white")
    yy = 0
    for s in segs:
        canvas.paste(s, (0, yy)); yy += s.height + GAP
    return canvas, shown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True)
    ap.add_argument("--frame", "--s", dest="s", required=True)
    ap.add_argument("--region", default=None)
    ap.add_argument("--act", default=None)
    ap.add_argument("--only", default=None, help="comma-separated crop ids")
    ap.add_argument("--outdir", default=reading.crop_dir())
    ap.add_argument("--scale", type=float, default=5.0)
    ap.add_argument("--contrast", action="store_true")
    a = ap.parse_args()

    lines = open(reading.ledger_path(a.j, a.s), encoding="utf-8").read().splitlines()
    live, crops = {}, {}
    for ln in lines:
        m = _MAN.search(ln)
        if m:
            act, region, src = m.group(1), m.group(2), m.group(3)
            if a.region and region != a.region:
                continue
            if a.act and act != a.act:
                continue
            live[act] = (region, src, set(m.group(8).split(",")))
        m = _CROP.search(ln)
        if m:
            crops[m.group(1)] = (m.group(2), tuple(int(m.group(i)) for i in range(3, 7)))
    if not live:
        sys.exit("no MANIFEST matched")

    want = set(a.only.split(",")) if a.only else None
    n = 0
    for act, (region, src, ids) in sorted(live.items()):
        path = kit.intake_path(src)
        im = Image.open(path)
        for cid in sorted(ids):
            if want and cid not in want:
                continue
            if cid not in crops:
                print("  %s: no CROP line, skipped" % cid); continue
            _, (x0, t0, x1, t1) = crops[cid]
            if cid.endswith(("a", "b")) and cid[:-1] + "a" in ids and cid[:-1] + "b" in ids:
                xm = x0 + (x1 - x0) // 2
                xa, xb = (x0, xm + OVER) if cid.endswith("a") else (xm, x1)
                canvas, shown = build(im, xa, xb, t0, t1, a.scale, 3, a.contrast)
            else:
                for pad in (8, 5, 3, 2):
                    canvas, shown = build(im, x0, x1, t0, t1, a.scale, pad, a.contrast)
                    if shown >= reading.MIN_SWEEP:
                        break
            if shown < reading.MIN_SWEEP:
                print("  %s: REFUSED, would show at %.2fx" % (cid, shown)); continue
            canvas.save(os.path.join(a.outdir, cid + ".jpg"), quality=90)
            print("  %s  %.2fx" % (cid, shown))
            n += 1
    print("regenerated %d crops (ledger untouched)" % n)


main()
