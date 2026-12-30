# -*- coding: utf-8 -*-
"""search_log.py - searches that found nothing, so nobody repeats or over-reads them (S-4).

One append-only table: log/search-log.md. Look before searching, add after a search that
came back empty.

  python scripts/search_log.py find "Kowalski"              also matches Kowalsky etc. loosely
  python scripts/search_log.py add --subject jan-kowalski-1820 --sought "birth act" --source "JRI-Poland" \
      --collection "Town births 1826-1865" --query "Kowalski soundex; 1820-1835; no town" \
      --read "74/74" --coverage "index lacks 1831-33" --verdict not-found [--link URL] [--note ...]

Verdicts:
  not-found   this query did not find the person. Says nothing about whether a record exists.
  unindexed   the collection exists but is not (fully) searchable: browse the images.
  unfinished  results were not read to the end, or the site failed. Search again.
  absent      every page of a complete, gap-free run was read and the record is not there.
              Needs --read N/N and --coverage complete.
"""
import kit
import argparse, datetime as dt, os, re, sys, unicodedata

LOG = os.path.join(kit.LOG, "search-log.md")
HEAD = """---
type: search-log
tags: [search-log]
---

# Search log - searches that found nothing

Append-only; written by `python scripts/search_log.py add`. Check it with `find` before searching.

**not-found** = this query missed, which is not evidence of absence · **unindexed** = browse the images instead · **unfinished** = search again · **absent** = a complete run was read in full and the record is not there.

| Date | Person | Sought | Source | Collection | Query | Rows read | Coverage | Verdict | Link / note |
|---|---|---|---|---|---|---|---|---|---|
"""


def fold(s):
    s = unicodedata.normalize("NFD", s.lower().replace("ł", "l"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    for a, b in (("sch", "s"), ("sz", "s"), ("sh", "s"), ("tsch", "c"), ("cz", "c"), ("tz", "c"), ("ch", "h"),
                 ("w", "v"), ("j", "i"), ("y", "i"), ("ei", "ai"), ("z", "s"), ("ck", "k"), ("b", "v")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def find(term, rows):
    words = fold(term).split()
    return [r for r in rows if all(w in fold(r) for w in words)]


def rows():
    if not os.path.exists(LOG):
        return []
    with open(LOG, encoding="utf-8") as f:
        return [l.rstrip("\n") for l in f if re.match(r"\| \d{4}-", l)]


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("find"); f.add_argument("term")
    a = sp.add_parser("add")
    for k in ("subject", "sought", "source", "collection", "query", "read", "coverage"):
        a.add_argument("--" + k, required=True)
    a.add_argument("--verdict", required=True, choices=("not-found", "unindexed", "unfinished", "absent"))
    a.add_argument("--link", default=""); a.add_argument("--note", default="")
    o = ap.parse_args()
    if o.cmd == "find":
        hit = find(o.term, rows())
        print("\n".join(hit[-30:]) if hit else "nothing logged for %r" % o.term)
        if len(hit) > 30:
            print("... %d in all, latest 30 shown" % len(hit))
        return
    m = re.fullmatch(r"\s*(\d+)\s*/\s*(\d+)\s*", o.read)
    if o.verdict == "absent" and not (m and m[1] == m[2] and o.coverage.strip().lower() == "complete"):
        sys.exit("absent needs every row read (--read N/N) and --coverage complete; otherwise use not-found")
    if o.verdict == "not-found" and m and int(m[1]) < int(m[2]):
        sys.exit("only %s of %s rows were read: finish them, or use --verdict unfinished" % m.groups())
    clean = lambda s: re.sub(r"\s+", " ", s).replace("|", "/").strip()
    link = "[search](%s)" % o.link.replace("|", "%7C") if o.link else ""
    cells = [dt.date.today().isoformat()] + [clean(getattr(o, k)) for k in
             ("subject", "sought", "source", "collection", "query", "read", "coverage", "verdict")]
    cells.append(" ".join(x for x in (link, clean(o.note)) if x))
    text = "| " + " | ".join(cells) + " |\n"
    os.makedirs(kit.LOG, exist_ok=True)
    try:
        with open(LOG, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(HEAD)
    except FileExistsError:
        pass
    with open(LOG, "a", encoding="utf-8", newline="\n") as fh:   # one write: two helpers may add at once
        fh.write(text)
    print("logged")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
