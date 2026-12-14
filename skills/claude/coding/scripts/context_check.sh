#!/usr/bin/env bash
# Best-effort context-usage check for the /coding skill's compact reminder.
#
# Reads this session's own transcript and estimates current context-window
# usage. CLAUDE_CODE_SESSION_ID and the transcript path layout are
# undocumented internals -- if either is missing, or the format has changed,
# this silently no-ops (exit 0, no output) rather than breaking the pipeline.
#
# Usage: context_check.sh [threshold_pct]  (default 30)
# Prints "WARN <pct>" to stdout if usage is at/above the threshold, nothing otherwise.
set -uo pipefail

THRESHOLD="${1:-30}"

[ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || exit 0
TRANSCRIPT="$HOME/.claude/projects/$(pwd | tr '/_' '--')/${CLAUDE_CODE_SESSION_ID}.jsonl"
[ -f "$TRANSCRIPT" ] || exit 0

python3 - "$TRANSCRIPT" "$THRESHOLD" <<'PY' 2>/dev/null
import json, sys

path, threshold = sys.argv[1], float(sys.argv[2])
last_usage = None
try:
    with open(path, "r", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            usage = entry.get("message", {}).get("usage")
            if usage:
                last_usage = usage
except OSError:
    sys.exit(0)

if not last_usage:
    sys.exit(0)

used = sum(last_usage.get(k, 0) for k in
           ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))

# The transcript's recorded model name doesn't reliably indicate 200k vs 1M
# context windows (the [1m] suffix can be dropped), so infer it from the
# numbers instead: a >100% result against 200k means the real window must
# be the 1M variant.
window = 200_000
pct = used / window * 100
if pct > 100:
    window = 1_000_000
    pct = used / window * 100

if pct >= threshold:
    print(f"WARN {pct:.0f}")
PY
