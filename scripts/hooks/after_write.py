"""PostToolUse(Write|Edit): lint the profile just written and tell Claude what breaks a rule."""
import os, sys
from common import context, event, kit
import people_graph as pg, profile_lint, vital_conflicts as vc

MAX = 8


def main():
    d = event()
    path = os.path.join(d.get("cwd") or kit.ROOT, (d.get("tool_input") or {}).get("file_path") or "")
    r = kit.rel(path) or ""
    if not (r.startswith("people/") and r.endswith(".md")) or not os.path.exists(path):
        return
    P, i = pg.load(), os.path.basename(path)[:-3]
    if i not in P:
        return context("PostToolUse", "PROFILE CHECK - %s: frontmatter is missing or lacks `type: person` "
                                      "(see templates/person.md)." % r)
    hits = profile_lint.lint(P[i], P)
    hits += [("P-5", "%s: %s" % (vc.WHAT[c], x)) for _, c, a, b, x in vc.find(P) if i in (a, b)]
    if hits:
        lines = ["PROFILE CHECK - " + i] + ["  [%s] %s" % h for h in hits[:MAX]]
        if len(hits) > MAX:
            lines.append("  ... and %d more: python scripts/profile_lint.py %s" % (len(hits) - MAX, i))
        context("PostToolUse", "\n".join(lines + ["  Fix what this edit touched. Some may predate it."]))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.stderr.write("after_write hook failed: %r\n" % e)
        sys.exit(1)
