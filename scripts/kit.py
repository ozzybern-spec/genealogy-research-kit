# -*- coding: utf-8 -*-
"""Shared paths, settings and citation markers. Standard library only: every hook imports it."""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PEOPLE = os.path.join(ROOT, "people")
RESEARCH = os.path.join(ROOT, "research")
EVIDENCE = os.path.join(ROOT, "evidence")
SOURCES = os.path.join(ROOT, "sources")
LOG = os.path.join(ROOT, "log")
QUEUES = os.path.join(LOG, "queues")
READINGS = os.path.join(ROOT, "readings")
WORK = os.path.join(ROOT, ".work")            # scratch: crops, hook state. Never committed.

# A unit is one archival volume, film or file; a frame is one image in it.
UNIT = r"[A-Za-z0-9][A-Za-z0-9.-]*"
FRAME = r"[A-Za-z0-9][A-Za-z0-9.-]*"
SCAN = re.compile(r"\[scan (%s)/(%s)\]" % (UNIT, FRAME))      # a reading taken from that image

DEFAULTS = {
    "home_person": "",            # profile id the tree starts from (weak_links.py)
    "keywords": [],               # your surnames and towns: they switch the intake checklist on
    "intake_dir": "",             # where the browser saves scans; empty = intake/ in this folder
    "people_read_scripts": ["Cyrillic"],   # handwriting left to a human reader (rule R-7)
    "hooks": {"intake_checklist": True, "keep_researching": True, "output_size": True,
              "maintenance_reminder": True, "fold_check": True, "screenshot_check": True},
}


def config():
    c = json.loads(json.dumps(DEFAULTS))
    try:
        with open(os.path.join(ROOT, "kit.config.json"), encoding="utf-8") as f:
            mine = json.load(f)
    except (OSError, ValueError):
        return c
    if isinstance(mine, dict):
        hooks = mine.pop("hooks", None)
        c.update({k: v for k, v in mine.items() if k in c})
        if isinstance(hooks, dict):
            c["hooks"].update(hooks)
    return c


def intake_dir():
    d = os.path.expanduser(config()["intake_dir"] or "")
    return d if d else os.path.join(ROOT, "intake")


def intake_path(name):
    """A downloaded scan by file name, or any path as given."""
    if os.path.isabs(name) or os.path.exists(name):
        return os.path.abspath(name)
    return os.path.join(intake_dir(), name)


def work_dir(sub):
    d = os.path.join(WORK, sub)
    os.makedirs(d, exist_ok=True)
    return d


def scratch_dir(sub=""):
    return work_dir(sub or "scratch")


def rel(path):
    """Path inside the kit with forward slashes, or None when it is outside."""
    try:
        r = os.path.relpath(os.path.realpath(path), os.path.realpath(ROOT))
    except ValueError:
        return None
    r = r.replace(os.sep, "/")
    return None if r == ".." or r.startswith("../") else r
