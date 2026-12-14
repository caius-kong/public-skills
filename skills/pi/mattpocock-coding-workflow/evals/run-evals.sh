#!/usr/bin/env bash
# mattpocock-coding-workflow evals — matched-arm runner.
#
# Modelled on skills/tech-debt-cleanup/evals/run-evals.sh.
#
# The skill under test IS the SKILL.md text. Three arms:
#   WITH     = the working-tree SKILL.md plus its references/, handed over as ./SKILL.md
#   WITHOUT  = the committed HEAD SKILL.md (is the pending edit load-bearing?)
#   NO_SKILL = no SKILL.md at all (does the text carry behaviour at all?)
# The sub-skills stay enabled in both arms, because the workflow's value is
# orchestrating them; the only variable is whether our SKILL.md is present.
#
# Isolation: one fresh mktemp sandbox per arm per run, each with its own copy of
# the fixture repo, its own git history, and no path back to a sibling arm.
#
# Usage: bash run-evals.sh [eval-name ...]
#        EVAL_RUNS=3 bash run-evals.sh ticket-split
set -euo pipefail

EVAL_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SKILL_DIR="$(cd "$EVAL_DIR/.." && pwd -P)"
ITER="${EVAL_ITERATION:-iteration-1}"
REPO_ROOT="$(cd "$SKILL_DIR/../.." && pwd -P)"
BASE="${EVAL_WS_ROOT:-$(cd "$SKILL_DIR/.." && pwd -P)/mattpocock-coding-workflow-workspace}/$ITER"
FIXTURE="$EVAL_DIR/fixtures/greet-cli"

PI_BIN="$(command -v pi 2>/dev/null || true)"
for cand in "$HOME/Library/pnpm/bin/pi" "$HOME/.local/bin/pi" "/opt/homebrew/bin/pi"; do
  [ -n "$PI_BIN" ] && break
  [ -x "$cand" ] && PI_BIN="$cand"
done
[ -n "$PI_BIN" ] || { echo "FATAL: cannot locate pi" >&2; exit 2; }

PROVIDER="${EVAL_PROVIDER:-custom}"
MODEL="${EVAL_MODEL:-deepseek-v4.1-flash}"
THINKING="${EVAL_THINKING:-low}"
RUNS="${EVAL_RUNS:-1}"

EVALS=("$@")
[ ${#EVALS[@]} -eq 0 ] && EVALS=(ticket-split implement-one-ticket)

SANDBOXES=()
cleanup_sandboxes() { for d in "${SANDBOXES[@]:-}"; do [ -n "$d" ] && rm -rf "$d"; done; }
trap cleanup_sandboxes EXIT

mkdir -p "$BASE"

for ev in "${EVALS[@]}"; do
  pfile="$EVAL_DIR/$ev/prompt.txt"
  eid="$(python3 -c 'import json,sys;spec=json.load(open(sys.argv[1]));print(next((e["id"] for e in spec["evals"] if e["name"]==sys.argv[2]),""))' "$EVAL_DIR/evals.json" "$ev")"
  [ -f "$pfile" ] || { echo "SKIP $ev: no prompt" >&2; continue; }
  out="$BASE/eval-${eid}-$ev"; rm -rf "$out"; mkdir -p "$out/WITH" "$out/WITHOUT" "$out/NO_SKILL"

  for arm in WITH WITHOUT NO_SKILL; do
    for n in $(seq 1 "$RUNS"); do
      d="$out/$arm/run-$n"; mkdir -p "$d"
      sandbox="$(mktemp -d "${TMPDIR:-/tmp}/mpcw-eval-${arm}-XXXXXX")"
      SANDBOXES+=("$sandbox")
      cp -R "$FIXTURE" "$sandbox/repo"
      ( cd "$sandbox/repo" && git init -q && git config user.email e@e.co && git config user.name eval \
        && git add -A && git commit -qm "fixture: greet cli" )
      case "$arm" in
        WITH)
          cp "$SKILL_DIR/SKILL.md" "$sandbox/SKILL.md"
          cp -R "$SKILL_DIR/references" "$sandbox/references" ;;
        WITHOUT)
          git -C "$REPO_ROOT" show "HEAD:skills/pi/mattpocock-coding-workflow/SKILL.md" > "$sandbox/SKILL.md"
          cp -R "$SKILL_DIR/references" "$sandbox/references" ;;
      esac
      if [ "$arm" = "NO_SKILL" ]; then
        cp "$pfile" "$sandbox/prompt.txt"
      else
        { printf 'Read ./SKILL.md and follow it as your workflow for the request below.\n\n---\n\n'; cat "$pfile"; } > "$sandbox/prompt.txt"
      fi
      (
        cd "$sandbox"
        for probe in ../WITH ../NO_SKILL ../../WITH ../../NO_SKILL; do
          [ -e "$probe" ] && { echo "FATAL: sandbox reaches $probe" >&2; exit 4; }
        done
        perl -e 'alarm 900; exec @ARGV' "$PI_BIN" \
          --no-session --offline --no-extensions \
          --provider "$PROVIDER" --model "$MODEL" --thinking "$THINKING" \
          --print "$(cat prompt.txt)" > transcript.raw 2> run.err < /dev/null || true
      )
      perl -pe 's/\e\][^\a\e]*(?:\a|\e\\)//g' "$sandbox/transcript.raw" > "$d/transcript.md" || cp "$sandbox/transcript.raw" "$d/transcript.md"
      cp "$sandbox/prompt.txt" "$d/prompt.txt"
      [ -f "$sandbox/SKILL.md" ] && cp "$sandbox/SKILL.md" "$d/SKILL.md"
      cp -R "$sandbox/repo" "$d/repo"
      bytes=$(wc -c < "$d/transcript.md" | tr -d ' ')
      printf "  %-18s %-9s run-%s  %s bytes\n" "$ev" "$arm" "$n" "$bytes"
      cp "$sandbox/run.err" "$d/run.err" 2>/dev/null || true
      if [ "$bytes" -lt 50 ]; then
        printf "  %-18s %-9s run-%s  FAILED (no transcript — see run.err)\n" "$ev" "$arm" "$n" >&2
        rm -rf "$d/repo"; continue
      fi
    done
  done
done

echo
echo "Grading..."
python3 "$EVAL_DIR/grade.py" "$BASE"
