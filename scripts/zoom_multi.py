# -*- coding: utf-8 -*-
"""zoom_multi.py — one >=8x escalation image carrying SEVERAL owed words.

The R-1 escalation is a tight crop of the word itself at >= MIN_ZOOM.  Cutting one
image per word is correct but wasteful: a line's four owed tokens become four reads.
This stacks them into ONE image, each still rendered at >= MIN_ZOOM, and registers a
single CROP id in the ledger so `zoom_crop.py read5` can cover them together.

  python scripts/zoom_multi.py --unit REEL-12 --frame 41 --src scan41.jpg \
      --out z21 \
      --box 900 2020 1120 2070 --box 1300 2020 1520 2070

The run is REFUSED if the stack would show any sub-crop below MIN_ZOOM — the point is
the magnification, and a composite that quietly shrinks it would be worse than four
separate images.  Keep to about four words per image at normal line heights.
"""
import sys, os, io, argparse, datetime
import kit
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading

DL = kit.intake_dir()
VIEW_MAX = 2000
GAP = 14


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True)
    ap.add_argument("--frame", "--s", dest="s", required=True)
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--outdir", default=reading.crop_dir())
    ap.add_argument("--box", type=int, nargs=4, action="append", required=True,
                    help="x0 y0 x1 y1 of ONE word; repeat for each word in the stack")
    ap.add_argument("--scale", type=float, default=11.0)
    ap.add_argument("--contrast", action="store_true")
    a = ap.parse_args()

    path = kit.intake_path(a.src)
    im = Image.open(path)

    parts = []
    for (x0, y0, x1, y1) in a.box:
        c = im.crop((x0, y0, x1, y1))
        c = c.resize((int(c.width * a.scale), int(c.height * a.scale)), Image.LANCZOS)
        if a.contrast:
            c = ImageOps.autocontrast(c.convert("L")).convert("RGB")
        parts.append(c)

    W = max(p.width for p in parts)
    H = sum(p.height for p in parts) + GAP * (len(parts) - 1)
    shown = a.scale * min(1.0, float(VIEW_MAX) / max(W, H))
    if shown < reading.MIN_ZOOM:
        sys.exit("REFUSED: the stack would show at %.2fx (< %.1fx). Put fewer words in "
                 "the image, or narrow the boxes." % (shown, reading.MIN_ZOOM))

    canvas = Image.new("RGB", (W, H), "white")
    y = 0
    for p in parts:
        canvas.paste(p, (0, y))
        y += p.height + GAP
    name = a.out
    canvas.save(os.path.join(a.outdir, name + ".jpg"), quality=92)

    ts = datetime.datetime.now().isoformat(timespec="seconds")
    xs = [b[0] for b in a.box] + [b[2] for b in a.box]
    ys = [b[1] for b in a.box] + [b[3] for b in a.box]
    with io.open(reading.ledger_path(a.j, a.s), "a", encoding="utf-8") as f:
        f.write(u"- %s CROP %s src=%s box=%d,%d,%d,%d shown=%.2fx words=%d\n"
                % (ts, name, os.path.basename(path),
                   min(xs), min(ys), max(xs), max(ys), shown, len(parts)))
    print("%s.jpg  %d words  shown %.2fx" % (name, len(parts), shown))


main()
