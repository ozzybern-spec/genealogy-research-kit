"""Shared by the hooks: read the event, find the kit's scripts, keep small state files."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import kit


def event():
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def on(name):
    return bool(kit.config()["hooks"].get(name, True))


def state(name):
    return os.path.join(kit.work_dir("state"), name)


def load_state(name):
    try:
        with open(state(name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(name, value):
    with open(state(name), "w", encoding="utf-8") as f:
        json.dump(value, f)


def context(hook_event, text):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": hook_event, "additionalContext": text}}))
