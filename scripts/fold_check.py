# -*- coding: utf-8 -*-
"""fold_check.py - a scan read in full is not the same as its findings reaching a profile.

For each COMPLETE scan cited in people/, takes the names, places and figures that only that
scan settled and looks for them on the profiles citing it. If none is there, the reading was
probably never written up. Reports only: a scan can rightly add nothing new.

  python scripts/fold_check.py
"""
import glob, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, reading


def tokens(unit, frame):
    d, out = reading.parse(unit, frame), set()
    for r in d["read5"]:
        if d["crops"].get(r["crop"], 0) >= reading.MIN_ZOOM:
            for t in r["tokens"]:
                t = t.strip("*_-=.,;:()[]")
                if len(t) >= (2 if any(c.isdigit() for c in t) else 6):
                    out.add(t)
    return out


def missing(since=0):
    """[(unit, frame, number of findings, profiles)] for frames whose ledger or citing profile changed."""
    cites = {}
    for p in glob.glob(os.path.join(kit.PEOPLE, "**", "*.md"), recursive=True):
        with io.open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
        words = re.sub(r"\]\([^)]*\)", "]", kit.SCAN.sub("", text))      # an id or address is not a finding
        for c in set(kit.SCAN.findall(text)):
            cites.setdefault(c, []).append((os.path.basename(p)[:-3], words, os.path.getmtime(p)))
    out = []
    for (u, s), who in sorted(cites.items()):
        led = reading.ledger_path(u, s)
        if not os.path.exists(led) or max([os.path.getmtime(led)] + [w[2] for w in who]) <= since:
            continue
        if not reading.coverage(u, s)[0]:
            continue
        own = tokens(u, s)
        for p in reading.unit_ledgers(u):
            if reading.frame_of(p) != s:
                own -= tokens(u, reading.frame_of(p))
        if len(own) >= 3 and not any(t in w[1] for t in own for w in who):
            out.append((u, s, len(own), [w[0] for w in who]))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = missing()
    for u, s, n, who in rows:
        print("%s/%s is read in full, but none of its %d findings is on: %s" % (u, s, n, ", ".join(who)))
    print("%d scan(s) to check" % len(rows))
