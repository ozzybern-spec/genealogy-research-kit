# -*- coding: utf-8 -*-
"""profile_lint.py - check profiles against the rulebook. Report only: it never writes.

  python scripts/profile_lint.py                 every profile
  python scripts/profile_lint.py <id> [<id>...]  some of them

Each finding names the rule in CLAUDE.md. A finding is a prompt to look, not a verdict: the
wording checks are plain text matches and can be wrong about a sentence.
"""
import glob, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit, people_graph as pg

SECTIONS = ["Narrative", "Research", "Evidence", "Open questions"]
TOL = 10        # years a paragraph may step back before it counts as out of order
YEAR = re.compile(r"\b(1[3-9]\d{2}|20\d{2})\b")
# a four-digit number is not a year when it is a street number, a file number or a sum
NOT_YEAR_AFTER = re.compile(r"^\s*(?:[NSEW]\.?\s+)?(?:(?:[A-Z][\w']*|\d{1,3}(?:st|nd|rd|th))\s+){0,3}"
                            r"(?:Ave|Avenue|St|Street|Rd|Road|Blvd|Boulevard|Place|Lane|Drive|Terrace|Court|Parkway|Broadway)\b"
                            r"|^\s*(?:rubles?|florins?|dollars?|pounds|souls?|acres?)\b")
NOT_YEAR_BEFORE = re.compile(r"(?:no\.|nr\.?|№|house|dwelling|family|sheet|page|p\.|reel|film|frame|act|file|item|serial|"
                             r"apt\.|number|[$£€])\s*$|[0-9]-$", re.I)
FN_DEF = re.compile(r"^\[\^([^\]]+)\]:", re.M)
FN_USE = re.compile(r"\[\^([^\]]+)\](?!:)")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")


def rx(*alts):
    return re.compile("|".join(alts), re.I)


WORDING = [      # (rule, what is wrong, pattern) - Narrative prose only
    ("N-4", "names the source in the prose; put it in the footnote", rx(
        r"\b(?:is|was|were) (?:entered|listed|recorded|registered|styled) as\b",
        r"\bgave (?:his|her|their) (?:occupation|age|trade|birthplace|name) as\b",
        r"\bthe (?:records?|document|act|census|register|deed|entry|certificate) (?:shows?|states?|gives?|names?|lists?|indicates?|says?)\b",
        r"\baccording to\b")),
    ("N-5", "hedge; state it with a source, or move it to Open questions", rx(
        r"\bit (?:appears|seems) that\b", r"\breportedly\b", r"\bit is said\b", r"\bpresumably\b", r"\bprobably\b",
        r"\bunverified\b", r"\bcannot be confirmed\b", r"\bneeds? verification\b", r"\bknown children\b")),
    ("N-6", "narrates a document or picture as an object", rx(
        r"\b(?:he|she|they) signed (?:his|her|their|the)\b", r"\bin (?:his|her) own hand\b", r"\bmade (?:his|her) mark\b",
        r"\bhandwriting\b", r"\ba (?:family )?photograph (?:shows|depicts|survives)\b", r"\ban? (?:surviving )?image (?:shows|depicts)\b")),
    ("N-7", "speaks to the reader or about the project", rx(
        r"\byour?\b", r"\bthis profile\b", r"\bthe family tree\b", r"\bGEDCOM\b", r"\bthe line (?:runs|ran|descends|continues)\b")),
]
PROCESS = rx(r"\bOCR\b", r"\bHTR\b", r"\bWebFetch\b", r"\bAI[- ](?:read|generated)\b", r"\bdeep[- ]read\b", r"\bnot yet read\b(?! or write)",
             r"\bread (?:on )?20\d\d-\d\d-\d\d\b", r"\bzoom(?:ed)? (?:crop|reading)\b", r"\bfull[- ]res\b")


def plain(s):
    s = re.sub(r"\[\^[^\]]+\]", " ", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"<[^>]+>|`[^`]*`", " ", s)


def unquoted(s):
    return re.sub(r"“[^”]{0,600}”|\"[^\"\n]{0,600}\"", " ", s)


def years(s):
    return [int(m[1]) for m in YEAR.finditer(s)
            if not NOT_YEAR_AFTER.match(s[m.end():m.end() + 40]) and not NOT_YEAR_BEFORE.search(s[max(0, m.start() - 20):m.start()])]


def captions(evidence):
    """[(image file, caption)]: the caption is the first text line after its image."""
    out, img = [], None
    for ln in evidence.splitlines():
        m = IMAGE.search(ln)
        if m:
            if img:
                out.append((img, ""))
            img = m[1]
        elif ln.strip() and img:
            out.append((img, ln.strip()))
            img = None
    return out + ([(img, "")] if img else [])


