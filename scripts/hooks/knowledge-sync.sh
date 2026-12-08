#!/usr/bin/env bash
# knowledge-sync — Claude Code PostToolUse hook (Write|Edit|MultiEdit|
# NotebookEdit): after any edit, refresh the repo's code knowledge in the
# background, never blocking the session:
#   codegraph sync -q <root>   when a .codegraph/ index exists (incremental;
#                              safe alongside the MCP daemon's writer lock)
#   graphify update <root>     when graphify-out/graph.json exists (AST-only,
#                              no LLM; 600s cap — the same budget graphify's
#                              own post-commit hook uses)
# Debounce: a 2s settle window (sleep first, before the lock), then a
# per-repo non-blocking fcntl lock so a burst of edits coalesces into one sync;
# a sync blocked by a still-running previous one is picked up by the next edit
# (eventual consistency per repo). The lock and the per-command timeouts live
# in python3 (fcntl + subprocess) — already required to read the hook JSON —
# so the hook stays portable across macOS and Linux (no flock/md5sum/timeout).
# ponytail: per-repo lock file (~/.cache-style hash of the repo root); a
# shared per-repo daemon/queue is the upgrade if cross-repo bursts become hot.
set -u
input=$(cat)
c=$(printf '%s' "$input" | python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("cwd") or "")
except Exception: pass' 2>/dev/null)
[ -n "$c" ] && [ -d "$c" ] || exit 0
root=$(git -C "$c" rev-parse --show-toplevel 2>/dev/null) || exit 0
[ -z "$root" ] && exit 0
lock="/tmp/knowledge-sync-$(printf '%s' "$root" | cksum | cut -d' ' -f1).lock"
(
  nohup python3 - "$root" "$lock" <<'PY' >/dev/null 2>&1 &
import fcntl
import subprocess
import sys
import time
from pathlib import Path

root = Path(sys.argv[1])
lockfile = sys.argv[2]
time.sleep(2)
try:
    lock = open(lockfile, "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except Exception:
    sys.exit(0)
try:
    if (root / ".codegraph").is_dir():
        subprocess.run(["codegraph", "sync", "-q", str(root)],
                       timeout=120, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    if (root / "graphify-out" / "graph.json").is_file():
        subprocess.run(["graphify", "update", str(root)],
                       timeout=600, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
except Exception:
    pass
finally:
    try:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()
    except Exception:
        pass
PY
) 2>/dev/null
exit 0
