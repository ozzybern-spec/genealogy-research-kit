"""Stop: tidy finished queues, then check the turn.

May send Claude back once: when it ends by asking whether to carry on with research it was
already told to do, or when an Evidence image was cut from a screenshot (E-3).
Reports to the user: scans read in full whose findings are on no profile.
"""
import glob, json, os, re, shutil, subprocess, sys, time
from common import event, kit, load_state, on, save_state
import fold_check, people_graph as pg

ASK = re.compile(r"\b(?:shall|should|do you want|want me to|would you like(?: me)? to|may) ?i? ?(?:to )?"
                 r"(?:continue|proceed|keep going|go on|carry on|move on|start (?:on )?the next|run the next|do the next)"
                 r"|\b(?:continue|proceed|keep going|go ahead)\?", re.I)
REAL = re.compile(r"sign[- ]?in|log ?in|captcha|password|permission|offline|new (?:person|profile)|create|add|approve|publish|delete|"
                  r"send|pay|order|which|or (?:do|would|should)", re.I)


def close_queues():
    for q in glob.glob(os.path.join(kit.QUEUES, "*.md")):
        with open(q, encoding="utf-8", errors="replace") as f:
            fm, _ = pg.frontmatter(f.read())
        if fm.get("closed"):
            done = os.path.join(kit.QUEUES, "done")
            os.makedirs(done, exist_ok=True)
            to = os.path.join(done, os.path.basename(q))
            if os.path.exists(to):
                to = to[:-3] + "-%d.md" % time.time()
            shutil.move(q, to)


def last_message(d):
    if d.get("last_assistant_message"):
        return d["last_assistant_message"]
    text = ""
    try:
        with open(d.get("transcript_path") or "", encoding="utf-8") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                if e.get("type") == "assistant":
                    parts = [c.get("text", "") for c in (e.get("message") or {}).get("content", []) if isinstance(c, dict) and c.get("type") == "text"]
                    text = "\n".join(parts) or text
    except OSError:
        pass
    return text


def needless_question(msg):
    paras = [p for p in re.split(r"\n\s*\n", msg.strip()) if p.strip()]
    last = paras[-1][-500:] if paras else ""
    return "?" in last and bool(ASK.search(last)) and not REAL.search(last)


def main():
    d = event()
    close_queues()
    out, back = {}, []
    if on("fold_check"):
        st, now = load_state("fold_check.json"), time.time()
        rows = fold_check.missing(st.get("last", now - 6 * 3600))
        save_state("fold_check.json", {"last": now})
        if rows:
            out["systemMessage"] = "Read in full, but nothing from it is on a profile yet: " + "; ".join(
                "%s/%s (cited on %s)" % (u, s, ", ".join(w)) for u, s, _, w in rows[:10])
    if not d.get("stop_hook_active"):
        if on("keep_researching") and needless_question(last_message(d)):
            back.append("If the user already told you to do the research you are asking about, finish it without asking and give one "
                        "final report. If it would be a new search, person or lead, do not start it: say in one line that it is open, and stop. (S-1)")
        if on("screenshot_check"):
            script = os.path.join(kit.ROOT, "scripts", "screenshot_check.py")
            r = subprocess.run([sys.executable, script, "--hook"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=45, stdin=subprocess.DEVNULL)
            if r.returncode == 2:
                back.append(r.stderr.strip())
    if back:
        out.update(decision="block", reason="\n\n".join(back))
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.stderr.write("on_stop hook failed: %r\n" % e)
        sys.exit(1)
