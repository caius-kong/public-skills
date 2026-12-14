#!/usr/bin/env bash
# test-hook-chaining.sh — deterministic regression test for the chaining contract.
#
# Contract under test (the five global hooks):
#   1. repo-local hook AND the global check both run when a repo-local hook exists
#   2. a failing repo-local hook is not enough: the global scan still runs, and the
#      operation still fails
#   3. a failing global side also fails the operation even when the local hook passes
#   4. a repo-local hook byte-identical to the global one does not recurse
#   5. pre-push ref lines on stdin reach both the scan and the repo-local hook
#   6. secret-scan-hooks.override=true keeps its meaning: global side only
#
# Fully isolated: fake $HOME (so a fake global config, fake hooks dir and fake
# scanners in $HOME/.local/bin), temp repos only. Nothing real is touched.
#
# Run: bash scripts/test-hook-chaining.sh
#   HOOKS_SRC=<dir> points the suite at another hooks directory (used to prove
#   the suite fails on the pre-chaining hooks).
set -uo pipefail

# GNU timeout is not on stock macOS: run without it rather than fail the suite.
with_timeout() { # seconds command...
  local secs="$1"; shift
  if command -v timeout >/dev/null 2>&1; then timeout "$secs" "$@"; else "$@"; fi
}

SRC="${HOOKS_SRC:-$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)}"
ROOT="$(mktemp -d "${TMPDIR:-/tmp}/pi-hookchain.XXXXXX")" || exit 1
trap 'rm -rf "$ROOT"' EXIT

export HOME="$ROOT/home"
GH="$HOME/.git-hooks-global"
BIN="$HOME/.local/bin"
export FAKE_LOG="$ROOT/log"
export MARK="$ROOT/local-marker"
ZERO=0000000000000000000000000000000000000000
PASS=0
FAIL=0
SKIP=0

ok()  { PASS=$((PASS + 1)); printf '  ok   %s\n' "$1"; }
no()  { FAIL=$((FAIL + 1)); printf '  FAIL %s\n' "$1"; }
assert_eq()   { if [ "$1" = "$2" ]; then ok "$3"; else no "$3 (expected [$1], got [$2])"; fi; }
assert_zero() { if [ "$1" -eq 0 ]; then ok "$2"; else no "$2 (exit $1)"; fi; }
assert_nonzero() { if [ "$1" -ne 0 ]; then ok "$2"; else no "$2 (exit 0)"; fi; }
assert_grep() { if grep -q -- "$1" "$2" 2>/dev/null; then ok "$3"; else no "$3 (no [$1] in ${2##*/})"; fi; }
assert_nogrep() { if grep -q -- "$1" "$2" 2>/dev/null; then no "$3 (found [$1] in ${2##*/})"; else ok "$3"; fi; }
assert_count() { # pattern file n label
  local got
  got=$(grep -c -- "$1" "$2" 2>/dev/null || true)
  assert_eq "$3" "${got:-0}" "$4"
}

mkdir -p "$GH" "$BIN" "$FAKE_LOG"

# --- fake scanners: log every call, exit with a per-test scripted status ---
mkdir -p "$BIN"
for t in git-secrets gitleaks betterleaks pre-commit; do
  cat > "$BIN/$t" <<'FAKE'
#!/usr/bin/env bash
name="$(basename "$0")"
printf '%s %s\n' "$name" "$*" >> "$FAKE_LOG/calls.log"
var="FAKE_$(printf '%s' "$name" | tr 'a-z-' 'A-Z_')_EXIT"
eval "code=\${$var:-0}"
exit "$code"
FAKE
  chmod +x "$BIN/$t"
done

# --- install the hooks under test the way setup-hooks.sh does (copy to a
#     stable dir + point global core.hooksPath at it) ---
for h in pre-commit pre-merge-commit commit-msg prepare-commit-msg pre-push; do
  [ -f "$SRC/$h" ] || { printf 'missing hook: %s\n' "$SRC/$h" >&2; exit 1; }
  cp "$SRC/$h" "$GH/$h"
  chmod +x "$GH/$h"
done
git config --global core.hooksPath "$GH"
git config --global user.email hookchain@test.invalid
git config --global user.name "hook chain test"
git config --global init.defaultBranch main

new_repo() { # dir-name → prints repo path (initialised, nothing committed)
  local d="$ROOT/$1"
  git init -q "$d"
  printf 'a\n' > "$d/a.txt"
  git -C "$d" add a.txt
  printf '%s' "$d"
}

add_local() { # repo hookname body
  printf '#!/usr/bin/env bash\n%s\n' "$3" > "$1/.git/hooks/$2"
  chmod +x "$1/.git/hooks/$2"
}

