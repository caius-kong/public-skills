---
name: memory-evolution
description: Layered memory workflow for OpenClaw that turns daily notes into distilled memory, reflective learnings, and stable behavior rules. Use when setting up or improving an agent memory system with `memory/YYYY-MM-DD.md`, `MEMORY-CRON.md`, `.learnings/`, periodic distillation, and human-gated promotion into `AGENTS.md`. NOT for: running the daily distillation cron itself (use memory-distillation skill), or routine daily memory writes (handled by AGENTS.md conventions).
---

# Memory Evolution

Build a four-layer memory system for OpenClaw that helps an agent:
- capture raw daily experience
- distill it into durable summaries
- reflect on errors and improvements
- promote only stable, approved behavior into long-term rules

Use a four-layer memory model:

1. **Journal** → `memory/YYYY-MM-DD.md`
2. **Distillation** → `MEMORY-CRON.md`
3. **Reflection** → `.learnings/`
4. **Habit / rule promotion** → `AGENTS.md` (only after explicit user confirmation)

Recommended flow:

```text
AGENTS / hooks(session-memory)                        
  → memory/YYYY-MM-DD*.md
distillation cron                                   
  → MEMORY-CRON.md
AGENTS / reflection cron : Self-Improvement Workflow 
  → .learnings/ 
  → promoted to AGENTS.md (only if the user explicitly confirms)
```

The goal is to preserve raw experience, compress it over time, turn mistakes into learnings, and only promote stable, reusable behavior into agent rules.

## Setup Workflow

### 1. Keep daily raw memory

Use `memory/YYYY-MM-DD.md` to record events, decisions, observations, and task state.

Write here when:
- something important happened today
- a task needs handoff across `/new`, `/reset`, or context loss
- the user asked to remember something
- a decision was made but is not yet a stable long-term rule

### 2. Distill periodically

Use a cron job to distill recent daily memory files into `MEMORY-CRON.md`.

`MEMORY-CRON.md` should contain compressed, dated summaries such as:
- decisions
- outcomes
- errors and lessons

Use **append-only** behavior. Never overwrite the file.

If you already have the `memory-distillation` skill installed, use it as the distillation engine.
If not, create any equivalent workflow that reads recent daily files and appends structured summaries to `MEMORY-CRON.md`.

### 3. Capture reflection separately

Use `.learnings/` for:
- errors
- user corrections
- knowledge gaps
- best practices
- feature requests

This layer is not the same as daily memory:
- `memory/` = what happened
- `.learnings/` = what should change because of what happened

Recommended files:
- `.learnings/LEARNINGS.md`
- `.learnings/ERRORS.md`
- `.learnings/FEATURE_REQUESTS.md`

#### Input Sources for `.learnings/`

`.learnings/` has two independent sources. Both write to the same files.

**Passive source — AGENTS Self-Improvement Workflow:**
During conversation, when the agent makes an error or receives a correction, it triggers the **Self-Improvement Workflow** (defined in `AGENTS.md`; see `references/snippets.md` for snippet). This is opportunistic and depends on agent self-awareness.

**Active source — Weekly Reflection cron:**
A cron job to trigger the same Self-Improvement Workflow, but with `MEMORY-CRON.md` as input instead of live conversation:

**Tool constraint for every command below:** run them through `exec` (a real shell) with **absolute paths**, e.g. resolve the workspace root once (`cd` to wherever `AGENTS.md` lives, or read it from your bootstrap) and build paths like `$WORKSPACE/MEMORY-CRON.md` — don't rely on relative filenames. An isolated cron session's `exec` working directory can differ from your interactive one, so a bare `MEMORY-CRON.md` may silently resolve to the wrong place (or nowhere). Do **not** substitute a `search`/`lcm_grep`-style convenience tool for these greps/awks — those aren't guaranteed to exist in an isolated session, and calling a tool that isn't there fails the whole run instead of degrading gracefully. `grep`/`awk`/`cat` run through `exec` always exist.

