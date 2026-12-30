# -*- coding: utf-8 -*-
"""probe.py - find the written block of a frame, so the sweep box is right first time.

A box that starts inside the text costs a whole second pass.  This reports where the ink of the MAIN page actually runs,
having first thrown away the dark binding gutter on one side and the page edge on the other,
which otherwise swamp any simple ink profile.

  python scripts/probe.py scan41.jpg
  python scripts/probe.py scan41.jpg --side right --y 1500 3050
"""
import argparse, os, sys
import kit
import numpy as np
from PIL import Image

DL = kit.intake_dir()


def runs(v, thr):
    hit = [i for i, x in enumerate(v) if x > thr]
    return (hit[0], hit[-1]) if hit else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--side", choices=["left", "right", "auto"], default="auto",
                    help="which page of the opening carries the act")
    ap.add_argument("--y", type=int, nargs=2, default=None, help="restrict the row range")
    ap.add_argument("--pad", type=int, default=12, help="margin added to every edge")
    a = ap.parse_args()

    p = kit.intake_path(a.src)
    im = Image.open(p).convert("L")
    W, H = im.size
    y0, y1 = a.y if a.y else (int(H * 0.05), int(H * 0.95))
    arr = 255.0 - np.asarray(im.crop((0, y0, W, y1)), dtype=float)

    # The binding gutter and the outer page edge are inked down ESSENTIALLY EVERY row;
    # a column of text, however dense, leaves most rows blank.  So mask on the FRACTION
    # of rows inked, not on mean darkness - that is what tells a gutter from a heading.
    paper = np.median(arr)
    ink_thr = paper + 0.45 * (np.percentile(arr, 99.5) - paper)
    inked = (arr > ink_thr).mean(axis=0)
    dark = inked > 0.80

    # every sustained-dark band is a binding gutter or a page edge; they cut the frame
    # into panels, and the act lives in exactly one of them
    bands, s = [], None
    for i, v in enumerate(list(dark) + [False]):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s >= 4:
                bands.append((s, i))
            s = None
    cuts = [0] + [b[1] for b in bands] + [W]
    edges = sorted(set(cuts))
    panels = []
    for lo, hi in zip(edges, edges[1:]):
        for b in bands:
            if b[0] <= lo < b[1]:
                lo = b[1]
        for b in bands:
            if b[0] < hi <= b[1]:
                hi = b[0]
        if hi - lo < 200:
            continue
        sub = arr[:, lo:hi]
        c, r = sub.mean(axis=0), sub.mean(axis=1)
        # cap the scale at the 95th percentile: a surviving sliver of edge shadow would
        # otherwise set the maximum and push the threshold above every real text column
        base, top = np.percentile(c, 10), np.percentile(c, 95)
        cx0, cx1 = runs(c, base + 0.22 * (top - base))
        baser, topr = np.percentile(r, 10), np.percentile(r, 95)
        ry0, ry1 = runs(r, baser + 0.22 * (topr - baser))
        if cx0 is None or ry0 is None:
            continue
        panels.append((cx1 - cx0, lo + cx0, lo + cx1, y0 + ry0, y0 + ry1))
    if not panels:
        sys.exit("no ink found in that range - widen --y")

    print("gutters / page edges at x: %s"
          % ", ".join("%d-%d" % b for b in bands) if bands else "none detected")
    panels.sort(reverse=True)
    for n, (w, bx0, bx1, by0, by1) in enumerate(panels):
        tag = "  <- widest, almost always the act" if n == 0 else ""
        print("panel %d: ink x %d..%d  y %d..%d%s" % (n + 1, bx0, bx1, by0, by1, tag))
    w, bx0, bx1, by0, by1 = panels[0]
    print("--box %d %d %d %d" % (max(0, bx0 - a.pad), max(0, by0 - a.pad),
                                 min(W, bx1 + a.pad), min(H, by1 + a.pad)))

    # A frame is usually an OPENING, and the thin binding shadow between the two pages is
    # often too faint to detect.  So show the ink density across the panel: the facing
    # page's line-endings read as a short dense block, then a trough at the binding, then
    # the act.  One glance replaces a round of render-and-look.
    step = max(20, (bx1 - bx0) // 60)
    dens = [(x, inked[x:x + step].mean()) for x in range(bx0, bx1, step)]
    mx = max(d for _, d in dens) or 1.0
    print("\nink density across the panel (column x, bar):")
    for x, d in dens:
        print("  %5d %s" % (x, "#" * int(round(40 * d / mx))))


if __name__ == "__main__":
    main()
