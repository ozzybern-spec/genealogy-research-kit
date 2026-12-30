"""zoom_crop.py - cut crops at a VERIFIED magnification, then log what they say.

A viewer shrinks any image whose long edge passes 2000 px, so a crop saved at 8x may be
SHOWN at 3x. This tool works out the shown scale and refuses anything below the floor.

  span       cut a run of words at >=8x (what names, dates and numbers need)
  crop       cut a box at >=3x
  readmany   log overview lines      TSV: crop, what, reading
  read5many  log >=8x readings       TSV: crop, class, tokens (a;b;c), reading
  read / read5 / declare / declaremany / supersede / show

  python scripts/zoom_crop.py span --unit REEL-12 --frame 41 --src scan41.jpg \\
      --box 900 1200 1300 1260 --out names1

--src is a file name in the intake folder, or a path. Crops go to .work/crops.
Ledger: readings/<unit>__<frame>.md, append-only.
"""
import argparse, os, re, sys, datetime
import kit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
DL = kit.intake_dir()
VIEW_MAX = 2000      # the image viewer's long-edge cap
MIN_SHOWN = 3.0


def ledger(j, s):
    return reading.ledger_path(j, s)


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def cmd_crop(a):
    src = kit.intake_path(a.src)
    im = Image.open(src)
    x0, y0, x1, y1 = a.box
    # equal-width slices: a short last slice leaves blank canvas that costs as much as ink
    a.seg = -(-(x1 - x0) // max(1, -(-(x1 - x0) // a.seg)))
    segs, x = [], x0
    while x < x1:
        c = im.crop((max(x - 20, 0), y0, min(x + a.seg, x1, im.width), min(y1, im.height)))
        c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
        if a.contrast:
            c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
        segs.append(c)
        x += a.seg
    outs = []
    for n, i in enumerate(range(0, len(segs), a.stack)):
        g = segs[i:i + a.stack]
        W = max(s.width for s in g); H = sum(s.height for s in g) + 12 * (len(g) - 1)
        shown = a.scale * min(1.0, VIEW_MAX / max(W, H))
        if shown < MIN_SHOWN:
            sys.exit(f"REFUSED: {a.out}_{n} would show at {shown:.2f}x (< {MIN_SHOWN}x). "
                     f"Use a narrower --seg, a shorter box, or --stack 1.")
        canvas = Image.new("RGB", (W, H), "white"); yy = 0
        for s in g:
            canvas.paste(s, (0, yy)); yy += s.height + 12
        name = f"{a.out}_{n}"
        canvas.save(os.path.join(a.outdir, name + ".jpg"), quality=90)
        outs.append((name, shown))
    with open(ledger(a.j, a.s), "a", encoding="utf-8") as f:
        for name, shown in outs:
            f.write(f"- {now()} CROP {name} src={os.path.basename(src)} box={x0},{y0},{x1},{y1} shown={shown:.2f}x\n")
    for name, shown in outs:
        print(f"{name}.jpg  shown {shown:.2f}x")


VERDICT = ("confirms", "confirmed", "matches the profile", "as expected", "as the profile",
           "correct", "same as the profile", "no change", "\u2713", "\u2714")


def _shown(p, crop):
    if not os.path.exists(p):
        return 0.0
    best = 0.0
    for line in open(p, encoding="utf-8").read().splitlines():
        if " CROP " + crop + " " in line and "shown=" in line:
            # a composite crop line carries trailing fields (words=N), so read the
            # shown= token alone rather than the rest of the line
            tok = line.rsplit("shown=", 1)[1].split()[0]
            best = max(best, float(tok.rstrip("x")))
    return best


def _min_for(p, crop):
    """R-1 item 5c: a line of a mode=particulars manifest is an
    overview sweep and is read at >= reading.MIN_OVERVIEW; every other crop keeps
    MIN_SHOWN."""
    if os.path.exists(p):
        for line in open(p, encoding="utf-8").read().splitlines():
            if " MANIFEST " in line and "mode=particulars" in line and "ids=" in line:
                ids = line.rsplit("ids=", 1)[1].split()[0].split(",")
                if crop in ids:
                    return reading.MIN_OVERVIEW
    return MIN_SHOWN


def cmd_read(a):
    p = ledger(a.j, a.s)
    sh = _shown(p, a.crop)
    if sh < _min_for(p, a.crop):
        sys.exit("REFUSED: no crop '%s' at >= %.1fx in %s"
                 % (a.crop, _min_for(p, a.crop), os.path.basename(p)))
    verbatim = a.reading.split("||", 1)[0].strip()
    if len(verbatim) < 6:
        sys.exit("REFUSED: the reading must BEGIN with the verbatim transcription; "
                 "commentary goes after '||'. Nothing transcribed here.")
    low = verbatim.lower()
    for v in VERDICT:
        if v in low:
            sys.exit("REFUSED: '%s' is a verdict, not a reading. Transcribe what is on "
                     "the paper; put any comparison after '||'." % v)
    with open(p, "a", encoding="utf-8") as f:
        f.write("- %s READ [%s] %s :: %s\n" % (now(), a.crop, a.what, a.reading))
    need = reading.needs_zoom(verbatim, a.j)
    print("recorded")
    if need:
        print("OWED at >=%.1fx: %s" % (reading.MIN_ZOOM, ", ".join(need)))


def cmd_read5(a):
    p = ledger(a.j, a.s)
    sh = _shown(p, a.crop)
    if sh < reading.MIN_ZOOM:
        sys.exit("REFUSED: crop '%s' shows at %.2fx; dates, numbers, proper nouns and "
                 "anything uncertain need >= %.1fx."
                 % (a.crop, sh, reading.MIN_ZOOM))
    if not a.tokens.strip():
        sys.exit("REFUSED: --tokens must name the tokens this reading covers.")
    toks = [x for x in a.tokens.split(";") if x.strip()]
    if a.cls == "common":
        bad = [x for x in toks if any(ch.isdigit() for ch in x)]
        if bad:
            sys.exit("REFUSED: %s contains digits; a number is never a 'common' word."
                     % ", ".join(bad))
    with open(p, "a", encoding="utf-8") as f:
        f.write("- %s READ5 [%s] class=%s tokens=%s :: %s\n"
                % (now(), a.crop, a.cls, a.tokens, a.reading))
    if a.cls == "common":
        with open(reading.glossary_path(a.j), "a", encoding="utf-8") as f:
            for x in toks:
                f.write("- %s COMMON %s j=%s s=%s crop=%s\n" % (now(), x, a.j, a.s, a.crop))
        g = reading.load_glossary(a.j)
        done = [x for x in toks if g.get(x.lower(), 0) >= reading.GLOSS_MIN]
        print("recorded (common):", a.tokens)
        if done:
            print("  now exempt in unit %s (>=%d confirmations): %s"
                  % (a.j, reading.GLOSS_MIN, ", ".join(done)))
    else:
        print("recorded (%s):" % a.cls, a.tokens)


def _ink_profile(im, x0, x1, y0, y1):
    """Ink per source column in the middle band of the line (ascenders and descenders of
    neighbouring lines kept out), so word gaps show as near-zero columns."""
    import numpy as np
    h = y1 - y0
    a = np.asarray(im.convert("L").crop((x0, y0 + h // 4, x1, y1 - h // 4)), dtype=np.int16)
    return (a < np.median(a) - 55).sum(axis=0)


def _best_gap(prof, lo, hi, base):
    """Middle of the longest run of near-blank columns in prof[lo:hi] (absolute x = base+i);
    None if the window holds no near-blank column at all."""
    best, run, start = None, 0, lo
    for i in range(max(0, lo), min(len(prof), hi)):
        if prof[i] <= 1:
            if run == 0:
                start = i
            run += 1
            if best is None or run > best[0]:
                best = (run, start)
        else:
            run = 0
    return None if best is None else base + best[1] + best[0] // 2


def _snap(im, box, maxpad=150):
    """Widen a span box outwards to the nearest gap between words, so no word is cut
    in half at either edge (a cut word is read as a fragment and misread)."""
    x0, y0, x1, y1 = box
    L, R = max(0, x0 - maxpad), min(im.width, x1 + maxpad)
    prof = _ink_profile(im, L, R, y0, y1)
    if prof[x0 - L] > 1:
        g = _best_gap(prof, 0, x0 - L, L)
        x0 = g if g is not None else L
    if prof[min(x1, R - 1) - L] > 1:
        g = _best_gap(prof, x1 - L, R - L, L)
        x1 = g if g is not None else R
    return x0, y0, x1, y1


def _render(im, a, box, out, src):
    """Cut, stack and save one span; returns None when saved, else the zoom it would show."""
    x0, y0, x1, y1 = box
    OVER, GAP = (30 if a.snap else 12), 6   # snap: a letter at a gap-less join shows on both slices
    seg = max(60, int(VIEW_MAX / a.scale) - OVER)
    # equal-width slices: a short last slice leaves blank canvas that costs as much as ink
    n = max(1, -(-(x1 - x0) // seg))
    seg = -(-(x1 - x0) // n)
    cuts = [x0 + seg * k for k in range(1, n)]
    if a.snap:
        # greedy: each slice as wide as still fits >=scale, cut at a gap between words
        prof = _ink_profile(im, x0, x1, y0, y1)
        smax = int(VIEW_MAX / a.scale) - 2 * OVER
        cuts, x = [], x0
        while x1 - x > smax:
            g = _best_gap(prof, x - x0 + int(smax * 0.5), x - x0 + smax, x0)
            x = g if g is not None else x + smax
            cuts.append(x)
    edges = [x0] + cuts + [x1]
    segs = []
    for xa, xb in zip(edges, edges[1:]):
        c = im.crop((max(xa - OVER, 0), y0, min(xb + (OVER if a.snap else 0), x1), min(y1, im.height)))
        c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
        if a.contrast:
            c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
        segs.append(c)
    W = max(s.width for s in segs)
    H = sum(s.height for s in segs) + GAP * (len(segs) - 1)
    shown = a.scale * min(1.0, VIEW_MAX / max(W, H))
    if shown < reading.MIN_ZOOM:
        return shown
    canvas = Image.new("RGB", (W, H), "white")
    yy = 0
    for s in segs:
        canvas.paste(s, (0, yy)); yy += s.height + GAP
    canvas.save(os.path.join(a.outdir, out + ".jpg"), quality=92)
    with open(ledger(a.j, a.s), "a", encoding="utf-8") as f:
        f.write("- %s CROP %s src=%s box=%d,%d,%d,%d shown=%.2fx\n"
                % (now(), out, os.path.basename(src), x0, y0, x1, y1, shown))
    print("%s.jpg  box=%d,%d,%d,%d  shown %.2fx  (%d slices)" % (out, x0, y0, x1, y1, shown, len(segs)))
    return None


def cmd_span(a):
    """One escalation crop over a RUN of words, instead of one crop per word.

    A line is ~1700 px wide; at >=8x only a few hundred px fit the viewer, so the old
    habit of cutting each owed token separately meant dozens of images and dozens of
    calls per frame.  A span cuts the stretch of line that holds several owed words and
    stacks its slices into ONE image, which a single read5 --tokens "A;B;C" then clears.

    --snap: the box edges and every slice boundary move onto gaps
    between words, so no word is ever cut in half; a snapped box too wide for >=8x is
    split at the gap nearest its middle into NAME_a, NAME_b (and so on).
    """
    src = kit.intake_path(a.src)
    im = Image.open(src)
    box = tuple(a.box)
    if a.snap:
        box = _snap(im, box)
        if box != tuple(a.box):
            print("snapped box %s -> %d,%d,%d,%d" % ((",".join(map(str, a.box)),) + tuple(box)))
    todo = [(box, a.out)]
    while todo:
        b, out = todo.pop(0)
        shown = _render(im, a, b, out, src)
        if shown is None:
            continue
        if not a.snap or b[2] - b[0] < 200:
            sys.exit("REFUSED: %s would show at %.2fx (< %.1fx). Narrow the box - a span "
                     "should cover a run of words, not a whole line."
                     % (out, shown, reading.MIN_ZOOM))
        x0, y0, x1, y1 = b
        prof = _ink_profile(im, x0, x1, y0, y1)
        q = (x1 - x0) // 4
        mid = _best_gap(prof, q, 3 * q, x0) or (x0 + x1) // 2
        todo[:0] = [((x0, y0, mid, y1), out + "_a"), ((mid, y0, x1, y1), out + "_b")]
        print("split %s at x=%d (too wide for >=%.0fx)" % (out, mid, reading.MIN_ZOOM))


def _batch_rows(path, n):
    rows = []
    for ln in open(path, encoding="utf-8").read().splitlines():
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        parts = ln.split("\t")
        if len(parts) != n:
            sys.exit("REFUSED: %s: expected %d tab-separated fields, got %d:\n  %s"
                     % (os.path.basename(path), n, len(parts), ln[:120]))
        rows.append([x.strip() for x in parts])
    return rows


def cmd_readmany(a):
    """read, for many lines at once.  TSV: crop <TAB> what <TAB> reading"""
    p = ledger(a.j, a.s)
    rows = _batch_rows(a.file, 3)
    out, owed = [], []
    for crop, what, rd in rows:
        if _shown(p, crop) < _min_for(p, crop):
            sys.exit("REFUSED: no crop '%s' at >= %.1fx" % (crop, _min_for(p, crop)))
        verbatim = rd.split("||", 1)[0].strip()
        if len(verbatim) < 6:
            sys.exit("REFUSED: %s - the reading must BEGIN with the verbatim "
                     "transcription; commentary goes after '||'." % crop)
        low = verbatim.lower()
        for v in VERDICT:
            if v in low:
                sys.exit("REFUSED: %s - '%s' is a verdict, not a reading." % (crop, v))
        out.append("- %s READ [%s] %s :: %s\n" % (now(), crop, what, rd))
        owed += reading.needs_zoom(verbatim, a.j)
        if _min_for(p, crop) == reading.MIN_OVERVIEW and len(verbatim.split()) > 25:
            print("WARNING: %s has %d words before '||'. In particulars mode only the "
                  "particulars go there, and every word there is owed at >=%.0fx; the rest "
                  "of the line goes after '||'. To redo: zoom_crop.py supersede --kind read "
                  "--crop %s --reason ..., then log the line again."
                  % (crop, len(verbatim.split()), reading.MIN_ZOOM, crop))
    with open(p, "a", encoding="utf-8") as f:
        f.writelines(out)
    print("recorded %d readings" % len(out))
    seen, uniq = set(), []
    for t in owed:
        if t.lower() not in seen:
            seen.add(t.lower()); uniq.append(t)
    if uniq:
        print("OWED at >=%.1fx: %s" % (reading.MIN_ZOOM, "; ".join(uniq)))


def cmd_read5many(a):
    """read5, for many spans at once.  TSV: crop <TAB> class <TAB> tokens <TAB> reading"""
    p = ledger(a.j, a.s)
    rows = _batch_rows(a.file, 4)
    out, commons = [], []
    for crop, cls, toks, rd in rows:
        if cls not in ("common", "name", "place", "number", "date", "other", "signature"):
            sys.exit("REFUSED: %s - unknown class '%s'" % (crop, cls))
        sh = _shown(p, crop)
        if sh < reading.MIN_ZOOM:
            sys.exit("REFUSED: crop '%s' shows at %.2fx; needs >= %.1fx."
                     % (crop, sh, reading.MIN_ZOOM))
        tl = [x for x in toks.split(";") if x.strip()]
        if not tl:
            sys.exit("REFUSED: %s - no tokens" % crop)
        if cls == "common":
            bad = [x for x in tl if any(ch.isdigit() for ch in x)]
            if bad:
                sys.exit("REFUSED: %s contains digits; never a 'common' word."
                         % ", ".join(bad))
            commons += [(x, crop) for x in tl]
        out.append("- %s READ5 [%s] class=%s tokens=%s :: %s\n"
                   % (now(), crop, cls, toks, rd))
    with open(p, "a", encoding="utf-8") as f:
        f.writelines(out)
    if commons:
        with open(reading.glossary_path(a.j), "a", encoding="utf-8") as f:
            for x, crop in commons:
                f.write("- %s COMMON %s j=%s s=%s crop=%s\n" % (now(), x, a.j, a.s, crop))
    print("recorded %d escalations" % len(out))


MONTHS = ("stycznia lutego marca kwietnia maja czerwca lipca sierpnia wrzesnia "
          "pazdziernika listopada grudnia january february march april may june july "
          "august september october november december bris xbris").split()


def cmd_declare(a):
    """Declare an ORDINARY word read with full confidence at the 5x sweep.

    R-1 requires >= MIN_ZOOM for every date, number, personal name and place name, and
    for anything not trusted 100%.  It does NOT require one for ordinary vocabulary that
    was read cleanly - and demanding it for every word on the page is what made a single
    frame cost a hundred images.  This records that judgement in the ledger, so a word is
    never silently skipped: it is skipped ON THE RECORD, with the reading that justifies
    it, and the reader's name on it.

    Frame-scoped, never unit-wide: it states confidence in one reading, not knowledge of
    a letterform.
    """
    p = ledger(a.j, a.s)
    sh = _shown(p, a.crop)
    if sh < reading.MIN_SWEEP:
        sys.exit("REFUSED: crop '%s' shows at %.2fx; a declaration still needs the %.1fx "
                 "sweep it was read from." % (a.crop, sh, reading.MIN_SWEEP))
    toks = [x.strip() for x in a.tokens.split(";") if x.strip()]
    if not toks:
        sys.exit("REFUSED: --tokens must name the tokens this declaration covers.")
    bad = [x for x in toks if any(ch.isdigit() for ch in x)]
    if bad:
        sys.exit("REFUSED: %s contains digits. A number always needs >= %.1fx."
                 % (", ".join(bad), reading.MIN_ZOOM))
    mon = [x for x in toks if x.lower().strip(".,") in MONTHS]
    if mon:
        sys.exit("REFUSED: %s is a month - part of a date, which always needs >= %.1fx."
                 % (", ".join(mon), reading.MIN_ZOOM))
    if len(a.reading.split()) < 4:
        sys.exit("REFUSED: give the reading that justifies the declaration, not a verdict.")
    with open(p, "a", encoding="utf-8") as f:
        f.write("- %s DECL5 [%s] tokens=%s :: %s\n" % (now(), a.crop, ";".join(toks), a.reading))
    print("declared read at 5x (ordinary vocabulary):", "; ".join(toks))
    print("  NOT for names, places, numbers or dates - those still owe >= %.1fx."
          % reading.MIN_ZOOM)


def cmd_declaremany(a):
    rows = _batch_rows(a.file, 3)
    for crop, tokens, rdg in rows:
        ns = argparse.Namespace(j=a.j, s=a.s, crop=crop, tokens=tokens, reading=rdg)
        cmd_declare(ns)


def cmd_supersede(a):
    """Retire every READ of one crop logged before now, so a malformed or withdrawn
    reading stops being counted.

    The ledger is append-only, so a correction is an append; but coverage UNIONS every
    reading of a crop, which means commentary accidentally written before the '||'
    separator is tokenised and can never be cleared by re-reading.  This line draws a
    terminator under that crop's prior readings.  It does NOT delete them - they stay in
    the ledger, and the reason stays with them.
    """
    p = ledger(a.j, a.s)
    d = reading.parse(a.j, a.s)
    kind = getattr(a, "kind", "read")
    if kind == "read5":
        # An escalation can be wrong too. Until this existed only a READ could be
        # retired, so a READ5 recording the wrong letterforms went on clearing its
        # tokens for ever - the same hole the read= line was added to close.
        prior = [r for r in d["read5"] if r["crop"] == a.crop]
        cut = max(reading.CUTOFF, d["super_read5"].get(a.crop, ""))
    else:
        prior = d["reads"].get(a.crop, [])
        cut = max(reading.CUTOFF, d["super_reads"].get(a.crop, ""))
    if not prior:
        sys.exit("REFUSED: no %s of crop '%s' in %s - nothing to supersede."
                 % (kind.upper(), a.crop, os.path.basename(p)))
    live = [r for r in prior if r["ts"] >= cut]
    if not live:
        sys.exit("REFUSED: every %s of crop '%s' is already superseded."
                 % (kind.upper(), a.crop))
    reason = a.reason.strip()
    if len(reason.split()) < 8:
        sys.exit("REFUSED: give a real reason - say WHAT was wrong with the reading "
                 "being retired, in a sentence. A superseded reading is a correction on "
                 "the record, not a deletion.")
    key = "read5" if kind == "read5" else "read"
    with open(p, "a", encoding="utf-8") as f:
        f.write("- %s SUPERSEDE %s=%s :: %s" % (now(), key, a.crop, reason) + chr(10))
    print("superseded %d %s(s) of %s; record it again to put the tokens back in scope"
          % (len(live), kind.upper(), a.crop))
    for r in live:
        print("  retired %s :: %s" % (r["when"], (r.get("reading") or r.get("body", ""))[:90]))


def cmd_show(a):
    p = ledger(a.j, a.s)
    print(open(p, encoding="utf-8").read() if os.path.exists(p) else "(no ledger)")


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
for name in ("crop", "span", "read", "read5", "readmany", "read5many",
             "declare", "declaremany", "supersede", "show"):
    s = sub.add_parser(name)
    s.add_argument("--unit", "--j", dest="j", required=True); s.add_argument("--frame", "--s", dest="s", required=True)
sp = sub.choices["span"]
sp.add_argument("--src", required=True); sp.add_argument("--box", type=int, nargs=4, required=True)
sp.add_argument("--out", required=True); sp.add_argument("--scale", type=float, default=9.0)
sp.add_argument("--contrast", action="store_true"); sp.add_argument("--outdir", default=None)
sp.add_argument("--snap", action="store_true", help="widen the box to whole words (blank gaps) and pad 12 px above/below")
sub.choices["readmany"].add_argument("--file", required=True,
                                     help="TSV: crop <TAB> what <TAB> reading")
sub.choices["read5many"].add_argument("--file", required=True,
                                      help="TSV: crop <TAB> class <TAB> tokens <TAB> reading")
c = sub.choices["crop"]
c.add_argument("--src", required=True); c.add_argument("--box", type=int, nargs=4, required=True)
c.add_argument("--out", required=True); c.add_argument("--scale", type=float, default=3.5)
c.add_argument("--seg", type=int, default=560); c.add_argument("--stack", type=int, default=2)
c.add_argument("--contrast", action="store_true"); c.add_argument("--outdir", default=None)
r = sub.choices["read"]
r.add_argument("--crop", required=True); r.add_argument("--what", required=True); r.add_argument("--reading", required=True)
r5 = sub.choices["read5"]
r5.add_argument("--crop", required=True); r5.add_argument("--tokens", required=True)
r5.add_argument("--reading", required=True)
r5.add_argument("--class", dest="cls", required=True,
                choices=["common", "name", "place", "number", "date", "other", "signature"],
                help="only 'common' accrues a glossary exemption; names/places/numbers never do")
d1 = sub.choices["declare"]
d1.add_argument("--crop", required=True); d1.add_argument("--tokens", required=True)
d1.add_argument("--reading", required=True)
sub.choices["declaremany"].add_argument("--file", required=True,
                                        help="TSV: crop <TAB> tokens <TAB> reading")
sub.choices["supersede"].add_argument(
    "--kind", choices=("read", "read5"), default="read",
    help="retire a line READING (the default) or an ESCALATION of that crop")
sv = sub.choices["supersede"]
sv.add_argument("--crop", required=True)
sv.add_argument("--reason", required=True,
                help="what was wrong with the reading being retired - a sentence, not a word")
a = ap.parse_args()
if getattr(a, "outdir", None) is None and hasattr(a, "outdir"):
    a.outdir = reading.crop_dir()
{"crop": cmd_crop, "span": cmd_span, "read": cmd_read, "read5": cmd_read5,
 "readmany": cmd_readmany, "read5many": cmd_read5many,
 "declare": cmd_declare, "declaremany": cmd_declaremany,
 "supersede": cmd_supersede, "show": cmd_show}[a.cmd](a)
