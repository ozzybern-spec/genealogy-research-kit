# -*- coding: utf-8 -*-
"""people_graph.py - read-only view of the profiles in people/: vitals, kin, prose sections.

  python scripts/people_graph.py <id>      parents, siblings, spouses and children of one person
  python scripts/people_graph.py --find NAME

A person's id is the profile's file name without .md. Children and siblings are never
written down: they follow from each child's own father/mother, so they cannot drift.
Dates: 1850-03-04, 1850-03, 1850, ~1850, bef 1850, aft 1850. Each becomes an interval of days.
"""
import calendar, datetime as dt, glob, io, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

LOW, HIGH = 1, dt.date(2200, 1, 1).toordinal()
_ONE = re.compile(r"(?<!\d)(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?(?!\d)")


class Date:
    def __init__(self, raw):
        self.raw, spans = raw, []
        for y, m, d in (x.groups() for x in _ONE.finditer(raw)):
            y = int(y)
            try:
                a = dt.date(y, int(m or 1), int(d or 1))
                b = a if d else dt.date(y, int(m or 12), calendar.monthrange(y, int(m or 12))[1])
                spans.append((a.toordinal(), b.toordinal()))
            except ValueError:
                pass
        self.ok = bool(spans)
        if not self.ok:
            return
        self.lo, self.hi = min(s[0] for s in spans), max(s[1] for s in spans)
        self.est = bool(re.search(r"~|\babt|\babout|\bca?\b|\best|\?", raw, re.I))
        self.day = len(spans) == 1 and self.lo == self.hi and not self.est
        if re.search(r"\bbef", raw, re.I):
            self.lo, self.day = LOW, False
        elif re.search(r"\baft", raw, re.I):
            self.hi, self.day = HIGH, False


def parse_date(raw):
    d = Date(str(raw or ""))
    return d if d.ok else None


def frontmatter(text):
    """(dict, body). Only `key: value` and `key: [a, b]`; that is all a profile uses."""
    m = re.match(r"\ufeff?---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", text, re.S)
    if not m:
        return {}, text
    fm = {}
    for line in m[1].splitlines():
        k, sep, v = line.partition(":")
        if not sep or line[:1].isspace() or line.startswith("#"):
            continue
        v = re.sub(r"\s+#.*$", "", v).strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        else:
            v = v.strip("\"'")
        fm[k.strip()] = v
    return fm, text[m.end():]


class Person:
    pass


def as_list(v):
    return v if isinstance(v, list) else ([v] if v else [])


def read(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        fm, body = frontmatter(f.read())
    p = Person()
    p.id, p.path, p.fm, p.body = os.path.basename(path)[:-3], path, fm, body
    one = lambda k: fm.get(k) if isinstance(fm.get(k), str) else ""
    p.name = one("name") or p.id
    p.father, p.mother, p.sex = one("father"), one("mother"), one("sex")
    p.spouses = as_list(fm.get("spouses"))
    p.born, p.died, p.married = (parse_date(one(k)) for k in ("born", "died", "married"))
    return p


def load():
    out = {}
    for f in sorted(glob.glob(os.path.join(kit.PEOPLE, "**", "*.md"), recursive=True)):
        p = read(f)
        if p.fm.get("type") == "person":
            out[p.id] = p
    return out


def section(body, name):
    m = re.search(r"^## %s[ \t]*$(.*?)(?=^## |\Z)" % re.escape(name), body, re.M | re.S)
    return m[1] if m else ""


def children(P, i):
    return sorted((p for p in P.values() if i in (p.father, p.mother)),
                  key=lambda p: p.born.lo if p.born else HIGH)


def fold(s):
    s = unicodedata.normalize("NFD", s.lower().replace("ł", "l"))
    return "".join(c for c in s if not unicodedata.combining(c))


def line(P, i):
    p = P.get(i)
    if not p:
        return "%s  (no profile)" % i
    return "%s  [%s]  b. %s  d. %s" % (p.name, i, p.fm.get("born") or "?", p.fm.get("died") or "?")


def main():
    P = load()
    if len(sys.argv) == 3 and sys.argv[1] == "--find":
        words = fold(sys.argv[2]).split()
        hits = [i for i, p in P.items()
                if all(w in fold(" ".join([i, p.name] + as_list(p.fm.get("aka")))) for w in words)]
        print("\n".join(line(P, i) for i in hits) or "no profile matches")
        return
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    i = sys.argv[1]
    if i not in P:
        sys.exit("no profile %r - try --find" % i)
    p = P[i]
    print(line(P, i))
    for label, ids in (("Father", [p.father]), ("Mother", [p.mother]), ("Spouse", p.spouses)):
        for x in ids:
            if x:
                print("  %-8s %s" % (label, line(P, x)))
    sib = {c.id: c for x in (p.father, p.mother) if x for c in children(P, x) if c.id != i}
    for c in sorted(sib.values(), key=lambda c: c.born.lo if c.born else HIGH):
        half = "" if (c.father, c.mother) == (p.father, p.mother) else "  (one shared parent on file)"
        print("  %-8s %s%s" % ("Sibling", line(P, c.id), half))
    for c in children(P, i):
        print("  %-8s %s" % ("Child", line(P, c.id)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
