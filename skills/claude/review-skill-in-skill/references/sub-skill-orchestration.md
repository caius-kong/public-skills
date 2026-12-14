# Sub-skill Orchestration Patterns

Checklist for authoring or reviewing a SKILL.md that dispatches sub-skills via Agent.

---

## 1. Delegation suitability (ROI + constraints)

Before subagent-izing a sub-skill, verify TWO independent conditions:

- **Suitability**: the task can be fully specified with visible acceptance criteria; the subagent can be verified afterward without the orchestrator's in-head standard.
- **ROI**: context pollution or parallelism benefit outweighs the overhead of writing the delegation contract.

If either fails → keep inline.

## 2. Return channel (not file handoff)

Default to the synchronous Agent response. File handoff only when one of these hard conditions applies:
- No synchronous return channel (background process, cron, external service)
- Result too large to return even after summarizing
- Cross-session durability required

## 3. Third-party skill: fallback setup (EAFP)

Main flow assumes the sub-skill is installed — invoke it directly, do not add pre-check gates ("if skill X exists…"). Pre-checks litter the happy path.

On invocation failure (skill not found):
1. Show install instructions from the skill's source group (`references/setup.md`)
2. Wait for user confirmation
3. Retry

**Eval coverage**: add an eval that simulates the skill-not-found path, asserting that setup instructions surface and the pipeline waits (does not skip or crash).

## 4. `disable-model-invocation: true` sub-skills

A sub-skill with this flag blocks all `skill tool` calls from inside an Agent. It is intentionally restricted to manual CLI invocation only.

**Primary recommendation**: don't work around the flag — use the sub-skill inline (Skill tool or SlashCommand in the orchestrator's own thread). The flag signals the skill may be interactive or side-effect-heavy; bypassing it is at your own risk.

**If you must delegate via Agent**: instruct the subagent to read the sub-skill's SKILL.md directly — this is the canonical source and auto-updates when the sub-skill evolves. Writing call-site instructions that mirror the spec creates a copy that drifts.

**Hard limit that still applies**: if the SKILL.md contains `AskUserQuestion` calls, reading and following it inside a subagent still won't work — Agent has no user channel (see item 5). Verify the skill is non-interactive before proceeding.

## 5. Interactive sub-skills cannot be delegated

Any sub-skill that calls `AskUserQuestion` is architecturally non-delegatable. The Agent tool has no user channel — user messages go only to the orchestrator, not to spawned Agents. This is a hard architectural limit, not an ROI tradeoff.

Applies to conditional `AskUserQuestion` too: if a sub-skill might call it on any path, treat it as non-delegatable.

## 6. Typed-return subagents: wrapper-failure

When the orchestrator expects specific fields from the subagent response, define what a broken return looks like and fail closed.

Subagent errors produce silently empty or malformed responses — not exceptions. Without an explicit wrapper-failure check, partial data flows downstream undetected.

Wrapper-failure conditions to define:
- Return is empty or non-parseable
- Required fields are missing
- Integrity checks fail (e.g., `head_sha` ≠ branch HEAD, wrong `issue_key`)
- Logically impossible field combinations (e.g., `fix_implemented:true` AND `attempted_fix_left_bug_unresolved:true`)

When wrapper-failure fires → abort and surface `"Agent handoff broke: <reason>"`. Do not proceed.

Note: distinguish `empty = no result (valid)` from `empty = call failed`. Define the contract so the orchestrator can tell them apart.

## 7. Agent dispatch: separation of responsibilities

**Architectural principle**: `Agent()` has one job — isolate context. `Skill(skill='X')` inside the Agent has one job — load the sub-skill. These are distinct responsibilities; conflating them breaks the model.

- `Agent()` in orchestrator: spawns an isolated context so sub-skill output stays out of the main session
- `Skill(skill='X')` inside the Agent: loads the sub-skill's SKILL.md via the skill registry — the canonical, stable loading mechanism
- Inline `Skill()` in orchestrator: only when output isolation is not needed — for heavy sub-skills it collapses all output into the main context

**Pattern** (GSD block format):
```
Agent(
  description="[task label]",
  prompt="Execute: Skill(skill='X')
[context field 1]: {value}
[context field 2]: {value}
Return [typed contract]. Do NOT return until complete."
)
```

**Why not `subagent_type=`**: mixes loading into the Agent call (API binding; stitching risk — model may fill `prompt=` with sub-skill instructions). The `Agent()` + `Skill()` pattern keeps the two responsibilities cleanly separated.

**Required elements in the instruction**:
1. Prohibition scoped to this sub-skill: `— never Skill(skill='X') directly` (not a global ban — inline `Skill()` is appropriate for other sub-skills that don't need output isolation)
2. Consequence: why (e.g., "collapses 200K+ output into main session")
3. Return contract in the Agent's prompt (e.g., `{clean: bool, pr_url: str, merged: bool}`)

**Applies when**: the SKILL.md dispatches a named sub-skill via Agent. N/A for generic task delegation.

---

## Usage

When authoring a SKILL.md that dispatches sub-skills:
- Run through checklist items 1–4 for each sub-skill call
- Items 5–7 apply selectively (interactive? typed return? contains Agent dispatch instruction?)

When reviewing someone else's skill orchestration:
- Each item in this checklist is a specific review dimension
