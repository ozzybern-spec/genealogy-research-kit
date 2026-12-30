#!/bin/sh
# Starts one hook on Windows (Git Bash), macOS, Linux or a cloud session.
# A missing script or a missing Python must never block a message, so both exit 0.
here=$(cd "$(dirname "$0")" && pwd) || exit 0
hook="$here/$1.py"
[ -f "$hook" ] || exit 0
PYTHONUTF8=1; PYTHONIOENCODING=utf-8; PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8 PYTHONIOENCODING PYTHONDONTWRITEBYTECODE
for py in python3 python py; do
  if command -v "$py" >/dev/null 2>&1 &&
     "$py" -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
    exec "$py" "$hook"
  fi
done
[ "$1" = session_start ] && echo "SETUP PROBLEM: Python 3.9 or newer was not found, so none of this kit's checks are running. Tell the user before any research."
exit 0
