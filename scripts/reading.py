# -*- coding: utf-8 -*-
"""reading.py - shared ledger model for R-1 (full-record reading).

Ledger lines (append-only):

  - TS MANIFEST act=<ACT|page> region=<name> src=<f> box=x0,y0,x1,y1 lines=<N> ids=<L01,...>
  - TS CROP <id> src=<f> box=... shown=<N>x
  - TS READ [<id>] <what> :: <verbatim> || <commentary>
  - TS READ5 [<cropid>] class=<c> tokens=<a;b;c> :: <letterforms>

A frame is COMPLETE when every id of every manifest carries a READ, and every token in
those READs that needs escalation is declared covered by a READ5 on a crop shown at
>= MIN_ZOOM.

Tokens needing escalation: anything containing a digit, anything Capitalised, anything the
reader marked uncertain with [?] or {{...}}.  Ambiguity is a valid OUTCOME - a READ5 that
says the token will not settle satisfies the requirement; it must never be satisfied by
guessing.

SCOPE OF AN ESCALATION.  Reading a proper noun at >= MIN_ZOOM
establishes its LETTERFORMS in this clerk's hand, and that knowledge carries across the
frames of one archival unit: a name proved on frame 12 does not owe a fresh crop on frame 13.
So READ5 entries classed name / place / common / other are UNIT-WIDE.  A number or a date
is a VALUE, not a letterform - reading 294 on one frame says nothing about the marks on the
next - so those stay FRAME-SCOPED.
"""
import os, re, io, glob, sys
import kit

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER_DIR = kit.READINGS


def crop_dir():
    """Where sweep/zoom_crop write their working images: scratch, never committed. The
    ledger's CROP line keeps the source file and box, so any crop can be cut again."""
    d = os.environ.get("KIT_CROPS")
    if not d:
        return kit.work_dir("crops")
    os.makedirs(d, exist_ok=True)
    return os.path.abspath(d)


MIN_SWEEP = 5.0   # baseline full-sweep magnification - EVERY line, first pass
CUTOFF = ""       # every reading in the ledger counts
MIN_OVERVIEW = 2.5   # mode=particulars: every line is still swept, but its READ transcribes
                     # only the particulars, and EVERY token of that owes >=MIN_ZOOM
MIN_ZOOM = 8.0    # escalation: a TIGHT crop of the word itself, for dates /
                  # numbers / names / places / anything that will not resolve at 5x

# classes whose escalation carries across every frame of the same archival unit
UNIT_WIDE = ("name", "place", "common", "other")
# classes that must be escalated again on each frame: a value, not a letterform
FRAME_ONLY = ("number", "date", "signature")

_MANI = re.compile(r" MANIFEST act=(\S+) region=(\S+) .*?lines=(\d+) ids=(\S+)")
_CROP = re.compile(r" CROP (\S+) .*shown=([\d.]+)x")
_READ = re.compile(r"^- (\S+) READ \[([^\]]+)\] (.*?) :: (.*)$")
_RD5 = re.compile(r"^- (\S+) READ5 \[([^\]]+)\](?: class=(\S+))? tokens=(\S*) :: (.*)$")
_SUPER = re.compile(r" SUPERSEDE act=(\S+) region=(\S+)")
_SUPERR = re.compile(r"^- (\S+) SUPERSEDE read=(\S+)")
# An ESCALATION can be wrong too, and until now only a READ could be retired: a READ5
# recording the wrong letterforms kept clearing its tokens for ever, which is the same
# failure the read= line was added to fix, one level down.
_SUPER5 = re.compile(r"^- (\S+) SUPERSEDE read5=(\S+)")
_DECL = re.compile(r" DECL5 \[([^\]]+)\] tokens=(\S*) :: (.*)$")

# words that are Capitalised only because they open a sentence/clause are still flagged:
# in court-hand every proper noun matters more than the cost of one extra crop.
_TOKEN = re.compile(r"[^\s,.;:()\[\]\"'/\\]+", re.UNICODE)


