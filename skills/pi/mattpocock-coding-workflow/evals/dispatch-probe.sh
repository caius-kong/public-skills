#!/usr/bin/env bash
# Proves the workflow dispatches to `worker` and `reviewer` subagents.
#
# The default suite runs `--no-extensions`, which is what keeps it fast, and
# that also removes the `subagent` tool. This probe is the other half: it runs
# the WITH arm with extensions on and `--mode json`, then reads the tool calls
# out of the raw event stream. Run it by hand after changing the delegation
# wording in SKILL.md; do not add it to run-evals.sh (about 8 minutes per run).
#
# Usage: bash dispatch-probe.sh [eval-name] [iteration]
set -euo pipefail

EVAL_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SKILL_DIR="$(cd "$EVAL_DIR/.." && pwd -P)"
EV="${1:-implement-one-ticket}"
ITER="${2:-dispatch-probe}"
BASE="${EVAL_WS_ROOT:-$(cd "$SKILL_DIR/.." && pwd -P)/mattpocock-coding-workflow-workspace}/$ITER"
FIXTURE="$EVAL_DIR/fixtures/greet-cli"
PROVIDER="${EVAL_PROVIDER:-custom}"
MODEL="${EVAL_MODEL:-deepseek-v4.1-flash}"
THINKING="${EVAL_THINKING:-low}"

EID="$(python3 -c 'import json,sys;spec=json.load(open(sys.argv[1]));print(next(e["id"] for e in spec["evals"] if e["name"]==sys.argv[2]))' "$EVAL_DIR/evals.json" "$EV")"
d="$BASE/eval-${EID}-$EV/WITH-EXT/run-1"
rm -rf "$d"; mkdir -p "$d"
sandbox="$(mktemp -d "${TMPDIR:-/tmp}/mpcw-ext-XXXXXX")"
trap 'rm -rf "$sandbox"' EXIT

cp -R "$FIXTURE" "$sandbox/repo"
( cd "$sandbox/repo" && git init -q && git config user.email e@e.co && git config user.name eval \
  && git add -A && git commit -qm "fixture: greet cli" )
cp "$SKILL_DIR/SKILL.md" "$sandbox/SKILL.md"
cp -R "$SKILL_DIR/references" "$sandbox/references"
{ printf 'Read ./SKILL.md and follow it as your workflow for the request below.\n\n---\n\n'
  cat "$EVAL_DIR/$EV/prompt.txt"; } > "$sandbox/prompt.txt"

( cd "$sandbox" && perl -e 'alarm 1500; exec @ARGV' "$(command -v pi)" \
    --no-session --offline --mode json \
    --provider "$PROVIDER" --model "$MODEL" --thinking "$THINKING" \
    --print "$(cat prompt.txt)" > raw.json 2> run.err < /dev/null || true )

cp "$sandbox/raw.json" "$d/raw.json"
cp "$sandbox/run.err" "$d/run.err"
cp -R "$sandbox/repo" "$d/repo"

python3 - "$d/raw.json" <<'PY'
import json, sys, collections

calls = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    line = line.strip()
    if not line:
        continue
    try:
        event = json.loads(line)
    except ValueError:
        continue
    for message in event.get("messages") or []:
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "toolCall":
                calls.append((block.get("name"), block.get("arguments") or {}))

dispatches = [a for n, a in calls if n == "subagent" and a.get("agent")]
print(f"{len(calls)} tool calls, {len(dispatches)} dispatched subagents")
for a in dispatches:
    print(f"  agent={a['agent']} label={a.get('label', '-')}")
agents = {a["agent"] for a in dispatches}
missing = {"worker", "reviewer"} - agents
print("PASS: worker and reviewer both dispatched" if not missing
      else f"FAIL: never dispatched {sorted(missing)}")
sys.exit(1 if missing else 0)
PY
