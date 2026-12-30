# -*- coding: utf-8 -*-
"""vital_conflicts.py - vital dates that cannot, or almost cannot, be true together.

Compares each profile's dates with its own and its parents' and siblings'. Edits no
profile. A flag says two entries disagree; it does not say which one is wrong - it may be
a typo, a wrong parent link, or a real oddity. The scan decides (N-1, P-5).

  python scripts/vital_conflicts.py                     counts + rows not yet in the queue
  python scripts/vital_conflicts.py --profile <id> [...]   one or more people
  python scripts/vital_conflicts.py --queue             append new rows to the review queue

Grades:  A  cannot both be true as dated
         B  possible but very unlikely
         C  conflicts only because a date marked approximate is taken at face value
"""
import argparse, collections, datetime as dt, glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import people_graph as pg, kit

YEAR = 365.25
QDIR = kit.QUEUES
QNAME = "impossible-dates.md"
ORDER = {"A": 0, "B": 1, "C": 2}
WHAT = {
    "died-before-born": "died before being born",
    "born-after-mother-died": "born after the mother died",
    "born-after-father-died": "born more than 10 months after the father died",
    "parent-too-young": "parent too young at the birth",
    "mother-too-old": "mother too old at the birth",
    "father-too-old": "father too old at the birth",
    "long-life": "lived past 105",
    "siblings-too-close": "same mother, births too close together",
    "married-after-death": "married after dying",
    "married-too-young": "married too young",
    "parent-sex": "sex does not fit the parent role",
    "own-ancestor": "is their own ancestor",
}


def g(hard, *dates):
    return "C" if any(d.est for d in dates) else ("A" if hard else "B")


def find(P):
    out = []

    def add(code, grade, who, other, detail):
        out.append((grade, code, who, other, detail))

    for t, p in P.items():
        b, d, m = p.born, p.died, p.married
        if b and d:
            if d.hi < b.lo:
                add("died-before-born", g(True, b, d), t, "", "born %s, died %s" % (b.raw, d.raw))
            elif d.lo - b.hi > 105 * YEAR:
                add("long-life", g(False, b, d), t, "", "born %s, died %s" % (b.raw, d.raw))
        if m and d and m.lo > d.hi:
            add("married-after-death", g(True, m, d), t, "", "died %s, married %s" % (d.raw, m.raw))
        if m and b and m.hi - b.lo < 13 * YEAR:
            add("married-too-young", g(m.hi - b.lo < 9 * YEAR, m, b), t, "",
                "born %s, married %s" % (b.raw, m.raw))
        for role, name, sex in (("father", p.father, "F"), ("mother", p.mother, "M")):
            q = P.get(name)
            if not q:
                continue
            if q.sex == sex:
                add("parent-sex", "A", t, name, "listed as %s, sex %s" % (role, q.sex))
            if not b:
                continue
            if q.died and b.lo > q.died.hi + (305 if role == "father" else 0):
                add("born-after-%s-died" % role, g(True, b, q.died), t, name,
                    "born %s; %s died %s" % (b.raw, role, q.died.raw))
            if q.born:
                age_hi, age_lo = (b.hi - q.born.lo) / YEAR, (b.lo - q.born.hi) / YEAR
                say = "born %s; %s born %s" % (b.raw, role, q.born.raw)
                if age_hi < 14:
                    add("parent-too-young", g(age_hi < 11, b, q.born), t, name, say)
                elif age_lo > (50 if role == "mother" else 75):
                    add("%s-too-old" % role, g(role == "mother" and age_lo > 58, b, q.born), t, name, say)
    kids = collections.defaultdict(list)
    for t, p in P.items():
        if p.mother in P and p.born and p.born.day:
            kids[p.mother].append((p.born.lo, t))
    for mo, ks in kids.items():
        ks.sort()
        for (a, x), (c, y) in zip(ks, ks[1:]):
            if 2 < c - a < 200:
                add("siblings-too-close", "A", y, x, "born %s; sibling born %s (%d days)"
                    % (P[y].born.raw, P[x].born.raw, c - a))
    done = set()                                   # cycles: iterative walk, each node once
    for t in P:
        path, st = {}, [(t, 0)]
        while st:
            n, i = st.pop()
            if i == 0:
                if n in done:
                    continue
                path[n] = 1
            ps = [x for x in (P[n].father, P[n].mother) if x in P]
            if i < len(ps):
                st.append((n, i + 1))
                if ps[i] in path:
                    add("own-ancestor", "A", n, ps[i], "parent links form a loop")
                elif ps[i] not in done:
                    st.append((ps[i], 0))
            else:
                path.pop(n, None)
                done.add(n)
    # Rows about the same parent sit together: one wrong death date raises several.
    return sorted(set(out), key=lambda r: (ORDER[r[0]], r[1], r[3], r[2]))