def _checked(unit, frame="x"):
    if not re.fullmatch(kit.UNIT, str(unit)) or not re.fullmatch(kit.FRAME, str(frame)):
        sys.exit("REFUSED: a unit or frame id may hold only letters, digits, dots and hyphens "
                 "(got %r / %r)." % (unit, frame))


def ledger_path(j, s):
    _checked(j, s)
    os.makedirs(LEDGER_DIR, exist_ok=True)
    return os.path.join(LEDGER_DIR, "%s__%s.md" % (j, s))


def unit_ledgers(j):
    _checked(j)
    return sorted(glob.glob(os.path.join(LEDGER_DIR, "%s__*.md" % j)))


def frame_of(path):
    return os.path.basename(path)[:-3].split("__", 1)[1]


GLOSS_MIN = 3   # a common word is exempt after this many confirmed >=5x readings


def glossary_path(j):
    return os.path.join(LEDGER_DIR, "_glossary_%s.md" % j)


def load_glossary(j):
    """token(lower) -> number of confirmed >=5x readings CLASSED 'common' in this unit.

    Only words explicitly classed 'common' when logged ever land here.  A personal name,
    place name or number can never accrue an exemption, however often it is read.
    """
    p = glossary_path(j)
    g = {}
    if not os.path.exists(p):
        return g
    for ln in io.open(p, encoding="utf-8").read().splitlines():
        m = re.match(r"- \S+ COMMON (\S+) ", ln)
        if m:
            k = m.group(1).lower()
            g[k] = g.get(k, 0) + 1
    return g


def exempt(token, gloss):
    """Never exempt anything with a digit, or anything flagged uncertain."""
    if any(ch.isdigit() for ch in token):
        return False
    return gloss.get(token.lower(), 0) >= GLOSS_MIN


def verbatim_of(reading):
    """The transcription is everything before '||'; commentary follows it."""
    return reading.split("||", 1)[0]


def needs_zoom(verbatim, j=None):
    """Tokens in a transcription that require their own >=MIN_ZOOM reading."""
    gloss = load_glossary(j) if j else {}
    out = []
    for m in _TOKEN.finditer(verbatim):
        t = m.group(0)
        bare = t.strip("*_-=")
        if not bare:
            continue
        if "{{" in t or "[?]" in t:
            out.append(bare.replace("{{", "").replace("}}", "").replace("[?]", ""))
        elif any(ch.isdigit() for ch in bare):
            out.append(bare)
        elif bare[:1].isupper():
            out.append(bare)
    seen, res = set(), []
    for t in out:
        k = t.lower()
        if k in seen:
            continue
        seen.add(k)
        if gloss and exempt(t, gloss):
            continue
        res.append(t)
    return res


def region_guard(j, s, act, region):
    """Why a new overview may not be registered under this act+region, or None.

    A withdrawn region name stays withdrawn for good (parse() drops every MANIFEST
    that carries it, later ones included), and a second MANIFEST under a live name
    leaves the abandoned cut's lines owed with no way to retire them alone."""
    p = ledger_path(j, s)
    if not os.path.exists(p):
        return None
    live = dead = False
    for ln in io.open(p, encoding="utf-8").read().splitlines():
        m = _SUPER.search(ln)
        if m and (m.group(1), m.group(2)) == (str(act), region):
            dead = True
            continue
        m = _MANI.search(ln)
        if m and (m.group(1), m.group(2)) == (str(act), region):
            live = True
    if dead:
        return ("REFUSED: region '%s' of act %s was withdrawn; a withdrawn name cannot be "
                "reused. Run again with a new --region name (e.g. %s_b)." % (region, act, region))
    if live:
        return ("REFUSED: act %s region '%s' already has an overview in the ledger. A second "
                "one under the same name leaves the first one's lines owed. To replace it, "
                "append this line to %s and run again with a NEW --region name:\n"
                "- <timestamp> SUPERSEDE act=%s region=%s :: <why it was replaced>"
                % (act, region, os.path.basename(p), act, region))
    return None


