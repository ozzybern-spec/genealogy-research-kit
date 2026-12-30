"""PreToolUse: the only hook that can stop an action.

1. L-1  an existing note is never replaced whole, and a day's log is only added to.
2. R-1  a note may cite a scan as read - [scan UNIT/FRAME] - only once its ledger is COMPLETE.
3. P-4  a new person profile waits for the user's yes.
Shell commands are checked by their text, which catches slips, not every possible command.
"""
import io, json, os, re, sys
from common import event, kit
import coverage

NOTES = ("people/", "research/", "log/", "sources/")
GATED = ("people/", "research/")
DAY_LOG = re.compile(r"^log/(\d{4}/.*|search-log)\.md$")
_PATH = r"""("[^"]+"|'[^']+'|[^\s;|&<>()]+)"""
OVERWRITE = [re.compile(p, re.I) for p in (
    r"(?<![>\d&=-])>(?![>&])\|?\s*" + _PATH,
    r"\btee\s+(?!-a\b|--append\b)" + _PATH,
    r"\b(?:Set-Content|Out-File)\s+(?:-(?:Path|FilePath|LiteralPath)\s+)?" + _PATH)]
WRITES = re.compile(r">>|(?<![>\d&=-])>(?![>&])|\btee\b|\bsed\s+-\w*i|\b(?:cp|mv)\s|Add-Content|Set-Content|Out-File|"
                    r"open\([^)]*['\"][wax]b?\+?['\"]|write_text\(|\.write\(")


def block(text):
    sys.stderr.write(text + "\n")
    sys.exit(2)


def read(path):
    try:
        with io.open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def unread(new, old=""):
    return ["%s/%s - %s" % (u, f, w) for u, f in sorted(set(kit.SCAN.findall(new)) - set(kit.SCAN.findall(old)))
            for w in [coverage.why_not(u, f)] if w]


def refuse_unread(bad):
    if bad:
        block("BLOCKED (R-1): this cites scans as read that have not been read in full:\n  " + "\n  ".join(bad) +
              "\nRead them first (scan-reader agent; scripts/sweep.py, then scripts/zoom_crop.py), or cite the link as "
              "[unread UNIT/FRAME](url) under ## Open questions.")


def is_note(r):
    return bool(r) and r.endswith(".md") and r.startswith(NOTES)


def gated(r):
    return bool(r) and r.endswith(".md") and r.startswith(GATED) and "/_working/" not in r


def file_tool(tool, ti, cwd):
    path = os.path.join(cwd, ti.get("file_path") or "")
    r = kit.rel(path)
    if not is_note(r):
        return
    old = read(path)
    if tool == "Write":
        new = ti.get("content") or ""
        if old.strip():
            block("BLOCKED (L-1): %s already exists. Never replace a note whole: Read it, then Edit the exact lines "
                  "that change, or append." % r)
    else:
        edits = ti.get("edits") or [ti]
        new = "\n".join(e.get("new_string") or "" for e in edits)
        if DAY_LOG.match(r) and any((e.get("old_string") or "") not in (e.get("new_string") or "") for e in edits):
            block("BLOCKED (L-1): %s is append-only. Keep every existing line and add yours after it." % r)
    if gated(r):
        refuse_unread(unread(new, old))
    if tool == "Write" and r.startswith("people/") and not os.path.exists(path):
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "ask",
            "permissionDecisionReason": "This creates a new person: %s. New people are added only with your yes (P-4)." % r[7:-3]}}))


def shell(cmd, cwd):
    # a heredoc's body is text being written, not shell: look for redirects outside it
    code = re.sub(r"<<-?\s*(['\"]?)(\w+)\1(.*?)\n(.*?)\n\s*\2\b", lambda m: m[3], cmd, flags=re.S)
    m = re.match(r"""\s*cd\s+("[^"]+"|'[^']+'|[^\s;|&]+)\s*(?:&&|;|\n)""", code)
    if m:
        cwd = os.path.join(cwd, os.path.expandvars(os.path.expanduser(m[1].strip("\"'"))))
    for pat in OVERWRITE:
        for m in pat.finditer(code):
            r = kit.rel(os.path.join(cwd, os.path.expandvars(m[1].strip("\"'"))))
            if not is_note(r):
                continue
            if read(os.path.join(kit.ROOT, r)).strip():
                block("BLOCKED (L-1): this would overwrite %s. Append with >>, or Edit the exact lines." % r)
            if r.startswith("people/"):
                block("BLOCKED (P-4): create a person profile with the Write tool, so the user is asked first.")
    text = cmd
    for py in re.findall(r"[\w:/\\~.\-]+\.py\b", cmd):
        p = os.path.join(cwd, os.path.expanduser(py))
        r = kit.rel(p)
        if os.path.isfile(p) and not (r or "").startswith("scripts/"):
            text += "\n" + read(p)
    if WRITES.search(text) and re.search(r"\b(?:people|research)[/\\]", text) and "/_working/" not in text:
        refuse_unread(unread(text))


def main():
    d = event()
    tool, ti = d.get("tool_name", ""), d.get("tool_input") or {}
    cwd = d.get("cwd") or kit.ROOT
    if tool in ("Write", "Edit", "MultiEdit"):
        file_tool(tool, ti, cwd)
    elif tool in ("Bash", "PowerShell"):
        shell(ti.get("command") or "", cwd)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:          # a broken check must not stop work: say so and let it through
        sys.stderr.write("before_write hook failed: %r\n" % e)
        sys.exit(1)
