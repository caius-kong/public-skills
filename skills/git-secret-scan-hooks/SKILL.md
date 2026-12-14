---
name: git-secret-scan-hooks
description: >-
  Operating capability for Git secret scanning on this machine. Can (a) set up a
  global secret-scanning guard by pointing core.hooksPath at a shared hooks dir that
  runs git-secrets + gitleaks + betterleaks on every repo's commit/push; (b) audit
  which repos are protected and which have a repo-local core.hooksPath override (the
  only bypass); (c) diagnose why a commit wasn't blocked; (d) repair a broken or partial
  setup. Use whenever the user asks to configure git security hooks, scan commits
  for leaked keys, set up a new Mac with secret scanning, wonders why a commit
  wasn't blocked, wants to know which repos are protected, or says anything like
  "配一下全局密钥扫描", "git 提交怎么没拦截", "新 Mac 上装密钥扫描", "为什么这个 token 被提交了".
  Some operations (setup/repair) install software and change global git config —
  MUST ask the user for confirmation before doing anything; read-only audit is always
  the safe first step. See README.md for design context; this file is the operating workflow.
disable-model-invocation: true
---

# Git Secret Scanning (via core.hooksPath)

Set up a **global secret-scanning guard**: `core.hooksPath` points at a shared
hooks dir so every repo (existing + new) scans commits/pushes for secrets. The
global hook **chains** the repo's own hook of the same name instead of replacing
it: the global scan still runs in repos that have hooks of their own, the
repo-local hook still runs, and a failure on either side blocks the operation.

## Behavior (what the installed hooks do per phase)

Every phase runs both sides — the global check first, then the repo-local hook of
the same name.

- **pre-commit**: the trio (`git-secrets` → `gitleaks` → `betterleaks`), or
  `pre-commit run` when the repo has `.pre-commit-config.yaml` (delegate; the
  framework checks the staged set itself) → then the repo-local `pre-commit`
- **pre-merge-commit**: the same two sides; git does not always run `pre-commit`
  for a merge, so without this phase a merge could reach the repo unscanned
- **commit-msg / prepare-commit-msg**: `git-secrets` → then the repo-local hook
- **pre-push**: scan the pushed range with `betterleaks` (fallback `gitleaks`) →
  then the repo-local hook; the ref lines git passes on stdin are buffered so
  both sides receive them
- **Override switch**: `git config --global secret-scan-hooks.override true`
  skips repo-local hooks entirely (global side only; it never disables the scan)
- **Idempotence guard**: a repo-local hook byte-identical to the global hook is
  skipped — that self-copy would otherwise recurse into the global hook

## ⚠️ Hard guardrails (violating these fails the task)

> setup/install installs software (brew) and changes global git config
> (`core.hooksPath`, `[secrets]`) and copies hooks to `~/.git-hooks-global`. All
> of the following are mandatory:

1. **Only read-only preflight first**: before anything, run
   `bash scripts/setup-hooks.sh --check` (no args = current dir; `--check <dir>...`
   audits explicit repo roots; no hard-coded dir list).
2. **Preflight shows any ⚠️ → STOP and show the user, get a decision. Never proceed
   automatically.** ⚠️ means the one real bypass: a repo whose local
   `core.hooksPath` overrides the global one (suggest `unset`). Repos with hooks of
   their own are ℹ️ — a repo hook that shares a name with a global one is chained
   (both run); a repo hook with no global counterpart (`post-commit`, `pre-rebase`,
   …) does not run at all, since `core.hooksPath` replaces the `.git/hooks` dir.
3. **Any write (install) requires explicit user consent** — installing tools,
   writing config, copying hooks are all "ask first".
4. **Without consent only `--check` (read-only) is allowed; never install.**
5. After consent, order: preflight → present findings → install → run interception
   test (below) → report.

Boundary: after install, runtime hook execution (blocking at commit time) is
silent — that is installed behavior, not a question. "Ask first" applies only to
install/change phases.

## Procedure

1. **Preflight**: `bash scripts/setup-hooks.sh --check`
2. **Report current state**: hooksPath set? any repo-local `core.hooksPath` override
   (use `--check <dir>...` to audit roots)? Repos with hooks of their own are ℹ️:
   they are chained, not bypassed.
3. **List the writes** and wait for explicit user consent (install tools / write
   config / copy hooks).
4. **Install**: `bash scripts/setup-hooks.sh`
   - **macOS**: brew auto-installs all 3 tools + `register-aws` + copies hooks to
     `~/.git-hooks-global` + sets `core.hooksPath` + `cmp`-verifies (fails without
     changing config if verification fails).
   - **Non-macOS / no brew**: script stops and lists the 3 tool repos
     (gitleaks/betterleaks/git-secrets). Delegate **concurrent subagents**, one per
     repo, to read each repo's README and install per its official docs, then re-run
     the script. Do NOT hard-code non-macOS install logic (distro variance is too high).
5. **Run the interception test** (below) and report results.
6. **Wrap-up**: report `core.hooksPath` target, verification result, and any
   preflight findings left unhandled.

The installer auto-runs a final `--check` after install (mechanism, not agent
memory) — report its output as part of step 6.

## Verification (required after install)

```bash
git config --get core.hooksPath          # expect ~/.git-hooks-global

# high-entropy fake token commit must be BLOCKED (exit 1):
echo 'token = "ghp_'$(openssl rand -base64 27 | tr -dc 'A-Za-z0-9' | cut -c1-36)'"' > .leaktest
git add .leaktest && git commit -m test   # expect: leaks found, exit 1, commit rejected
git reset HEAD .leaktest && rm -f .leaktest
```

If `--check` found ⚠️ yet the user still asked to install, the installer's final
auto-`--check` covers the re-run; report residual findings.

## Pitfalls

- **Repo-local `core.hooksPath` override is the only bypass** — check it when a
  repo isn't blocked: `git -C <repo> config --local --get core.hooksPath`
  (`--check <dir>` surfaces it). Having hooks of its own is *not* a bypass.
- **Repo-local hooks are chained, not authoritative** — both sides run and either
  can block. A repo-local hook cannot switch the global scan off; only
  `secret-scan-hooks.override` changes what runs, and it never disables the scan.
- **git ignores repo `~/.git/hooks` once `core.hooksPath` is set** — the global
  hook re-invokes the repo-local hook, so local hooks still run.
- **Low-entropy and allowlisted fake keys pass** — scanner defaults ignore
  documentation examples (`AKIAIOSFODNN7EXAMPLE`, `ghp_aaa…`); verify only with
  `openssl rand` samples.
- **Fresh `git-secrets` has no patterns → always passes** — `register-aws` (in
  setup) fixes this.
- **Hooks lag skill source** — after editing skill hooks, re-run `setup-hooks.sh`
  to resync `~/.git-hooks-global`.

## References

- `README.md` — design context for humans: intent (chain, never replace, repo
  hooks), architecture, why not the pre-commit framework, tool table, platform
  support, machine-state facts
- `scripts/setup-hooks.sh` — installer (`--check` read-only preflight + install)
- `scripts/pre-commit` `scripts/pre-merge-commit` `scripts/commit-msg` `scripts/prepare-commit-msg` `scripts/pre-push` — the hooks (copied to `~/.git-hooks-global` on install)
- `scripts/test-hook-chaining.sh` — deterministic regression suite for the
  chaining contract (fake `$HOME`, fake scanners, temp repos, no network); run it
  after touching any hook