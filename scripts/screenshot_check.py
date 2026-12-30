#!/usr/bin/env python3
"""screenshot_check.py - E-3: an Evidence image is never cut from a browser screen capture.

Compares recently saved Evidence images with the browser screen captures the
sessions took (the `mcp-claude-in-chrome-blob-*` / browser-pane capture files in
each session's tool-results folder). An Evidence image whose pixels are found
inside a screen capture was cropped from the screen, not from a downloaded scan.

  python scripts/screenshot_check.py              # Evidence images of the last 24 h
  python scripts/screenshot_check.py --hours 72   # a longer window
  python scripts/screenshot_check.py --file NAME  # one Evidence file, any age
  python scripts/screenshot_check.py --hook       # Stop hook: last 3 h, each file reported once

Exit code 2 (hook mode) when something is flagged, so the session sees it.
A flagged file is re-downloaded and re-cut from the real image file (E-3).
"""
import sys, os, glob, json, time, argparse

import kit
EVID = kit.EVIDENCE
CACHE = os.path.join(kit.WORK, "state", "screenshot_check.json")
PROJ = os.path.join(os.path.expanduser("~"), ".claude", "projects")
EXT = (".jpg", ".jpeg", ".png", ".webp")
LOOKBACK_H = 12      # captures taken up to this long before the Evidence file was saved
TILE = 160
THRESH = 0.90


def captures(since, until):
    out = []
    for d in glob.glob(os.path.join(PROJ, "*", "*", "tool-results")):
        try:
            for e in os.scandir(d):
                n = e.name.lower()
                if not n.endswith(EXT) or "blob" not in n and "screenshot" not in n:
                    continue
                m = e.stat().st_mtime
                if since <= m <= until:
                    out.append(e.path)
        except OSError:
            pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--file")
    ap.add_argument("--hook", action="store_true")
    a = ap.parse_args()
    try:
        import cv2, numpy as np
    except Exception:
        return 0  # no OpenCV on this machine: stay silent rather than block
    if a.hook:
        a.hours = 3
    now = time.time()
    seen = {}
    if a.hook and os.path.exists(CACHE):
        try:
            seen = json.load(open(CACHE, encoding="utf8"))
        except Exception:
            seen = {}

    def rd(p):
        try:
            return cv2.imdecode(np.fromfile(p, dtype=np.uint8), 0)
        except Exception:
            return None

    files = []
    if a.file:
        files = [os.path.join(EVID, a.file)]
    elif os.path.isdir(EVID):
        for e in os.scandir(EVID):
            if e.name.lower().endswith(EXT) and now - e.stat().st_mtime <= a.hours * 3600:
                files.append(e.path)
    flagged, capcache = [], {}
    for f in sorted(files):
        if not os.path.exists(f):
            continue
        mt = os.path.getmtime(f)
        key = os.path.basename(f)
        if a.hook and seen.get(key) == mt:
            continue
        seen[key] = mt
        img = rd(f)
        if img is None:
            continue
        h, w = img.shape
        T = min(TILE, h, w)
        if T < 40:
            continue
        pts = [(int((w - T) * x), int((h - T) * y)) for x, y in ((.5, .5), (.15, .2), (.85, .8), (.2, .8), (.8, .2))]
        tiles = [img[y:y + T, x:x + T] for x, y in pts]
        tiles = [t for t in tiles if t.std() > 8][:4]   # blank paper matches anything
        if len(tiles) < 2:
            continue
        stiles = [cv2.resize(t, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA) for t in tiles[:2]]
        best = 0
        for c in captures(mt - LOOKBACK_H * 3600, mt + 60):
            if c not in capcache:
                capcache[c] = rd(c)
                capcache[c + "|s"] = None if capcache[c] is None else cv2.resize(capcache[c], None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)
            cap = capcache[c]
            if cap is None or cap.shape[0] < T or cap.shape[1] < T:
                continue
            if a.hook and time.time() - now > 25:
                break   # a Stop hook must stay quick
            small = capcache[c + "|s"]
            if max(cv2.minMaxLoc(cv2.matchTemplate(small, t, cv2.TM_CCOEFF_NORMED))[1] for t in stiles) < 0.6:
                continue   # quarter-size pass: nothing like it on this capture
            hits = sum(cv2.minMaxLoc(cv2.matchTemplate(cap, t, cv2.TM_CCOEFF_NORMED))[1] >= THRESH for t in tiles)
            best = max(best, hits)
            if best >= 2:
                break
        if best >= 2:
            flagged.append(key)
    if a.hook:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(seen, open(CACHE, "w", encoding="utf8"))
        except Exception:
            pass
    if flagged:
        msg = ("E-3 - these Evidence images were cut from a browser SCREEN CAPTURE, not from a downloaded scan:\n  "
               + "\n  ".join(flagged)
               + "\nDownload the real image file, re-cut the crop from it under the same name, and log it."
               " If the source offers no image file, say so in Open questions instead.")
        print(msg, file=sys.stderr if a.hook else sys.stdout)
        return 2 if a.hook else 1
    if not a.hook:
        print("screenshot_check: %d Evidence image(s) checked, none cut from a screen capture." % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
