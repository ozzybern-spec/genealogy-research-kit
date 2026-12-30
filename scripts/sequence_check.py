# -*- coding: utf-8 -*-
"""sequence_check.py - does an act's number and date fit between its neighbours? (R-6)

Registers are written in order, so a misread month or number usually shows as a break.
Give the entries in page order, as already READ from the image. The date is the one the act
was drawn up or entered, never the birth/death/marriage it reports. Gregorian or Julian,
but the same one throughout. Use "?" for a part that would not settle.

  python scripts/sequence_check.py "17=1820-02-20" "18=1820-10-22" "19=1820-02-23"

A break is a prompt to crop those words again at >=8x, never a correction: late entries and
clerks' own slips are real. The order never supplies a reading.
Exit code 1 when anything breaks order.
"""
import datetime as dt, re, sys


def parse(a):
    m = re.fullmatch(r"\s*(\d+|\?)\s*=\s*(?:(\d{4})-(\d\d?)-(\d\d?)|\?)\s*", a)
    if not m:
        sys.exit('cannot read %r - write it as number=YYYY-MM-DD, "?" for an unsettled part' % a)
    n, y, mo, d = m.groups()
    try:
        return a.strip(), None if n == "?" else int(n), dt.date(int(y), int(mo), int(d)) if y else None
    except ValueError:
        return a.strip(), None if n == "?" else int(n), "impossible"


def check(rows):
    out = ["%s: no such calendar date" % r[0] for r in rows if r[2] == "impossible"]
    for col, what in ((1, "number"), (2, "date")):
        v = [(r[0], r[col]) for r in rows if r[col] not in (None, "impossible")]
        for i, (a, b) in enumerate(zip(v, v[1:])):
            if b[1] < a[1] or (col == 1 and b[1] == a[1]):
                # the odd one out is the entry whose removal restores the order
                odd = [x[0] for j, x in ((i, a), (i + 1, b))
                       if all(p[1] <= q[1] for p, q in zip(v[:j] + v[j + 1:], (v[:j] + v[j + 1:])[1:]))]
                out.append("%s out of order: %s then %s - crop again: %s"
                           % (what, a[0], b[0], ", ".join(odd) if len(odd) == 1 else "both"))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    bad = check([parse(a) for a in sys.argv[1:]])
    print("\n".join(bad) if bad else "in order")
    sys.exit(bool(bad))
