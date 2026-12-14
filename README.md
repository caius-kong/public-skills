# public-skills

Agent skills by [caius-kong](https://github.com/caius-kong), published one at a
time from a private development repo. Each skill is self-contained — a
`SKILL.md` plus its references, scripts and evals — and lives here exactly once.

## Install

```bash
git clone https://github.com/caius-kong/public-skills.git
cd public-skills

./link-skills.sh claude     # ~/.claude/skills/
./link-skills.sh codex      # ~/.agents/skills/ (shared with Pi)
./link-skills.sh pi         # ~/.agents/skills/ (shared with Codex)
./link-skills.sh openclaw   # ~/clawd/skills/

./link-skills.sh all        # every agent above
```

Symlinks mean one source of truth: edit a skill here and every agent sees the
change. `link-skills.sh` never overwrites a real directory unless you pass
`--force`; an existing symlink is repointed.

Plain copies work too — `cp -r skills/<name> ~/.claude/skills/` — but you have
to re-copy after every update.

| Agent | Skills directory |
|-------|------------------|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` (shared) |
| Pi | `~/.agents/skills/` (shared) |
| OpenClaw | `~/clawd/skills/` |

> **OpenClaw 2026.7.1+** blocks symlinks that resolve outside the workspace
> root. `./link-skills.sh openclaw` sets `skills.load.allowSymlinkTargets` in
> `~/.openclaw/openclaw.json` so the symlinks are accepted.

## Skills

<!-- skills-list-start -->
- **[agent-deps](./skills/agent-deps/SKILL.md)** — Cross-agent third-party dependency scanner covering Claude Code plugins, Codex plugins, PI extensions, OpenClaw ClawHub skills, `skills` CLI skills, and standalone CLI tools (headroom, rtk, etc). Reports what's installed, whether a newer upstream version exists, and the exact native update command to run — read-only, never installs or updates anything itself. Use when the user asks to check for updates across their AI agent ecosystem, wants to know if any installed dependency is outdated, or says things like "帮我看看有没有插件/skill 更新", "跨 agent 检查依赖版本", or "anything to update?". Also supports managing standalone CLI tools via --add / --remove / --list-standalone.
- **[coding](./skills/claude/coding/SKILL.md)** — Single entry point for the standard development workflow. Classifies any coding task — new feature, bug fix, or continuation — routes it through the right pipeline, then carries it through to delivery: local acceptance, a PR, and the Copilot review loop until the PR is clean and ready to merge. Use whenever the user wants to start, continue, fix, or deliver development work — 'add X feature', 'fix Y bug', 'continue phase N', 'implement Z', a Jira bug URL, or 'ship/deliver my changes'. Not for reviewing someone else's PR for an opinion, merging one branch into another, or delivering documents.
- **[cross-review](./skills/claude/cross-review/SKILL.md)** — Use when a proposal, design decision, or plan needs adversarial quality pressure from a different cognitive stance before committing — no manual model switching needed.
- **[fix-jira](./skills/claude/fix-jira/SKILL.md)** — Use when a JIRA bug ticket (URL or issue key) needs root-cause investigation and a fix. The bug-fixing step in a coding pipeline: invoked with a branch already created, it diagnoses and fixes locally and hands the result back as a structured JSON return value. It does NOT open PRs, run review, or merge — delivery belongs to the orchestrator. NOT for: feature requests, epic planning, or non-bug issue types.
- **[review-skill-in-skill](./skills/claude/review-skill-in-skill/SKILL.md)** — Audits a SKILL.md for sub-skill orchestration quality — delegation suitability, return channels, third-party fallback, disable-model-invocation handling, interactive sub-skills, and wrapper-failure. Trigger whenever the user types /review-skill-in-skill, asks to review or audit a skill's Agent dispatch patterns, wants to validate a SKILL.md's sub-skill orchestration, or has just written/edited a SKILL.md containing Agent tool calls and wants a quality check.
- **[eli5](./skills/eli5/SKILL.md)** — Migrated from anthropics/claude-plugins-community eli5 plugin (MIT, Thariq Shihipar); generalized $ARGUMENTS and HTML artifact terminology for cross-agent use.
- **[git-secret-scan-hooks](./skills/git-secret-scan-hooks/SKILL.md)** — Operating capability for Git secret scanning on this machine. Can (a) set up a global secret-scanning guard by pointing core.hooksPath at a shared hooks dir that runs git-secrets + gitleaks + betterleaks on every repo's commit/push; (b) audit which repos are protected and which have a repo-local core.hooksPath override (the only bypass); (c) diagnose why a commit wasn't blocked; (d) repair a broken or partial setup. Use whenever the user asks to configure git security hooks, scan commits for leaked keys, set up a new Mac with secret scanning, wonders why a commit wasn't blocked, wants to know which repos are protected, or says anything like "配一下全局密钥扫描", "git 提交怎么没拦截", "新 Mac 上装密钥扫描", "为什么这个 token 被提交了". Some operations (setup/repair) install software and change global git config — MUST ask the user for confirmation before doing anything; read-only audit is always the safe first step. See README.md for design context; this file is the operating workflow.
- **[open-github-repo](./skills/open-github-repo/SKILL.md)** — Publish a repository's declared units to its public GitHub repository, with compliance gates and a committed publish manifest, so repeated releases need no restatement of what may ship. Use whenever the user says 发布 / 开源 / 同步更新公开仓库 / 看看这批内容能不能公开 / 撤下已发布内容 about a repo that has `.publish.json`, or asks to publish a skill or repo to GitHub. Not for pushing to a private remote, deploying, or opening a GitHub page.
- **[debate-research](./skills/openclaw/debate-research/SKILL.md)** — Multi-perspective structured debate or research for complex topics. Spawn parallel subagents with opposing stances (debate) or complementary perspectives (explore/research), cross-inject results, then synthesize into a report. Use when: (1) user asks for deep comparison, pros/cons, or X vs Y analysis — use debate mode, (2) user asks for multi-angle research, exploration, or investigation — use explore mode. NOT for: simple factual lookups or quick opinion questions.
- **[memory-distillation](./skills/openclaw/memory-distillation/SKILL.md)** — Distill daily memory files from ~/clawd/memory/ into MEMORY-CRON.md. Use when asked to summarize memory/YYYY-MM-DD*.md files for a specific date or recent days, append a structured distillation to MEMORY-CRON.md, backfill missing distillations, or run the Daily Memory Distillation cron job. NOT for: setting up the memory system architecture (use memory-evolution skill), or writing daily memory entries (handled by AGENTS.md).
- **[memory-evolution](./skills/openclaw/memory-evolution/SKILL.md)** — Layered memory workflow for OpenClaw that turns daily notes into distilled memory, reflective learnings, and stable behavior rules. Use when setting up or improving an agent memory system with `memory/YYYY-MM-DD.md`, `MEMORY-CRON.md`, `.learnings/`, periodic distillation, and human-gated promotion into `AGENTS.md`. NOT for: running the daily distillation cron itself (use memory-distillation skill), or routine daily memory writes (handled by AGENTS.md conventions).
- **[security-checklist](./skills/openclaw/security-checklist/SKILL.md)** — OpenClaw security checklist — execute 12 security reviews in order to generate a current security baseline report. Use when: (1) running monthly/periodic security checks, (2) user requests security check or audit, (3) cron triggers security scan, (4) any "check security status" request. Read-only review — no config changes.
- **[agent-team](./skills/pi/agent-team/SKILL.md)** — Supervise new agents in the current harness, make routine decisions for the user, and verify delivery; or patrol sessions already running that are waiting on the operator.
- **[install-pi-on-remote](./skills/pi/install-pi-on-remote/SKILL.md)** — Deploy a remote macOS Mac as an agents server: configure dedicated passwordless SSH over LAN or Tailscale, run the repository bootstrap.sh to install Pi, install Herdr with its Pi integration and its agent skill, and verify both direct-SSH Pi and Herdr-managed remote Pi instances. Use whenever the user asks to install/reinstall Pi or Herdr on another Mac, set up remote SSH agents, or deploy an agents server. macOS only.
- **[mattpocock-coding-workflow](./skills/pi/mattpocock-coding-workflow/SKILL.md)** — Split a medium-plus feature into tickets and ship it on mattpocock/skills: grill-with-docs, spec, tickets, per-ticket implement, code-review, merge gate.
- **[planner-executor-pipeline](./skills/pi/planner-executor-pipeline/SKILL.md)** — Plan→Test Author→Execute→Gate→Conformance staged pipeline for turning a goal into shipped, verified code. Use when the user wants a goal planned and implemented end-to-end with contract handoffs between stages, wants an auditable multi-stage agent workflow (PLAN / TEST_AUTHOR / EXECUTE / GATE / CONFORMANCE), or asks for /planner-executor-pipeline; also use when discussing or modifying this pipeline's protocol.
- **[skill-gate](./skills/skill-gate/SKILL.md)** — Skill authoring and verification gate. Use for creating, updating, evaluating or benchmarking skills, optimizing their descriptions for triggering, changing bundled code/configuration/resources, editing agent instructions (AGENTS.md, CLAUDE.md, prompt templates or instructional references), or reviewing those changes for adequate verification. Not for merely using an existing skill.
<!-- skills-list-end -->

## License

MIT — see [LICENSE](./LICENSE).