def parse(j, s):
    p = ledger_path(j, s)
    d = {"exists": os.path.exists(p), "manifests": [], "crops": {}, "reads": {},
         "read5": [], "decl": [], "superseded": set(), "super_reads": {},
         "super_read5": {},
         "legacy": False, "path": p}
    if not d["exists"]:
        return d
    # "ts" is the line number: the ledger is append-only, so position is the true order, and
    # a clock cannot tell apart two entries made within one second
    for n, ln in enumerate(io.open(p, encoding="utf-8").read().splitlines()):
        at = "%09d" % n
        m = _SUPER5.search(ln)
        if m:
            # retires every READ5 of that crop logged BEFORE this line, tokens and all;
            # escalations appended after it stand.
            c = m.group(2)
            d["super_read5"][c] = max(at, d["super_read5"].get(c, ""))
            continue
        m = _SUPERR.search(ln)
        if m:
            # retires every READ of that crop logged BEFORE this line; readings
            # appended after it stand.
            c = m.group(2)
            d["super_reads"][c] = max(at, d["super_reads"].get(c, ""))
            continue
        m = _SUPER.search(ln)
        if m:
            d["superseded"].add((m.group(1), m.group(2)))
            continue
        m = _MANI.search(ln)
        if m:
            mm = re.search(r" mode=(\S+)", ln)
            d["manifests"].append({"act": m.group(1), "region": m.group(2),
                                   "mode": mm.group(1) if mm else "full",
                                   "lines": int(m.group(3)),
                                   "ids": [x for x in m.group(4).split(",") if x]})
            continue
        m = _CROP.search(ln)
        if m:
            d["crops"][m.group(1)] = max(float(m.group(2)), d["crops"].get(m.group(1), 0))
            continue
        m = _RD5.search(ln)
        if m:
            d["read5"].append({"ts": at, "when": m.group(1), "crop": m.group(2),
                               "cls": m.group(3) or "",
                               "tokens": [t for t in m.group(4).split(";") if t],
                               "body": m.group(5)})
            continue
        m = _DECL.search(ln)
        if m:
            d["decl"].append({"crop": m.group(1),
                              "tokens": [t for t in m.group(2).split(";") if t],
                              "body": m.group(3)})
            continue
        m = _READ.search(ln)
        if m:
            d["reads"].setdefault(m.group(2), []).append(
                {"ts": at, "when": m.group(1), "what": m.group(3), "reading": m.group(4)})
    # A region re-swept after a band-detection fault leaves its first MANIFEST in the
    # append-only ledger. A SUPERSEDE line retires that one, so the denominator is the
    # corrected sweep and not both sweeps at once.
    if d["superseded"]:
        d["manifests"] = [m for m in d["manifests"]
                          if (m["act"], m["region"]) not in d["superseded"]]
    d["legacy"] = not d["manifests"]
    return d


def _covered_in(d):
    """Tokens this one frame's ledger clears, split into unit-wide and frame-local."""
    wide, local = set(), set()
    for r in d["read5"]:
        if d["crops"].get(r["crop"], 0) < MIN_ZOOM:
            continue
        # a retired escalation must not keep clearing the tokens it misread
        if r.get("ts", "") < max(CUTOFF, d["super_read5"].get(r["crop"], "")):
            continue
        cls = r["cls"]
        for t in r["tokens"]:
            k = t.lower()
            local.add(k)
            if cls in UNIT_WIDE:
                wide.add(k)
            elif cls in FRAME_ONLY:
                pass
            elif not cls and not any(ch.isdigit() for ch in t):
                wide.add(k)          # legacy line, no class: a letterform, so unit-wide
    # A DECL5 is the reader stating that an ORDINARY word was read with full confidence
    # at the 5x sweep, which R-1 accepts for everything that is not a name, a place, a
    # number or a date.  It is frame-scoped and never unit-wide: it records confidence in
    # one reading, not knowledge of a letterform.
    for r in d["decl"]:
        for t in r["tokens"]:
            local.add(t.lower())
    return wide, local


