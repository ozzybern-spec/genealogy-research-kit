"""PostToolUse(Bash|PowerShell): two cost reminders. Never blocks."""
import re, sys, time
from common import context, event, load_state, on, save_state

LIMIT = 4000
CHECKERS = re.compile(r"\b(profile_lint|vital_conflicts|coverage|fold_check|weak_links)\.py")


def size(x):
    if isinstance(x, str):
        return len(x)
    if isinstance(x, dict):
        return sum(size(v) for k, v in x.items() if k not in ("interrupted", "isImage"))
    return sum(size(v) for v in x) if isinstance(x, list) else 0


def main():
    d, say = event(), []
    n = size(d.get("tool_response"))
    if n > LIMIT and on("output_size"):
        say.append("That command printed about %dk characters, and all of it is re-sent on every later step. Next time print "
                   "only what is needed: head, grep -l first, Read with offset/limit, or a file in .work/." % round(n / 1000))
    if on("maintenance_reminder") and not d.get("agent_type") and CHECKERS.search(str((d.get("tool_input") or {}).get("command", ""))):
        seen, sid, now = load_state("checker_reminder.json"), d.get("session_id", ""), time.time()
        if now - seen.get(sid, 0) > 3600:
            seen = {k: v for k, v in seen.items() if now - v < 7 * 86400}
            seen[sid] = now
            save_state("checker_reminder.json", seen)
            say.append("Batches of checks, greps and queue ticks can go to the maintenance agent, which runs on a cheaper model.")
    if say:
        context("PostToolUse", " ".join(say))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.stderr.write("after_shell hook failed: %r\n" % e)
        sys.exit(1)
