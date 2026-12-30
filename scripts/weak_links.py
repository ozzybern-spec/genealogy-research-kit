# -*- coding: utf-8 -*-
"""weak_links.py - where would one record do the most good?

Ranks the parent-child links in the home person's direct lines by how many blood relatives
would drop off the tree if that one link were wrong, and shows those where no cited source
is seen to tie the two people together. It matches text; it does not read records. Use it to
choose what to research next, never as a claim that a relative is doubtful.

  python scripts/weak_links.py [--home <id>] [--top 25]
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, people_graph as pg

CITED = re.compile(r"\[scan |\[translation |\]\(https?://|^\[\^[^\]]+\]:")


def sources(p):
    text = "\n".join(pg.section(p.body, s) for s in ("Narrative", "Research", "Evidence"))
    return [l for l in text.splitlines() if CITED.search(l)]


def names(line, who):
    given = pg.fold(who.name).split()[:1]
    return who.id in line or bool(given and len(given[0]) > 2 and re.search(r"\b%s\b" % re.escape(given[0]), pg.fold(line)))


def support(c, q):
    a, b = sources(c), sources(q)
    if any(names(l, q) for l in a) or any(names(l, c) for l in b):
        return "tied"
    if set(kit.SCAN.findall("\n".join(a))) & set(kit.SCAN.findall("\n".join(b))):
        return "tied"
    return "no source on either" if not a and not b else "source on one only" if not a or not b else "sources, none naming the other"


def reach(P, kids, home, cut=None):
    up, st = {home}, [home]
    while st:
        x = st.pop()
        for y in (P[x].father, P[x].mother):
            if y in P and (x, y) != cut and y not in up:
                up.add(y); st.append(y)
    seen, st = set(up), list(up)
    while st:
        x = st.pop()
        for y in kids.get(x, ()):
            if (y, x) != cut and y not in seen:
                seen.add(y); st.append(y)
    return up, seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=kit.config()["home_person"]); ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    P = pg.load()
    if a.home not in P:
        sys.exit("set home_person in kit.config.json, or pass --home with a profile id")
    kids = {}
    for i, p in P.items():
        for x in (p.father, p.mother):
            if x:
                kids.setdefault(x, []).append(i)
    up, everyone = reach(P, kids, a.home)
    rows, tied = [], 0
    for c in up:
        for q in (P[c].father, P[c].mother):
            if q in up:
                s = support(P[c], P[q])
                if s == "tied":
                    tied += 1
                else:
                    rows.append((len(everyone) - len(reach(P, kids, a.home, (c, q))[1]), c, q, s))
    print("%d direct links; %d tied by a cited source, %d not" % (tied + len(rows), tied, len(rows)))
    for n, c, q, s in sorted(rows, key=lambda r: (-r[0], r[1]))[:a.top]:
        print("%5d relatives rest on  %s -> %s  (%s)" % (n, c, q, s))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
