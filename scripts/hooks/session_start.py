"""SessionStart: check the setup, install the image packages in a cloud session, and after a
compaction send Claude back to what is on disk instead of the summary."""
import glob, importlib.util, os, subprocess, sys, time
from common import event, kit


def lacking():
    return [m for m in ("PIL", "numpy") if importlib.util.find_spec(m) is None]


def main():
    d = event()
    need = lacking()
    if need and os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        cmd = [sys.executable, "-m", "pip", "install", "-q", "-r", os.path.join(kit.ROOT, "requirements.txt")]
        for extra in ([], ["--break-system-packages"]):
            if subprocess.run(cmd + extra, capture_output=True, stdin=subprocess.DEVNULL).returncode == 0:
                break
        importlib.invalidate_caches()
        need = lacking()
    if need:
        print("SETUP: the scan-reading tools need two packages. With the user's yes, run: "
              "%s -m pip install -r requirements.txt" % os.path.basename(sys.executable))
    if not kit.config()["home_person"] and not glob.glob(os.path.join(kit.PEOPLE, "**", "*.md"), recursive=True):
        print("SETUP: this kit has no people yet. Offer the setup-kit skill (/setup-kit).")
    if d.get("source") != "compact":
        return
    rows = []
    for p in glob.glob(os.path.join(kit.RESEARCH, "**", "_working", "*.md"), recursive=True):
        if time.time() - os.path.getmtime(p) < 3 * 86400:
            with open(p, encoding="utf-8", errors="replace") as f:
                nxt = [l.strip() for l in f if l.strip().lower().startswith("next:")]
            rows.append((os.path.getmtime(p), kit.rel(p), nxt[-1][:160] if nxt else "no Next: line"))
    print("<after-compaction>\nThis conversation was just compacted. The summary is a pointer, not a source.\n"
          "- Resume from what is ON DISK: the checkpoints below, the reading ledger (scripts/coverage.py), the profile, the queue and today's log.\n"
          "- Treat anything you cannot find on disk as NOT done, and tell the user in one line.\n"
          "- The user's own decisions and open questions in the summary still stand.")
    for _, r, n in sorted(rows, reverse=True)[:12]:
        print("- checkpoint %s | %s" % (r, n))
    print("</after-compaction>")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.stderr.write("session_start hook failed: %r\n" % e)
        sys.exit(1)
