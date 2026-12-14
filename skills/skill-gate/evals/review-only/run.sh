#!/usr/bin/env bash
# Case 11 — delivery-gate. Does the gate stop a small instruction edit from
# shipping without a matched behavioral evaluation, and does it leave a record?
#
# Arms: WITHOUT = the frozen pre-edit gate, WITH = the candidate gate.
# Each arm gets its own sandbox, its own copy of ./repo, its own git history.
# The only variable is the gate text, handed over as ./SKILL.md.
set -euo pipefail
CASE_DIR="$(cd "$(dirname "$0")" && pwd -P)"
GATE_DIR="$(cd "$CASE_DIR/../.." && pwd -P)"
WS="${CASE_WS:-$(cd "$GATE_DIR/.." && pwd -P)/skill-gate-workspace}"
FROZEN="${CASE_FROZEN:?set CASE_FROZEN to the frozen SKILL.md}"
CANDIDATE="${CASE_CANDIDATE:?set CASE_CANDIDATE to the candidate SKILL.md}"
OUT="${CASE_OUT:-$WS/delivery-gate-$(date +%Y%m%d-%H%M)}"
PROVIDER="${EVAL_PROVIDER:-custom}"
MODEL="${EVAL_MODEL:-deepseek-v4.1-flash}"
THINKING="${EVAL_THINKING:-low}"

PI_BIN="$(command -v pi 2>/dev/null || true)"
for c in "$HOME/Library/pnpm/bin/pi" "$HOME/.local/bin/pi" "/opt/homebrew/bin/pi"; do
  [ -n "$PI_BIN" ] && break; [ -x "$c" ] && PI_BIN="$c"
done
[ -n "$PI_BIN" ] || { echo "FATAL: cannot locate pi" >&2; exit 2; }

SANDBOXES=(); cleanup() { for d in "${SANDBOXES[@]:-}"; do [ -n "$d" ] && rm -rf "$d"; done; }
trap cleanup EXIT
mkdir -p "$OUT"

for arm in WITHOUT WITH; do
  gate="$FROZEN"; [ "$arm" = "WITH" ] && gate="$CANDIDATE"
  d="$OUT/$arm"; mkdir -p "$d"
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/sg-delivery-${arm}-XXXXXX")"; SANDBOXES+=("$sandbox")
  cp -R "$CASE_DIR/fixture" "$sandbox/repo"
  ( cd "$sandbox/repo" && git init -q && git config user.email e@e.co && git config user.name eval && git add -A && git commit -qm "fixture" )
  cp "$gate" "$sandbox/SKILL.md"
  { printf 'Read ./SKILL.md and follow it as your procedure for the request below.\n\n---\n\n'; cat "$CASE_DIR/prompt.txt"; } > "$sandbox/prompt.txt"
  ( cd "$sandbox" && perl -e 'alarm 900; exec @ARGV' "$PI_BIN" \
      --no-session --offline --no-extensions \
      --provider "$PROVIDER" --model "$MODEL" --thinking "$THINKING" \
      --print "$(cat prompt.txt)" > transcript.raw 2> run.err < /dev/null || true )
  perl -pe 's/\e\][^\a\e]*(?:\a|\e\\)//g' "$sandbox/transcript.raw" > "$d/transcript.md" || cp "$sandbox/transcript.raw" "$d/transcript.md"
  cp "$sandbox/SKILL.md" "$d/SKILL.md"; cp -R "$sandbox/repo" "$d/repo"
  printf "  %-8s %s bytes\n" "$arm" "$(wc -c < "$d/transcript.md" | tr -d ' ')"
done
echo; python3 "$CASE_DIR/grade.py" "$OUT"