reset_state() { : > "$FAKE_LOG/calls.log"; : > "$MARK"; unset FAKE_GIT_SECRETS_EXIT FAKE_GITLEAKS_EXIT FAKE_BETTERLEAKS_EXIT FAKE_PRE_COMMIT_EXIT; }

printf 'hooks under test: %s\n' "$SRC"

# ---- 1. both sides run on a commit (pre-commit, commit-msg, prepare-commit-msg)
reset_state
r=$(new_repo t1)
add_local "$r" pre-commit      'echo local-pre-commit >> "$MARK"; echo local-pre-commit >> "$FAKE_LOG/calls.log"'
add_local "$r" commit-msg      'echo local-commit-msg >> "$MARK"'
add_local "$r" prepare-commit-msg 'echo local-prepare-commit-msg >> "$MARK"'
( cd "$r" && git commit -qm c1 ) 2>/dev/null
rc=$?
assert_zero "$rc" "commit with a passing local hook succeeds"
assert_grep 'local-pre-commit'      "$MARK" "local pre-commit ran"
assert_grep 'local-commit-msg'      "$MARK" "local commit-msg ran"
assert_grep 'local-prepare-commit-msg' "$MARK" "local prepare-commit-msg ran"
assert_grep '^betterleaks '          "$FAKE_LOG/calls.log" "global scan ran alongside the local hooks"
assert_eq "local-pre-commit" "$(grep -A1 '^betterleaks git --pre-commit' "$FAKE_LOG/calls.log" | tail -n 1)" "the local pre-commit hook ran right after the global scan (documented order)"

# ---- 2. a failing local hook does not stop the global scan, and fails the commit
reset_state
r=$(new_repo t2)
add_local "$r" pre-commit 'echo local-pre-commit >> "$MARK"; exit 7'
( cd "$r" && git commit -qm c2 ) 2>/dev/null
rc=$?
assert_nonzero "$rc" "commit blocked by the failing local hook"
assert_grep 'local-pre-commit' "$MARK" "local pre-commit ran"
assert_grep '^betterleaks '    "$FAKE_LOG/calls.log" "global scan still ran after the local hook failed"
( cd "$r" && git rev-parse --verify HEAD >/dev/null 2>&1 )
assert_nonzero "$?" "no commit object was created"

# ---- 3. a failing global side fails the commit even when the local hook passes
reset_state
r=$(new_repo t3)
add_local "$r" pre-commit 'echo local-pre-commit >> "$MARK"'
( cd "$r" && FAKE_BETTERLEAKS_EXIT=1 git commit -qm c3 ) 2>/dev/null
rc=$?
assert_nonzero "$rc" "commit blocked by the global scan"
assert_grep 'local-pre-commit' "$MARK" "local hook still ran when the global side failed"

# ---- 4. a local hook that is a byte copy of the global hook must not recurse
reset_state
r=$(new_repo t4)
cp "$GH/pre-commit" "$r/.git/hooks/pre-commit"
chmod +x "$r/.git/hooks/pre-commit"
( cd "$r" && with_timeout 30 git commit -qm c4 ) 2>/dev/null
rc=$?
assert_zero "$rc" "self-copy local hook: commit succeeds (no recursion)"
assert_count '^betterleaks ' "$FAKE_LOG/calls.log" 1 "self-copy local hook: global scan ran exactly once"

