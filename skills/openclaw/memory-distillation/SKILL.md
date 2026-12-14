---
name: memory-distillation
description: Distill daily memory files from ~/clawd/memory/ into MEMORY-CRON.md. Use when asked to summarize memory/YYYY-MM-DD*.md files for a specific date or recent days, append a structured distillation to MEMORY-CRON.md, backfill missing distillations, or run the Daily Memory Distillation cron job. NOT for: setting up the memory system architecture (use memory-evolution skill), or writing daily memory entries (handled by AGENTS.md).
---

# Memory Distillation

This skill implements the distillation layer (layer 2) of the memory-evolution architecture.

Distill `~/clawd/memory/YYYY-MM-DD*.md` files into structured entries appended to `~/clawd/MEMORY-CRON.md`.

## Workflow

1. Identify the target date(s).
   - If the user gives `YYYY-MM-DD`, use that date.
   - If the user asks for today, use today's date.
   - If the user asks for recent days, infer the requested range.

2. Find matching files in `~/clawd/memory/`:
   - `YYYY-MM-DD*.md`

3. Check `~/clawd/MEMORY-CRON.md` first.
   - If it already contains `## [YYYY-MM-DD] Distillation` or `## [YYYY-MM-DD] No significant content`, skip that date unless the user explicitly asks to regenerate it.

4. Read the matching memory files and synthesize the date as a whole.
   - Focus on signal, not exhaustiveness.
   - Extract only durable information.
   - Ignore chatter, repeated phrasing, and low-value operational noise.

5. **Append** one entry per date to `~/clawd/MEMORY-CRON.md`.
   - Prefer true tail-append, e.g. `exec printf '...' >> ~/clawd/MEMORY-CRON.md`.
   - Never use `write` to overwrite `MEMORY-CRON.md`.
   - Never use `edit` to insert, reorder, or simulate append via existing heading anchors.

## What to Extract

Organize findings into:

- **Decisions** — decisions made, rules adopted, workflow changes, preference changes
- **Outcomes** — completed work, shipped changes, confirmed findings, notable results
- **Errors & Lessons** — mistakes, debugging discoveries, false assumptions, lessons worth reusing

A date counts as empty when the files contain only routine operational logs, heartbeat checks, or trivial chatter with no decisions, outcomes, or lessons. If so, append:

```markdown
## [YYYY-MM-DD] No significant content
```

## Output Format

```markdown
## [YYYY-MM-DD] Distillation

### Decisions
- ...

### Outcomes
- ...

### Errors & Lessons
- ...
```

Rules:
- Keep bullets concise and information-dense.
- Deduplicate overlapping points across files for the same date.
- Prefer concrete facts over commentary.
- Do not include secrets; redact if needed.

Example:
- Target date: `2026-03-23`
- Matching files: `memory/2026-03-23.md`, `memory/2026-03-23-session-start.md`, `memory/2026-03-23-haiku-config.md`
- Correct behavior: read all matching files first, then produce one combined `## [2026-03-23] Distillation` entry
- Incorrect behavior: read only `memory/2026-03-23.md` and ignore sibling files that also match `2026-03-23*.md`

## Large Input Strategy

If one date has many memory files or very long files:
- Read and summarize in batches.
- If needed, spawn sub-agents to summarize individual files, then merge the summaries.
- Use sub-agents only as a scaling tactic, not as the default path.

## Cron Usage

For the daily cron job, the prompt should be a plain instruction such as:

```text
Use memory-distillation skill (`~/clawd/skills/memory-distillation/SKILL.md`) to distill today's memory files (memory/YYYY-MM-DD*.md where YYYY-MM-DD = today's date) into `MEMORY-CRON.md`.
If today's distillation already exists, skip it.
Append only at EOF. Do not use `edit` as insertion-by-replacement or use existing headings as anchors.

```
