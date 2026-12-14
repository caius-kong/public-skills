---
name: mattpocock-coding-workflow
description: "Split a medium-plus feature into tickets and ship it on mattpocock/skills: grill-with-docs, spec, tickets, per-ticket implement, code-review, merge gate."
disable-model-invocation: true
---

## Preflight

Read each SKILL.md below before running its command; do not assume any is already loaded.

- `/skill:setup-matt-pocock-skills`: `~/.agents/skills/setup-matt-pocock-skills/SKILL.md`
- `/skill:grill-with-docs`: `~/.agents/skills/grill-with-docs/SKILL.md`
- `/skill:grilling`: `~/.agents/skills/grilling/SKILL.md`
- `/skill:domain-modeling`: `~/.agents/skills/domain-modeling/SKILL.md`
- `/skill:to-spec`: `~/.agents/skills/to-spec/SKILL.md`
- `/skill:to-tickets`: `~/.agents/skills/to-tickets/SKILL.md`
- `/skill:implement`: `~/.agents/skills/implement/SKILL.md`
- `/skill:implement-spec`: `~/.agents/skills/implement-spec/SKILL.md`
- `/skill:tdd`: `~/.agents/skills/tdd/SKILL.md`
- `/skill:code-review`: `~/.agents/skills/code-review/SKILL.md`
- `/skill:ask-matt` (Self-upgrade reads it as the author's router): `~/.agents/skills/ask-matt/SKILL.md`
  - If any is missing: `npx skills add mattpocock/skills --skill setup-matt-pocock-skills --skill grill-with-docs --skill grilling --skill domain-modeling --skill to-spec --skill to-tickets --skill implement --skill implement-spec --skill tdd --skill code-review --skill ask-matt -g -y`

The tracker and triage labels are configured already; if they are not, run `/skill:setup-matt-pocock-skills` first.

## Decision escalation

Decide implementation questions yourself. Ask the user about product, scope, or architecture, and honor the invoked skills' confirmation points. Without a question channel, resolve planning decisions and confirmations yourself, record them in the spec, and report them. This exception never authorizes a merge to main.

## Phase 1 — Align and split

Keep this phase in one unbroken context window; compact or clear only after `/skill:to-tickets` returns.

1. `/skill:grill-with-docs`: settle the design questions; `GLOSSARY.md` and ADRs are its paper trail.
2. `/skill:to-spec`: publish the spec to the configured tracker.
3. `/skill:to-tickets`: draft tracer-bullet tickets with blocking edges. Get the user's approval of granularity and edges before publishing, except under the headless rule above.

## Phase 2 — Implement and review

4. One ticket at a time, blockers first, on a branch based on the latest main (rebase it once if it has fallen behind), each in a fresh `worker` subagent running `/skill:implement <ticket>`: it drives `/skill:tdd`, typechecks, tests, commits, then runs `/skill:code-review` on that ticket's committed diff. It returns only the commit sha, the files it touched, the test command and its result, and anything it could not resolve.
   - Prefer `/skill:implement-spec` when I would rather orchestrate the frontier than drive each ticket: its implementers run in parallel worktrees and land on one integration branch.
5. Review the whole branch in a fresh `reviewer` subagent running `/skill:code-review` on `<branch point>..HEAD`; it returns its verdict and findings only. Hand the findings worth fixing to one fresh `worker` subagent under the same return contract, then re-check once in a fresh `reviewer` and stop there. Merge to main only after my y.

## Phase 3 — Report

6. Report each ticket's resolution, plus the requirement each ticket satisfies when a PRD is present; a PRD requirement with no ticket is drift. Resolve tickets the way the tracker closes work and report the ones still open.

Treat your final answer as the user's first look at your work, and not as a continuation of intermediate commentary. The final answer must always be fully self-contained: users should never need to read earlier commentary updates for context, since they are collapsed when the final answer is shown to the user.

Write the final answer and all other human-facing material anew for the intended reader. Do not copy or closely paraphrase your reasoning or adopt its writing style. Do not carry over working shorthand, jargon, or abbreviations from your reasoning, tool calls, or instructions to subagents and automations.

## Self-upgrade

Read `references/self-upgrade.md` when the clone moved or a release shipped.
