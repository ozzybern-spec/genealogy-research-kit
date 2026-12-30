# -*- coding: utf-8 -*-
"""gridsweep.py — the R-1 sweep for a RULED TABLE, where the rows are a grid and not
a run of prose.

sweep.py bands a region by ink density. That is right for prose, and wrong for a ruled
roll: the hand slants, a cell may be blank, and the amount columns carry ink at a
different height from the names, so the detected bands drift off the ruling and a crop
ends up holding the foot of one row and the head of the next. That puts two half-rows in one "line" — a corrupt denominator, since the words recorded
against it are not the words of any row on the paper.

So the row boundaries are given explicitly here, as a fitted grid (--y0 --pitch --n, the
pitch being what the row profile's own periodicity says) or as an explicit list
(--bounds). Everything else — the crop geometry, the >=5x floor, the MANIFEST and CROP
lines in the reading ledger — is sweep.py's, so coverage.py and zoom_gate.py see no
difference between a swept region and a gridded one.

  python scripts/gridsweep.py --unit REEL-12 --frame 41 --act page --region a \
      --src scan41.jpg --x 145 895 --y0 447 --pitch 62.15 --n 37 \
      --head 385 --out a26
"""
import sys, os, io, argparse, datetime
import kit
from PIL import Image, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading

DL = kit.intake_dir()
VIEW_MAX = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True)
    ap.add_argument("--frame", "--s", dest="s", required=True)
    ap.add_argument("--act", required=True)
    ap.add_argument("--region", default="main")
    ap.add_argument("--src", required=True)
    ap.add_argument("--x", type=int, nargs=2, required=True, help="x0 x1 of the column block")
    ap.add_argument("--y0", type=float, help="top of the first gridded row")
    ap.add_argument("--pitch", type=float, help="row pitch in source px")
    ap.add_argument("--n", type=int, help="how many gridded rows")
    ap.add_argument("--head", type=float, default=None,
                    help="top of a header line sitting above the grid (one extra line)")
    ap.add_argument("--foot", type=float, default=None,
                    help="bottom of a footer line sitting below the grid (one extra line)")
    ap.add_argument("--bounds", default=None,
                    help="explicit comma-separated y boundaries, n+1 of them, instead of "
                         "--y0/--pitch/--n")
    ap.add_argument("--out", required=True)
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--seg", type=int, default=0)
    ap.add_argument("--scale", type=float, default=8.0)
    ap.add_argument("--rows-per-image", type=int, default=1,
                    help="group consecutive grid rows into one crop. Only for a NARROW "
                         "column - a stack taller than it is wide costs magnification, "
                         "because the viewer caps the LONG edge")
    ap.add_argument("--contrast", action="store_true")
    ap.add_argument("--floor", type=float, default=None,
                    help="accept a shown scale below MIN_SWEEP. Only for DISPLAY SCRIPT - a "
                         "heading whose letters are several times the body height, where the "
                         "block is too wide and too tall to reach 5x at any slicing while each "
                         "letter is still rendered far larger than a body letter at 5x. It "
                         "requires --floor-reason, and both are written into the MANIFEST so "
                         "the exception is on the record and not in the reader's head.")
    ap.add_argument("--floor-reason", default=None)
    ap.add_argument("--mode", choices=("full", "particulars"), default="full",
                    help="'particulars' (R-1): an OVERVIEW sweep "
                         "of a formulaic civil-register act at >= reading.MIN_OVERVIEW. Each "
                         "line's READ then transcribes ONLY the particulars it carries, and "
                         "every one of those tokens owes its own >=8x escalation.")
    a = ap.parse_args()
    why = reading.region_guard(a.j, a.s, a.act, a.region)
    if why:
        sys.exit(why)
    if not a.outdir:
        a.outdir = reading.crop_dir()

    if a.bounds:
        bs = [float(v) for v in a.bounds.split(",")]
    else:
        if a.y0 is None or a.pitch is None or a.n is None:
            sys.exit("REFUSED: give --bounds, or --y0 --pitch --n.")
        bs = [a.y0 + i * a.pitch for i in range(a.n + 1)]
        if a.head is not None:
            bs = [a.head] + bs
        if a.foot is not None:
            bs = bs + [a.foot]
    rows = [(int(round(bs[i])), int(round(bs[i + 1]))) for i in range(len(bs) - 1)]
    k = max(1, a.rows_per_image)
    if k > 1:
        rows = [(rows[i][0], rows[min(i + k, len(rows)) - 1][1])
                for i in range(0, len(rows), k)]

    path = kit.intake_path(a.src)
    im = Image.open(path)
    x0, x1 = a.x
    OVER = 12

    def build(t0, t1, pad, gap):
        seg = a.seg if a.seg else max(60, int(VIEW_MAX / a.scale) - OVER)
        segs, x = [], x0
        while x < x1:
            c = im.crop((max(x - OVER, 0), max(0, t0 - pad),
                         min(x + seg, x1), min(im.height, t1 + pad)))
            c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
            if a.contrast:
                c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
            segs.append(c)
            x += seg
        W = max(s.width for s in segs)
        H = sum(s.height for s in segs) + gap * (len(segs) - 1)
        return segs, W, H, gap, a.scale * min(1.0, float(VIEW_MAX) / max(W, H))

    made = []
    for n, (t0, t1) in enumerate(rows):
        # the padding above and below a row is the first thing to give: a couple of px of
        # blank paper is not evidence, and at >=8x six px of it is 48 px of the budget
        for pad, gap in ((3, 6), (2, 6), (1, 6), (0, 6), (0, 2), (0, 0),
                         (-1, 0), (-2, 0)):
            segs, W, H, gap, shown = build(t0, t1, pad, gap)
            if shown >= a.scale - 1e-6:
                break
        floor = a.floor if a.floor else (reading.MIN_OVERVIEW if a.mode == "particulars"
                                         else reading.MIN_SWEEP)
        if a.floor and not a.floor_reason:
            sys.exit("REFUSED: --floor requires --floor-reason.")
        if shown < floor:
            sys.exit("REFUSED: %s_L%02d shows at %.2fx (< %.1fx)."
                     % (a.out, n + 1, shown, floor))
        canvas = Image.new("RGB", (W, H), "white")
        yy = 0
        for sg in segs:
            canvas.paste(sg, (0, yy)); yy += sg.height + gap
        name = "%s_L%02d" % (a.out, n + 1)
        canvas.save(os.path.join(a.outdir, name + ".jpg"), quality=92)
        made.append((name, shown, t0, t1))

    ts = datetime.datetime.now().isoformat(timespec="seconds")
    ids = ",".join(n for n, _, _, _ in made)
    with io.open(reading.ledger_path(a.j, a.s), "a", encoding="utf-8") as f:
        f.write(u"- %s MANIFEST act=%s region=%s src=%s box=%d,%d,%d,%d%s lines=%d ids=%s\n"
                % (ts, a.act, a.region, os.path.basename(path), x0, rows[0][0], x1,
                   rows[-1][1], " mode=particulars" if a.mode == "particulars" else "",
                   len(made), ids))
        for nm, sh, b0, b1 in made:
            f.write(u"- %s CROP %s src=%s box=%d,%d,%d,%d shown=%.2fx\n"
                    % (ts, nm, os.path.basename(path), x0, b0, x1, b1, sh))
    print("act %s region %s: %d gridded rows, %.2f-%.2fx"
          % (a.act, a.region, len(made), min(s for _, s, _, _ in made),
             max(s for _, s, _, _ in made)))


if __name__ == "__main__":
    main()