def _escalated_here(d):
    """Tokens this frame clears by a live READ5 at >=MIN_ZOOM - never by a DECL5."""
    out = set()
    for r in d["read5"]:
        if d["crops"].get(r["crop"], 0) < MIN_ZOOM:
            continue
        if r.get("ts", "") < max(CUTOFF, d["super_read5"].get(r["crop"], "")):
            continue
        out.update(t.lower() for t in r["tokens"])
    return out


_UNIT_CACHE = {}


def unit_covered(j, skip=None):
    """Tokens escalated at >=MIN_ZOOM anywhere in unit j, for the unit-wide classes."""
    key = (str(j), str(skip))
    if key in _UNIT_CACHE:
        return _UNIT_CACHE[key]
    wide = set()
    for p in unit_ledgers(j):
        s = frame_of(p)
        if skip is not None and s == str(skip):
            continue
        w, _ = _covered_in(parse(j, s))
        wide |= w
    _UNIT_CACHE[key] = wide
    return wide


def coverage(j, s):
    """(complete, report dict). A frame with no manifest is INCOMPLETE - legacy."""
    d = parse(j, s)
    rep = {"frame": "%s/%s" % (j, s), "exists": d["exists"], "legacy": d["legacy"],
           "unread_lines": [], "missing_zoom": [], "acts": [], "from_unit": []}
    if not d["exists"]:
        return False, rep
    if d["legacy"]:
        rep["note"] = "no MANIFEST (never swept): counts as UNREAD"
        return False, rep

    here_wide, here_local = _covered_in(d)
    elsewhere = unit_covered(j, skip=s)
    covered5 = here_local | here_wide | elsewhere

    ok = True
    for man in d["manifests"]:
        rep["acts"].append(man["act"])
        for i in man["ids"]:
            cut = max(CUTOFF, d["super_reads"].get(i, ""))
            rds = [r for r in d["reads"].get(i, []) if r["ts"] >= cut]
            if not rds:
                rep["unread_lines"].append(i)
                ok = False
                continue
            for rd in rds:
                if man.get("mode") == "particulars":
                    # the verbatim IS the list of particulars: every token is owed,
                    # and a DECL5 (confidence in an ordinary word) cannot clear one
                    owed = []
                    for mt in _TOKEN.finditer(verbatim_of(rd["reading"])):
                        b = mt.group(0).strip("*_-=").replace("{{", "").replace("}}", "").replace("[?]", "")
                        if b and b.lower() not in [o.lower() for o in owed]:
                            owed.append(b)
                    r5 = _escalated_here(d)
                    for t in owed:
                        k = t.lower()
                        if not (k in r5 or k in elsewhere):
                            rep["missing_zoom"].append("%s:%s" % (i, t))
                            ok = False
                    continue
                for t in needs_zoom(verbatim_of(rd["reading"]), j):
                    k = t.lower()
                    if k in covered5:
                        if k not in here_local and k in elsewhere:
                            rep["from_unit"].append(t)
                        continue
                    rep["missing_zoom"].append("%s:%s" % (i, t))
                    ok = False
    return ok, rep


def word_counts(j):
    """token(lower) -> (count, sample spelling) over every post-cutoff line READ in unit j.

    Used by gloss_seed.py.  A word the 5x sweep has already put in front of the reader
    GLOSS_MIN times, in the same hand, is exactly what the glossary was always counting;
    the seeder only saves a separate call to say so.  It never invents a confirmation.
    """
    cnt, sample = {}, {}
    for p in unit_ledgers(j):
        s = frame_of(p)
        d = parse(j, s)
        for crop, ids in d["reads"].items():
            # a superseded reading must not keep accruing glossary confirmations
            cut = max(CUTOFF, d["super_reads"].get(crop, ""))
            for rd in ids:
                if rd["ts"] < cut:
                    continue
                for m in _TOKEN.finditer(verbatim_of(rd["reading"])):
                    t = m.group(0).strip("*_-=")
                    if not t or any(ch.isdigit() for ch in t):
                        continue
                    k = t.lower()
                    cnt[k] = cnt.get(k, 0) + 1
                    sample.setdefault(k, t)
    return cnt, sample
