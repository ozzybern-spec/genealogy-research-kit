# -*- coding: utf-8 -*-
"""coverage.py - has a scan been read in full? (R-1)

  python scripts/coverage.py --unit REEL-12 --frame 41
  python scripts/coverage.py --profile jan-kowalski-1820      every scan that profile cites
  python scripts/coverage.py --all                            every scan cited in people/
"""
import argparse, glob, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, reading


def some(xs, n=8):
    return ", ".join(xs[:n]) + ("..." if len(xs) > n else "")


def why_not(unit, frame):
    """Empty when the frame is COMPLETE, otherwise what is missing."""
    ok, rep = reading.coverage(unit, frame)
    if ok:
        return ""
    if not rep["exists"]:
        return "never read (no ledger)"
    if rep["legacy"]:
        return "never swept (no overview in its ledger)"
    bits = []
    if rep["unread_lines"]:
        bits.append("%d line(s) unread: %s" % (len(rep["unread_lines"]), some(rep["unread_lines"])))
    if rep["missing_zoom"]:
        bits.append("%d word(s) still need >=%.0fx: %s"
                    % (len(rep["missing_zoom"]), reading.MIN_ZOOM, some(rep["missing_zoom"])))
    return "; ".join(bits)


def show(unit, frame):
    w = why_not(unit, frame)
    print("  %s/%s  %s" % (unit, frame, "INCOMPLETE - " + w if w else "COMPLETE"))
    return not w


def cited(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return sorted(set(kit.SCAN.findall(f.read())))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--unit", "--j"); ap.add_argument("--frame", "--s")
    ap.add_argument("--profile"); ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.unit and a.frame:
        return 0 if show(a.unit, a.frame) else 1
    files = glob.glob(os.path.join(kit.PEOPLE, "**", "*.md"), recursive=True)
    if a.profile:
        files = [f for f in files if os.path.basename(f) == a.profile + ".md"]
        if not files:
            sys.exit("no profile %r" % a.profile)
    elif not a.all:
        ap.error("give --unit and --frame, --profile, or --all")
    frames = sorted({c for f in files for c in cited(f)})
    done = sum([show(*c) for c in frames])
    print("%d of %d cited scans complete" % (done, len(frames)))
    return 0 if done == len(frames) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
