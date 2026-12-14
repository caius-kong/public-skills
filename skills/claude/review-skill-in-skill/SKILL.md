---
name: review-skill-in-skill
description: "Audits a SKILL.md for sub-skill orchestration quality — delegation suitability, return channels, third-party fallback, disable-model-invocation handling, interactive sub-skills, and wrapper-failure. Trigger whenever the user types /review-skill-in-skill, asks to review or audit a skill's Agent dispatch patterns, wants to validate a SKILL.md's sub-skill orchestration, or has just written/edited a SKILL.md containing Agent tool calls and wants a quality check."
---

# Review Skill-in-Skill Orchestration

You are auditing how a SKILL.md orchestrates sub-skills via Agent. The goal is to catch structural problems before they cause silent failures in production — wrong return channels, undeclared fallbacks, interactive skills incorrectly delegated, wrapper-failure missing.

## Step 1 — Identify the target SKILL.md

If the user specified a path, use it. Otherwise identify the SKILL.md most recently discussed or modified in this session. Confirm which file you're reviewing before proceeding.

## Step 2 — Read the checklist

Read `~/.claude/skills/review-skill-in-skill/references/sub-skill-orchestration.md`. This is the authoritative 6-point checklist. Read it fresh — do not rely on memory.

## Step 3 — Inventory sub-skill dispatches

Scan the target SKILL.md and identify:
- Every sub-skill dispatched (Agent tool, SlashCommand, or Skill tool invocations)
- Whether each uses the Agent tool (matters for items 2, 5, 6)
- Whether any sub-skill is from a third-party source (matters for item 3)
- Whether any sub-skill is known to call AskUserQuestion (matters for item 5)

This inventory tells you which checklist items apply vs. which are N/A.

## Step 4 — Apply the checklist

For each item, judge:
- **PASS** — the skill handles this correctly; quote specific evidence
- **FAIL** — the skill has an active violation; quote specific evidence and give a recommendation
- **N/A** — the item doesn't apply to this skill's dispatch patterns; explain briefly

**FAIL requires an active violation**, not silence. If a SKILL.md simply doesn't mention wrapper-failure because it has no typed-return subagents, that's N/A — not FAIL.

When uncertain whether a sub-skill calls AskUserQuestion: lean toward flagging as a concern rather than silent N/A.

## Output

```
# Sub-skill Orchestration Review: <skill-name>

## Dispatched sub-skills
<Inventory: name, dispatch mechanism (Agent/SlashCommand/Skill), third-party?>

## Checklist

### 1. Delegation suitability
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote]"
**Recommendation** (if FAIL): ...

### 2. Return channel
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote]"
**Recommendation** (if FAIL): ...

### 3. Third-party skill fallback setup
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote]"
**Recommendation** (if FAIL): ...

### 4. disable-model-invocation sub-skills
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote or 'none found']"
**Recommendation** (if FAIL): ...

### 5. Interactive sub-skills
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote]"
**Recommendation** (if FAIL): ...

### 6. Typed-return wrapper-failure
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote]"
**Recommendation** (if FAIL): ...

### 7. Agent dispatch specification
**Status**: PASS / FAIL / N/A
**Evidence**: "[direct quote of Agent dispatch instruction]"
**Recommendation** (if FAIL): Rewrite to include all four elements: call syntax `Agent(subagent_type=...)`, explicit NEVER prohibition, consequence, return contract.

## Summary
N/N applicable items pass. [Key issue if any FAILs, or "No issues found."]
```