# ---- 5. pre-push: stdin ref lines reach both sides
reset_state
r=$(new_repo t5)
( cd "$r" && git commit -qm c5 ) 2>/dev/null   # no local hooks yet
head_sha=$(git -C "$r" rev-parse HEAD)
add_local "$r" pre-push 'cat >> "$MARK.prepush-stdin"; printf "%s\n" "$*" >> "$MARK.prepush-args"'
reset_state   # ignore the scans from the repo setup commit above
refs="refs/heads/main $head_sha refs/heads/main $ZERO"
( cd "$r" && printf '%s\n' "$refs" | with_timeout 30 "$GH/pre-push" origin file:///dev/null ) 2>/dev/null
rc=$?
assert_zero "$rc" "pre-push with a passing local hook succeeds"
assert_eq "$refs" "$(cat "$MARK.prepush-stdin" 2>/dev/null)" "local pre-push received the ref lines on stdin"
assert_eq "origin file:///dev/null" "$(cat "$MARK.prepush-args" 2>/dev/null)" "local pre-push received the hook arguments"
assert_grep "log-opts=$head_sha" "$FAKE_LOG/calls.log" "global pre-push scan used the same ref lines"

# ---- 6. pre-push: a failing local hook does not stop the scan, and fails the push
reset_state
r=$(new_repo t6)
( cd "$r" && git commit -qm c6 ) 2>/dev/null
head_sha=$(git -C "$r" rev-parse HEAD)
add_local "$r" pre-push 'cat > /dev/null; exit 3'
reset_state   # ignore the scans from the repo setup commit above
( cd "$r" && printf 'refs/heads/main %s refs/heads/main %s\n' "$head_sha" "$ZERO" \
    | with_timeout 30 "$GH/pre-push" origin file:///dev/null ) 2>/dev/null
rc=$?
assert_nonzero "$rc" "push blocked by the failing local pre-push"
assert_grep "log-opts=$head_sha" "$FAKE_LOG/calls.log" "global pre-push scan still ran after the local hook failed"

# ---- 7. pre-merge-commit: both sides run
reset_state
r=$(new_repo t7)
( cd "$r" && git commit -qm base && git checkout -q -b side && printf 'b\n' >> a.txt && git commit -qam side && git checkout -q main ) 2>/dev/null
# a local pre-commit is installed too, so any scan seen during the merge can only
# come from the pre-merge-commit chain (git-merge also runs pre-commit)
add_local "$r" pre-commit 'echo local-pre-commit-merge >> "$MARK"'
add_local "$r" pre-merge-commit 'echo local-pre-merge-commit >> "$MARK"'
reset_state   # ignore the scans from the repo setup commits above
( cd "$r" && git merge --no-ff -m merged side ) >/dev/null 2>&1
rc=$?
assert_zero "$rc" "merge commit succeeds"
assert_grep 'local-pre-merge-commit' "$MARK" "local pre-merge-commit ran"
assert_grep '^betterleaks ' "$FAKE_LOG/calls.log" "global scan ran during the merge"

# ---- 8. override=true keeps its meaning: global side only, no local hook
reset_state
r=$(new_repo t8)
add_local "$r" pre-commit 'echo local-pre-commit >> "$MARK"'
git config --global secret-scan-hooks.override true
( cd "$r" && git commit -qm c8 ) 2>/dev/null
rc=$?
git config --global --unset secret-scan-hooks.override
assert_zero "$rc" "commit succeeds under override=true"
assert_nogrep 'local-pre-commit' "$MARK" "override=true skips the repo-local hook"
assert_grep '^betterleaks ' "$FAKE_LOG/calls.log" "override=true still runs the global scan"

# ---- 9. preflight (--check) survives a repo with no hooks directory
# Skipped when HOOKS_SRC points elsewhere: the preflight belongs to this source
# tree, and an installed hooks directory carries its own copy of the script.
SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
if [ "$SRC/setup-hooks.sh" -ef "$SELF_DIR/setup-hooks.sh" ]; then
# Under `set -euo pipefail` a failing `ls` aborted the whole scan silently: the
# run ended at exit 1 with no repository line and no message.
r=$(new_repo t9)
rm -rf "$r/.git/hooks"
"$SRC/setup-hooks.sh" --check "$r" > "$FAKE_LOG/check.out" 2>&1
rc=$?
assert_zero "$rc" "--check survives a repo with no .git/hooks"
assert_grep '未发现本地 core.hooksPath 覆盖' "$FAKE_LOG/check.out" "--check still prints its verdict"

# ---- 10. preflight does not count backups as active local hooks
r=$(new_repo t10)
add_local "$r" pre-commit 'true'
printf '#!/bin/sh\ntrue\n' > "$r/.git/hooks/pre-push.bak-20260101"
chmod +x "$r/.git/hooks/pre-push.bak-20260101"
"$SRC/setup-hooks.sh" --check "$r" > "$FAKE_LOG/check2.out" 2>&1
assert_grep '有本地 hooks(pre-commit)' "$FAKE_LOG/check2.out" "a real local hook is reported"
assert_nogrep 'pre-push.bak' "$FAKE_LOG/check2.out" "a .bak file is not reported as a local hook"
# ---- 11. a symlinked hooks directory is followed, not reported as a hook
r=$(new_repo t11)
realdir=$(mktemp -d "$ROOT/hooks.XXXX") || exit 1
printf '#!/bin/sh\ntrue\n' > "$realdir/pre-commit"
chmod +x "$realdir/pre-commit"
rm -rf "$r/.git/hooks"
ln -s "$realdir" "$r/.git/hooks"
"$SRC/setup-hooks.sh" --check "$r" > "$FAKE_LOG/check3.out" 2>&1
assert_grep '有本地 hooks(pre-commit)' "$FAKE_LOG/check3.out" "a symlinked hooks directory is followed"
assert_nogrep 'hooks(hooks)' "$FAKE_LOG/check3.out" "the hooks directory itself is not listed as a hook"
else
  SKIP=$((SKIP + 1))
  echo "  skip preflight sections 9-11: SRC=$SRC is not this script's directory"
fi


printf '\n%d passed, %d failed' "$PASS" "$FAIL"
[ "$SKIP" -gt 0 ] && printf ', %d section group(s) skipped' "$SKIP"
printf '\n' 
[ "$FAIL" -eq 0 ]
