# -*- coding: utf-8 -*-
"""gloss_seed.py - declare the register's formulary words 'common' from readings already made.

R-1 exempts a word from the >=8x escalation once it has been confirmed GLOSS_MIN times
in the same clerk's hand.  Every act in a register repeats the same formulary words, and
without this script each of them cost a separate crop and a separate call on every frame.

The script does NOT invent confirmations.  It counts how often a word has actually been
transcribed in a >=5x line READ in this unit, and refuses any word
that has not reached GLOSS_MIN.  The reader still supplies the list, so a personal or place
name can never be swept in by accident - and --list shows what is eligible.

  python scripts/gloss_seed.py --unit REEL-12 --list
  python scripts/gloss_seed.py --unit REEL-12 --words Kontrakt Dnia Roku Miasta --apply
"""
import argparse, datetime, io, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reading


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", "--j", dest="j", required=True)
    ap.add_argument("--words", nargs="*", default=[])
    ap.add_argument("--list", action="store_true",
                    help="show every word already transcribed >= GLOSS_MIN times")
    ap.add_argument("--apply", action="store_true", help="write; otherwise dry run")
    a = ap.parse_args()

    cnt, sample = reading.word_counts(a.j)
    gloss = reading.load_glossary(a.j)

    if a.list or not a.words:
        rows = [(n, sample[k]) for k, n in cnt.items() if n >= reading.GLOSS_MIN]
        rows.sort(reverse=True)
        print("words transcribed >= %d times at >=%.0fx in unit %s "
              "(candidates - YOU decide which are formulary, not names):"
              % (reading.GLOSS_MIN, reading.MIN_SWEEP, a.j))
        for n, w in rows:
            mark = "  already exempt" if gloss.get(w.lower(), 0) >= reading.GLOSS_MIN else ""
            print("  %3d  %s%s" % (n, w, mark))
        if not a.words:
            return

    ok, short = [], []
    for w in a.words:
        n = cnt.get(w.lower(), 0)
        (ok if n >= reading.GLOSS_MIN else short).append((w, n))
    for w, n in short:
        print("REFUSED %-18s only %d confirmed reading(s) - needs %d"
              % (w, n, reading.GLOSS_MIN))
    if not ok:
        sys.exit(1 if short else 0)

    ts = datetime.datetime.now().isoformat(timespec="seconds")
    if a.apply:
        with io.open(reading.glossary_path(a.j), "a", encoding="utf-8") as f:
            for w, n in ok:
                have = gloss.get(w.lower(), 0)
                for _ in range(max(0, reading.GLOSS_MIN - have)):
                    f.write(u"- %s COMMON %s j=%s s=seed crop=seed "
                            u"(%d confirmed line readings at >=%.0fx)\n"
                            % (ts, w, a.j, n, reading.MIN_SWEEP))
        print("wrote %d word(s) to the unit glossary" % len(ok))
    else:
        print("would exempt (dry run, pass --apply): %s"
              % ", ".join("%s (%d)" % (w, n) for w, n in ok))


if __name__ == "__main__":
    main()