def key(r):
    return (r[1], r[2], r[3])


def queue_files():
    return [f for d in (QDIR, os.path.join(QDIR, "done")) for f in glob.glob(os.path.join(d, "*.md"))
            if os.path.basename(f).startswith(QNAME[:-3])]


def queued():
    """Every row ever queued. The key is hidden in the row, so marks and notes are free text."""
    ks = set()
    for f in queue_files():
        with open(f, encoding="utf-8") as fh:
            ks |= {tuple(m.split("~~")) for m in re.findall(r"<!--vc (.*?)-->", fh.read())}
    return ks


def row(r):
    grade, code, who, other, detail = r
    return "| ⬜ | %s | %s | %s | %s | %s <!--vc %s--> |" % (
        grade, who, other, WHAT[code], detail, "~~".join(key(r)))


HEAD = """---
type: queue
date: %(d)s
tags: [queue, vitals]
---

# Impossible dates - review queue

Vital dates that disagree with the person's own dates or with a parent's or sibling's. **Nothing on a profile has been changed.** A row does not say which entry is wrong: check both people, and any record they cite, before correcting anything. Neighbouring rows about the same parent often share one cause.

**Grade:** A = cannot both be true as dated · B = possible but very unlikely · C = only an approximate date conflicts.

**Marks:** ✅ corrected (say where) · ❌ genuine, leave as is (say why) · ⬜ not reviewed.

Rows are added by `python scripts/vital_conflicts.py --queue`, which only appends and never repeats a row already listed. Leave the hidden key at the end of each row in place.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", nargs="+")
    ap.add_argument("--queue", action="store_true")
    ap.add_argument("--all", action="store_true", help="also print rows already queued")
    a = ap.parse_args()
    P = pg.load()
    rows = find(P)
    if a.profile:
        miss = [t for t in a.profile if t not in P]
        if miss:
            sys.exit("no such profile: " + "; ".join(miss))
        rows = [r for r in rows if {r[2], r[3]} & set(a.profile)]
        for r in rows:
            print("%s  %s | %s | %s | %s" % (r[0], r[2], r[3], WHAT[r[1]], r[4]))
        print("%d conflict(s)" % len(rows))
        return
    c = collections.Counter(r[0] for r in rows)
    old = queued()
    new = [r for r in rows if key(r) not in old]
    print("%d profiles; %d conflicts (A %d, B %d, C %d); %d not yet queued"
          % (len(P), len(rows), c["A"], c["B"], c["C"], len(new)))
    if a.queue:
        if not new:
            return
        today = dt.date.today().isoformat()
        path = os.path.join(QDIR, QNAME)
        os.makedirs(QDIR, exist_ok=True)
        fresh = not os.path.exists(path)
        with open(path, "a", encoding="utf-8", newline="\n") as fh:
            if fresh:
                fh.write(HEAD % {"d": today})
            fh.write("\n## Added %s - %d rows\n\n| Mark | Grade | Person | Other person | Conflict | Dates |\n"
                     "|---|---|---|---|---|---|\n" % (today, len(new)))
            fh.write("\n".join(map(row, new)) + "\n")
        print("appended %d rows to log/queues/%s" % (len(new), QNAME))
    else:
        for r in (rows if a.all else new)[:40]:
            print("%s  %s | %s | %s | %s" % (r[0], r[2], r[3], WHAT[r[1]], r[4]))
        if len(rows if a.all else new) > 40:
            print("... first 40 shown")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