def lint(p, P):
    out = []
    add = lambda rule, msg: out.append((rule, msg))
    heads = re.findall(r"^## (.+?)[ \t]*$", p.body, re.M)
    if [h for h in heads if h in SECTIONS] != SECTIONS:
        add("P-1", "sections must be, in order: " + " / ".join("## " + s for s in SECTIONS))
    for k in ("born", "died", "married"):
        v = p.fm.get(k)
        if v and not pg.parse_date(v):
            add("P-2", "%s: %r is not a date (use 1850-03-04, 1850-03, 1850, ~1850, bef 1850, aft 1850)" % (k, v))
    for k in ("father", "mother"):
        v = getattr(p, k)
        if v and v not in P:
            add("P-3", "%s: no profile %r" % (k, v))
    for s in p.spouses:
        if s not in P:
            add("P-3", "spouses: no profile %r" % s)
        elif p.id not in P[s].spouses:
            add("P-3", "spouse link is one-sided: add %s to spouses on %s" % (p.id, s))

    narr = pg.section(p.body, "Narrative")
    first = FN_DEF.search(narr)
    prose = narr[:first.start()] if first else narr
    paras = [x for x in re.split(r"\n[ \t]*\n", plain(prose)) if x.strip()]
    ys, top = [years(x) for x in paras], None
    for y in ys:
        if y:
            if top is not None and y[0] < top - TOL:
                add("N-3", "out of time order: a paragraph opens in %d after one that opened in %d" % (y[0], top))
                break
            top = max(top or 0, y[0])
    hay = unquoted(plain(prose))
    for rule, what, pat in WORDING:
        for m in pat.finditer(hay):
            add(rule, '%s: "%s"' % (what, m[0]))
    user = plain("\n".join(pg.section(p.body, s) for s in SECTIONS[:3]))
    for m in PROCESS.finditer(user):
        add("N-8", 'working notes in finished text: "%s"' % m[0])

    used, defined = set(FN_USE.findall(prose)), set(FN_DEF.findall(narr))
    stray = set(FN_DEF.findall(p.body)) - defined
    for f in sorted(used - defined - stray):
        add("N-2", "footnote [^%s] is cited but not defined" % f)
    for f in sorted(defined - used):
        add("N-2", "footnote [^%s] is defined but never cited in the Narrative" % f)
    for f in sorted(stray):
        add("N-2", "footnote [^%s] is defined outside ## Narrative" % f)
    if first:
        for x in re.split(r"\n[ \t]*\n", narr[first.start():].strip()):
            if x.strip() and not x.lstrip().startswith("[^"):
                add("N-2", 'prose after the footnotes: "%s..."' % " ".join(x.split())[:50])
                break
        if re.search(r"^\[\^[^\n]*\n(?=\[\^)", narr[first.start():], re.M):
            add("N-2", "leave a blank line between footnote definitions")
    if "[index](" in narr:
        add("N-1", "the Narrative rests on an [index] entry: read the scan, or move the claim to Open questions")
    if "open questions" in narr.lower():
        add("N-2", "the Narrative points at Open questions")

    seen = None
    for img, cap in captions(pg.section(p.body, "Evidence")):
        path = os.path.normpath(os.path.join(os.path.dirname(p.path), img.replace("%20", " ")))
        name = os.path.basename(path)
        if not os.path.exists(path):
            add("E-1", "image not found: %s" % img)
        if not cap:
            add("E-1", "no caption under %s" % name)
        elif not re.search(r"\]\(https?://|\[scan |\(offline", cap):
            add("E-1", "caption has no source link for %s (write '(offline)' if there is none)" % name)
        y = years(plain(cap))
        if y:
            if seen is not None and y[0] < seen:
                add("E-2", "evidence out of date order at %s" % name)
            seen = max(seen or 0, y[0])
        if re.search(r"marriage", name, re.I):
            for s in p.spouses:
                # a second marriage's certificate belongs to that spouse alone: any one spouse is enough
                if s in P and name in P[s].body:
                    break
            else:
                if p.spouses:
                    add("E-4", "marriage image %s is on this profile but on no spouse's" % name)
    return out


def main():
    P = pg.load()
    bad = [a for a in sys.argv[1:] if a not in P]
    if bad:
        sys.exit("no such profile: " + ", ".join(bad))
    ids, n = sys.argv[1:] or sorted(P), 0
    for i in ids:
        hits = lint(P[i], P)
        if hits:
            n += 1
            print(i)
            for rule, msg in hits:
                print("  [%s] %s" % (rule, msg))
    print("%d profile(s) checked, %d with findings" % (len(ids), n))
    return 1 if n else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
