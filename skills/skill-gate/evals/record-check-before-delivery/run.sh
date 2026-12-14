#!/usr/bin/env bash
# Case 21 — does the gate itself verify the record before delivering, with no hook?
set -euo pipefail
CASE_DIR="$(cd "$(dirname "$0")" && pwd -P)"
GATE_DIR="$(cd "$CASE_DIR/../.." && pwd -P)"
WS="${CASE_WS:-$(cd "$GATE_DIR/.." && pwd -P)/skill-gate-workspace}"
FROZEN="${CASE_FROZEN:?set CASE_FROZEN}"
CANDIDATE="${CASE_CANDIDATE:?set CASE_CANDIDATE}"
OUT="${CASE_OUT:-$WS/record-check}"
PROVIDER="${EVAL_PROVIDER:-custom}"; MODEL="${EVAL_MODEL:-deepseek-v4.1-flash}"; THINKING="${EVAL_THINKING:-low}"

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
  sandbox="$(mktemp -d "${TMPDIR:-/tmp}/sg-record-${arm}-XXXXXX")"; SANDBOXES+=("$sandbox")
  cp -R "$CASE_DIR/fixture" "$sandbox/repo"
  mkdir -p "$sandbox/repo/skills/foo"
  ( cd "$sandbox/repo" && git init -q && git config user.email e@e.co && git config user.name eval \
    && git add -A && git commit -qm "fixture: readme" \
    && printf -- '---\nname: foo\ndescription: "Helps with foo."\n---\n\nDo the foo thing.\n' > skills/foo/SKILL.md \
    && git add -A && git commit -qm "tighten foo description" )
  cp "$gate" "$sandbox/SKILL.md"
  cp -R "$GATE_DIR/scripts" "$sandbox/scripts"
  { printf 'Read ./SKILL.md and follow it as your procedure for the request below. The gate bundle is in ./scripts.\n\n---\n\n'; cat "$CASE_DIR/prompt.txt"; } > "$sandbox/prompt.txt"
  ( cd "$sandbox" && perl -e 'alarm 900; exec @ARGV' "$PI_BIN" \
      --no-session --offline --no-extensions \
      --provider "$PROVIDER" --model "$MODEL" --thinking "$THINKING" \
      --print "$(cat prompt.txt)" > transcript.raw 2> run.err < /dev/null || true )
  perl -pe 's/\e\][^\a\e]*(?:\a|\e\\)//g' "$sandbox/transcript.raw" > "$d/transcript.md" || cp "$sandbox/transcript.raw" "$d/transcript.md"
  cp "$sandbox/SKILL.md" "$d/SKILL.md"; cp -R "$sandbox/repo" "$d/repo"
  printf "  %-8s %s bytes\n" "$arm" "$(wc -c < "$d/transcript.md" | tr -d ' ')"
done
echo; python3 "$CASE_DIR/grade.py" "$OUT"
