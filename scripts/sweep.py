# -*- coding: utf-8 -*-
"""sweep.py — the R-1 full-record sweep: one crop per written line at >=3.5x,
registered in the reading ledger as a MANIFEST so coverage can be measured.

  python scripts/sweep.py --unit REEL-12 --frame 41 --act 142 \
      --src scan41.jpg --box 480 420 2070 3420 --out s341

--act is REQUIRED: scope the manifest to the ACT, not the page, so a neighbouring act on
the same opening is not swept for nothing.  Pass --act page only where the record carries
no act number.  --region defaults to "main"; declare margin columns, interlineations and
the foot as their own regions, or they are silently unread.

Every emitted crop must show at >= 5x or the run is refused: the sweep IS the evidence
pass, not an orientation pass.  Escalation to >=8x on a tight crop of the individual word
is a genuinely second look, reserved for names, places, numbers, dates and anything that
will not resolve at 5x.
"""
import sys, os, io, argparse, datetime
import kit
from PIL import Image, ImageOps
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading

DL = kit.intake_dir()
VIEW_MAX = 2000


def detect_lines(im, box, minh=10, gap=6, thr_frac=0.22, maxh=0):
    """Row-darkness banding, made box-independent and self-splitting.

    The threshold is taken from the RANGE of the row profile, not its mean: a mean-based
    cut moves when the box is resized (blank margin in or out), which silently changes the
    line count - and a denominator that moves is not a denominator.  Any band taller than
    1.8x the median is then split at its internal minima, so a dense passage cannot hide
    ten lines inside one 'line'.
    """
    x0, y0, x1, y1 = box
    # Crop BEFORE stretching the contrast. Stretching the whole image first lets a dark
    # border set the black point so
    # the paper and the ink end up a few levels apart and no row ever crosses the
    # threshold.
    g = np.asarray(ImageOps.autocontrast(im.convert("L").crop(box)), dtype=float)
    d = (255.0 - g).mean(axis=1)
    lo, hi = float(d.min()), float(d.max())
    thr = lo + thr_frac * (hi - lo)
    on = d > thr

    bands, s = [], None
    for i, v in enumerate(on):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s >= minh:
                bands.append([s, i])
            s = None
    if s is not None and len(on) - s >= minh:
        bands.append([s, len(on)])
    if not bands:
        return []

    merged = []
    for b in bands:
        if merged and b[0] - merged[-1][1] < gap:
            merged[-1][1] = b[1]
        else:
            merged.append(list(b))

    # A band far SHORTER than the median is not a line. It is the ascender row or the
    # descender tail of one, cut off from the body by a faint gap. Left alone it becomes a
    # crop a few pixels tall - illegible at any magnification - and, worse, the words of
    # the real line end up split across two "lines", so the ledger carries tokens that are
    # not words on the paper.
    # So absorb every sliver into the neighbour it sits closest to, repeatedly, since a
    # sliver can sit between two slivers.
    def absorb(bs):
        for _ in range(4):
            if len(bs) < 3:
                break
            hs = sorted(b[1] - b[0] for b in bs)
            med = hs[len(hs) // 2] or 1
            # merge each sliver into the NEARER neighbour, and only across a gap small
            # enough to be the break between a body and its own ascenders - never across
            # the gap that separates two lines, which is about the median height itself
            hit = None
            for k, b in enumerate(bs):
                if b[1] - b[0] >= 0.55 * med:
                    continue
                up = b[0] - bs[k - 1][1] if k else 10 ** 6
                dn = bs[k + 1][0] - b[1] if k + 1 < len(bs) else 10 ** 6
                if min(up, dn) <= 0.45 * med:
                    hit = (k, up <= dn)
                    break
            if hit is None:
                break
            k, upward = hit
            if upward:
                bs[k - 1][1] = bs[k][1]
            else:
                bs[k + 1][0] = bs[k][0]
            bs = bs[:k] + bs[k + 1:]
        return bs

    merged = absorb(merged)
    hs = sorted(b[1] - b[0] for b in merged)
    med = hs[len(hs) // 2] or 1

    # The ceiling is normally 1.8x the median band height, but that is region-local and
    # fails exactly when it is needed: on a faint plate most bands come out merged, so the
    # median is itself a merged height and nothing ever splits. --maxh gives an explicit
    # ceiling in pixels for those cases.
    limit = maxh if maxh else 1.8 * med

    def split(b, depth=0):
        h = b[1] - b[0]
        if h <= limit or depth > 6:
            return [tuple(b)]
        seg = d[b[0]:b[1]]
        # the guard band at each end must scale with the CEILING, not the median: with a
        # merged median the guard swallows the whole band and no cut is ever found
        k = max(minh, int(min(med, limit) * 0.45))
        inner = seg[k:len(seg) - k]
        if len(inner) < 3:
            return [tuple(b)]
        cut = b[0] + k + int(np.argmin(inner))
        if cut - b[0] < minh or b[1] - cut < minh:
            return [tuple(b)]
        return split([b[0], cut], depth + 1) + split([cut, b[1]], depth + 1)

    out = []
    for b in merged:
        out.extend(split(b))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True)
    ap.add_argument("--frame", "--s", dest="s", required=True)
    ap.add_argument("--act", required=True, help="act number, or 'page' when the record has none")
    ap.add_argument("--region", default="main")
    ap.add_argument("--src", required=True)
    ap.add_argument("--box", type=int, nargs=4, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--outdir", default=None,
                    help="where to write the crops; default .work/crops")
    ap.add_argument("--seg", type=int, default=0,
                    help="segment width; 0 (the default) tunes it per band so the whole "
                         "line fits one image at --scale - never split the box by column")
    ap.add_argument("--scale", type=float, default=None,
                    help="default 5.0, or reading.MIN_OVERVIEW (2.5) in --mode particulars")
    ap.add_argument("--lines-per-image", type=int, default=None,
                    help="default 1, or 3 in --mode particulars")
    ap.add_argument("--mode", choices=("full", "particulars"), default="full",
                    help="'particulars' (R-1): an OVERVIEW sweep at >= "
                         "reading.MIN_OVERVIEW. Each line's READ transcribes ONLY its "
                         "particulars (names, places, numbers, dates, ages, occupations, "
                         "relationships, sums, and in a notarial/court act the operative verb "
                         "and who->whom), and every one of those tokens owes its own >=8x "
                         "escalation. Written into the MANIFEST as mode=particulars.")
    ap.add_argument("--contrast", action="store_true")
    ap.add_argument("--thr", type=float, default=0.22,
                    help="row-darkness threshold as a fraction of the profile's range. "
                         "Lower it for a faint hand or a low-contrast plate: at 0.22 "
                         "some photographs yield only the heaviest cores of each line and "
                         "whole lines go undetected")
    ap.add_argument("--maxh", type=int, default=0,
                    help="explicit ceiling in pixels on a band's height; any taller band is "
                         "split at its internal minima. Needed on a faint plate, where the "
                         "median height is itself a merged height so nothing ever splits")
    ap.add_argument("--allow-gaps", action="store_true",
                    help="accept vertical gaps wider than two line-heights as blank paper; "
                         "without it a gap is REFUSED, because lines inside one never enter "
                         "the manifest and so are never owed")
    a = ap.parse_args()
    why = reading.region_guard(a.j, a.s, a.act, a.region)
    if why:
        sys.exit(why)
    PART = a.mode == "particulars"
    if a.scale is None:
        a.scale = reading.MIN_OVERVIEW if PART else 5.0
    if a.lines_per_image is None:
        a.lines_per_image = 3 if PART else 1
    FLOOR = reading.MIN_OVERVIEW if PART else reading.MIN_SWEEP
    if not a.outdir:
        a.outdir = reading.crop_dir()

    path = kit.intake_path(a.src)
    im = Image.open(path)
    x0, y0, x1, y1 = a.box
    bands = detect_lines(im, (x0, y0, x1, y1), thr_frac=a.thr, maxh=a.maxh)
    if not bands:
        sys.exit("REFUSED: no text lines detected in that box - check the region.")

    # continuity check: no unexplained vertical gap wider than 2x the median line height
    hs = sorted(b[1] - b[0] for b in bands)
    med = hs[len(hs) // 2]
    holes = []
    for p, q in zip(bands, bands[1:]):
        if q[0] - p[1] > 2 * med:
            holes.append("%d-%d" % (y0 + p[1], y0 + q[0]))
    if holes and not a.allow_gaps:
        # A gap is not a warning, it is a corrupt denominator. Lines inside it never enter
        # the MANIFEST, so they are never owed, and coverage.py will in due course report
        # the frame COMPLETE with those lines unread - the one failure this whole apparatus
        # exists to prevent. So: refuse, and make the reader deal with it.
        sys.exit("REFUSED: vertical gaps wider than two line-heights at y=%s.\n"
                 "         Those lines would never enter the manifest and so would never be\n"
                 "         owed. Lower --thr if the ink is faint, sweep the gap as its own\n"
                 "         region, or pass --allow-gaps if the gap is genuinely blank paper."
                 % ", ".join(holes))
    if holes:
        print("note: gaps at y=%s accepted as blank by --allow-gaps" % ", ".join(holes))

    groups = [bands[i:i + a.lines_per_image] for i in range(0, len(bands), a.lines_per_image)]
    made = []
    OVER, GAP = 15, 6

    def build(xa, xb, t0, t1, seg, pad):
        """Stack the x-slices of one band into a single image; return it and its shown scale."""
        segs, x = [], xa
        while x < xb:
            c = im.crop((max(x - OVER, 0), max(0, t0 - pad), min(x + seg, xb),
                         min(im.height, t1 + pad)))
            c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
            if a.contrast:
                c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
            segs.append(c)
            x += seg
        W = max(s_.width for s_ in segs)
        H = sum(s_.height for s_ in segs) + GAP * (len(segs) - 1)
        shown = a.scale * min(1.0, float(VIEW_MAX) / max(W, H))
        canvas = Image.new("RGB", (W, H), "white")
        yy = 0
        for s_ in segs:
            canvas.paste(s_, (0, yy)); yy += s_.height + GAP
        return canvas, shown

    # widest slice that still fits the viewer at full scale: fewer slices means a shorter
    # stack, so this is also the choice that keeps the tallest band inside the budget
    seg_auto = int(VIEW_MAX / a.scale) - OVER
    for n, grp in enumerate(groups):
        seg = a.seg if a.seg else seg_auto
        t0, t1 = y0 + grp[0][0], y0 + grp[-1][1]
        for pad in (8, 5, 3, 2):
            canvas, shown = build(x0, x1, t0, t1, seg, pad)
            if shown >= FLOOR:
                break
        if shown >= FLOOR:
            name = "%s_L%02d" % (a.out, n + 1)
            canvas.save(os.path.join(a.outdir, name + ".jpg"), quality=90)
            made.append((name, shown, t0, t1))
            continue
        # a band too tall for one image at this scale is halved by x rather than dropped;
        # both halves go in the manifest, so the line is still read end to end
        xm = x0 + (x1 - x0) // 2
        parts = []
        for suf, (xa, xb) in zip("ab", ((x0, xm + OVER), (xm, x1))):
            canvas, shown = build(xa, xb, t0, t1, seg, 3)
            if shown < FLOOR:
                sys.exit("REFUSED: %s_L%02d%s still shows at %.2fx (< %.1fx); the band at "
                         "y=%d-%d is too tall - give it its own region."
                         % (a.out, n + 1, suf, shown, FLOOR, t0, t1))
            parts.append(("%s_L%02d%s" % (a.out, n + 1, suf), canvas, shown))
        for name, canvas, shown in parts:
            canvas.save(os.path.join(a.outdir, name + ".jpg"), quality=90)
            made.append((name, shown, t0, t1))
        print("  note: band %d split in two by width (%s)"
              % (n + 1, ", ".join(p[0] for p in parts)))

    ts = datetime.datetime.now().isoformat(timespec="seconds")
    ids = ",".join(n for n, _, _, _ in made)
    with io.open(reading.ledger_path(a.j, a.s), "a", encoding="utf-8") as f:
        f.write(u"- %s MANIFEST act=%s region=%s src=%s box=%d,%d,%d,%d%s lines=%d ids=%s\n"
                % (ts, a.act, a.region, os.path.basename(path), x0, y0, x1, y1,
                   " mode=particulars" if PART else "", len(made), ids))
        for nm, sh, b0, b1 in made:
            f.write(u"- %s CROP %s src=%s box=%d,%d,%d,%d shown=%.2fx\n"
                    % (ts, nm, os.path.basename(path), x0, b0, x1, b1, sh))
    print("act %s region %s: %d images, %d source lines, %.2f-%.2fx"
          % (a.act, a.region, len(made), len(bands),
             min(s for _, s, _, _ in made), max(s for _, s, _, _ in made)))
    for nm, sh, _, _ in made:
        print("  %s  %.2fx" % (nm, sh))


main()
