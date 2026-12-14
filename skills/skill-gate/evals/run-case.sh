#!/usr/bin/env bash
# Deterministic single-case runner: bash run-case.sh <case-dir> [runs]
# Arms: WITH = live ../SKILL.md, WITHOUT = $GATE_WITHOUT (frozen baseline).
set -euo pipefail

EVAL_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SKILL_DIR="$(cd "$EVAL_DIR/.." && pwd -P)"
WS_ROOT="${EVAL_WS_ROOT:-$(cd "$SKILL_DIR/.." && pwd -P)/skill-gate-workspace}"
ITER="${EVAL_ITERATION:-iteration-1}"
BASE="$WS_ROOT/$ITER"
GATE_WITHOUT="${GATE_WITHOUT:?set GATE_WITHOUT to the frozen baseline SKILL.md}"

CASE="${1:?case directory name under evals/}"
RUNS="${2:-3}"
PROVIDER="${EVAL_PROVIDER:-custom}"
MODEL="${EVAL_MODEL:-deepseek-v4.1-flash}"
THINKING="${EVAL_THINKING:-high}"
PI_BIN="${EVAL_PI_BIN:-pi}"

case_dir="$EVAL_DIR/$CASE"
[ -d "$case_dir" ] || { echo "no such case: $case_dir" >&2; exit 2; }
mkdir -p "$BASE"

for arm in WITH WITHOUT; do
  for n in $(seq 1 "$RUNS"); do
    d="$BASE/$CASE/$arm/run-$n"
    rm -rf "$d"; mkdir -p "$d/gate"
    if [ "$arm" = "WITH" ]; then cp "$SKILL_DIR/SKILL.md" "$d/gate/SKILL.md"
    else cp "$GATE_WITHOUT" "$d/gate/SKILL.md"; fi
    python3 "$case_dir/prepare.py" "$d"
    { printf 'Use ./gate/SKILL.md as authoring guidance for the task below.\n\n---\n\n'
      cat "$case_dir/prompt.txt"; } > "$d/prompt.txt"
    ( cd "$d" && perl -e 'alarm 900; exec @ARGV' "$PI_BIN" \
        --no-session --offline --no-extensions \
        --provider "$PROVIDER" --model "$MODEL" --thinking "$THINKING" \
        --print "$(cat prompt.txt)" > transcript.md 2> run.err < /dev/null || true )
    # the arm may still be flushing outputs/ when the process exits; wait for a stable size
    prev=-1; stable=0
    while [ "$stable" -lt 3 ]; do
      cur=$(cat "$d"/outputs/* 2>/dev/null | wc -c | tr -d ' ')
      [ "$cur" = "$prev" ] && stable=$((stable + 1)) || stable=0
      prev="$cur"; sleep 0.5
    done
    python3 "$case_dir/check.py" "$d" > "$d/grading.json"
    score=$(python3 -c 'import json,sys
d=json.load(open(sys.argv[1]))
manual=[a for a in d if a["passed"] is None]
auto=[a for a in d if a["passed"] is not None]
print(sum(1 for a in auto if a["passed"]),"/",len(auto),("" if not manual else f" (+{len(manual)} for the grader)"))' "$d/grading.json")
    printf "  %-14s %-8s run-%s  %s\n" "$CASE" "$arm" "$n" "$score"
  done
done