1. Read `.learnings/.reflection-state.json` to get `lastReflectedDate`
2. Extract new sections from `MEMORY-CRON.md` using `exec`, never read it in full (160KB+):
   ```bash
   # Get the date of the last section, for quick check (macOS-compatible: no -P):
   grep -oE '^## \[[0-9]{4}-[0-9]{2}-[0-9]{2}\]' "$WORKSPACE/MEMORY-CRON.md" | tail -1 | tr -d '[]# '
   # Extract all sections after lastReflectedDate (replace DATE with actual value):
   awk '/^## \[DATE\]/{found=1} found{print}' "$WORKSPACE/MEMORY-CRON.md"
   ```
   Only process distillation sections dated **after** `lastReflectedDate`
3. For each new section, execute the **Self-Improvement Workflow**. Additional guidelines for this cron context:
   - Focus on "Errors & Lessons", "Decisions", "Outcomes" in the distillation
   - Skip one-off events that cannot be generalized
   - **Deduplication: NEVER read `.learnings/` files in full.** Use `exec grep` to check if an entry already exists:
     - Check by entry ID: `grep -c "ERR-20260323-001" "$WORKSPACE/.learnings/ERRORS.md"`
     - Check by pattern-key: `grep -c "Pattern-Key: <key>" "$WORKSPACE/.learnings/ERRORS.md" "$WORKSPACE/.learnings/LEARNINGS.md"`
   - If grep returns > 0, skip that item (already recorded)
   - Use the existing entry format (LRN-/ERR-/FEAT-YYYYMMDD-XXX), set Status to `pending`
4. Update `lastReflectedDate` in `.reflection-state.json` to the latest date processed (even if no new entries were added)
5. **Write tool constraint:** `.learnings/ERRORS.md` and `LEARNINGS.md` — always append via `exec` + heredoc (`cat >> "$WORKSPACE/.learnings/ERRORS.md" << 'EOF' ... EOF`); never use the `edit` tool on these files. `.reflection-state.json` and `FEATURE_REQUESTS.md` are small; use `write`/`edit`.

State file `.learnings/.reflection-state.json`:
```json
{
  "lastReflectedDate": "2026-03-10"
}
```

If the file does not exist, treat `lastReflectedDate` as empty and process all available distillation sections.

Neither source replaces the other. The passive source captures in-context corrections immediately; the active source ensures nothing slips through the cracks over time.

See `references/snippets.md` for a ready-to-use cron prompt for the reflection cron.

### 4. Promote only stable behavior

`AGENTS.md` is the behavior layer, not a scratchpad.

Only promote content into `AGENTS.md` when all are true:
- the learning is broadly reusable
- it affects future agent behavior
- it is phrased as a short prevention / execution rule
- the **user explicitly confirms** the promotion

Do **not** auto-promote from `.learnings/` into `AGENTS.md`.

## Guardrail: user confirmation required

Promotion into `AGENTS.md` must be human-gated.

See `references/snippets.md` → "AGENTS.md snippet" for recommended wording.

This is the most important safety control in the architecture.

## Design Principles

- **Raw first, rules last**: do not turn fresh observations directly into behavior rules
- **Append, don’t overwrite**: especially for `MEMORY-CRON.md`
- **Keep layers separate**: journal, distillation, reflection, and habit are different jobs
- **Prefer short rules** in `AGENTS.md`: write prevention rules, not long incident writeups
- **Human approval at the rule layer**: mistakes in journals are local; mistakes in `AGENTS.md` become systemic
- **Treat this as a pattern, not a prison**: adapt filenames, cadence, and tooling to your own workspace if needed

## References

`references/snippets.md` contains ready-to-paste resources:
- Minimal workspace shape (directory layout)
- `AGENTS.md` Self-Improvement Workflow snippet
- `.learnings/` template files
- Weekly reflection cron prompt
