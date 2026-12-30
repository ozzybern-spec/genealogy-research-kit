# -*- coding: utf-8 -*-
"""spanline.py - tile a line's x-range into the WIDEST spans that still show at >=8x.

Hand-picking a span box is the fiddly part of an escalation pass: too wide and
zoom_crop.py refuses it, too narrow and the frame costs twice the images it needs.  The
width that fits is fixed arithmetic - slice count x band height against the viewer
budget - so compute it instead of guessing.

  python scripts/spanline.py --unit REEL-12 --frame 41 --src scan41.jpg \
      --out z194 --line L01 --band 1304 1359 --x 500 1660

Each span is cut by zoom_crop.py span, so it lands in the ledger exactly as a hand-cut
one would.
"""
import sys, os, math, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reading

VIEW_MAX, OVER, GAP, PAD = 2000, 12, 6, 2


def tile(x0, x1, bandh, scale):
    seg = max(60, int(VIEW_MAX / scale) - OVER)
    h = int((bandh + 2 * PAD) * scale)
    n = max(1, int((VIEW_MAX + GAP) // (h + GAP)))      # slices that fit the stack
    w = n * seg
    return [(a, min(a + w, x1)) for a in range(x0, x1, w)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True); ap.add_argument("--frame", "--s", dest="s", required=True)
    ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--line", required=True)
    ap.add_argument("--band", type=int, nargs=2, required=True)
    ap.add_argument("--x", type=int, nargs=2, required=True)
    ap.add_argument("--scale", type=float, default=8.0)
    ap.add_argument("--outdir", default=reading.crop_dir())
    ap.add_argument("--contrast", action="store_true")
    a = ap.parse_args()

    y0, y1 = a.band
    parts = tile(a.x[0], a.x[1], y1 - y0, a.scale)
    for i, (xa, xb) in enumerate(parts):
        name = "%s_%s_%c" % (a.out, a.line, "abcdefgh"[i])
        cmd = [sys.executable, os.path.join(HERE, "zoom_crop.py"), "span",
               "--unit", a.j, "--frame", a.s, "--src", a.src, "--out", name,
               "--box", str(xa), str(y0 - PAD), str(xb), str(y1 + PAD),
               "--scale", str(a.scale), "--outdir", a.outdir]
        if a.contrast:
            cmd.append("--contrast")
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        print((r.stdout or r.stderr).strip())


main()
