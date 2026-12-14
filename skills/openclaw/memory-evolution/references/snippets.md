# Snippets

Ready-to-paste examples for adopting the memory-evolution pattern in a workspace.

## AGENTS.md snippet

```md
## Self-Improvement Workflow

When errors or corrections occur:
1. Log to `.learnings/ERRORS.md`, `LEARNINGS.md`, or `FEATURE_REQUESTS.md`.
2. Review and promote broadly applicable learnings to:
   - `CLAUDE.md` - project facts and conventions
   - `AGENTS.md` - workflows and automation
   - `.github/copilot-instructions.md` - Copilot context

Before the promotion, the user must confirm (yes/no)
```

## .learnings templates

### `.learnings/LEARNINGS.md`

```md
# Learnings Log
<!-- Format: LRN-YYYYMMDD-XXX | Categories: correction, knowledge_gap, best_practice -->
```

### `.learnings/ERRORS.md`

```md
# Errors Log
<!-- Format: ERR-YYYYMMDD-XXX -->
```

### `.learnings/FEATURE_REQUESTS.md`

```md
# Feature Requests
<!-- Format: FEAT-YYYYMMDD-XXX -->
```

## Weekly Reflection Cron Prompt

```text
Execute the memory-evolution skill (`~/clawd/skills/memory-evolution/SKILL.md`) for the **Active source — Weekly Reflection cron** process.
Output: Briefly list the new `.learnings/` entries added this time and Promotion Suggestions (or "No new entries this week").
```

## Minimal workspace shape

```text
workspace/
├── AGENTS.md                # behavior rules + Self-Improvement Workflow
├── MEMORY.md                # (optional) curated long-term memory — selective, editable
├── MEMORY-CRON.md           # auto-distilled append-only summaries from daily files
├── memory/
│   └── YYYY-MM-DD.md        # raw daily journal
└── .learnings/
    ├── LEARNINGS.md
    ├── ERRORS.md
    └── FEATURE_REQUESTS.md
```
