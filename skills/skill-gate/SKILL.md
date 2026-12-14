---
name: "skill-gate"
description: "Skill authoring and verification gate. Use for creating, updating, evaluating or benchmarking skills, optimizing their descriptions for triggering, changing bundled code/configuration/resources, editing agent instructions (AGENTS.md, CLAUDE.md, prompt templates or instructional references), or reviewing those changes for adequate verification. Not for merely using an existing skill."
---
## Preflight
- `skill-creator`: `~/.agents/skills/skill-creator/SKILL.md`
  - If missing: `npx skills add anthropics/skills`

## Purpose
Use the installed skill-creator for the skill lifecycle and as the evaluation workflow for instruction changes. This gate adds authoring principles, non-skill loading rules, and acceptance criteria.

## Skill Design Principles
**Prompt-first skill design:** Prefer concise instructions and existing tools for reasoning, judgment, and adaptable workflows. Before recommending a script, check existing tools against the exact requirements. If correcting how a tool is used meets a requirement, recommend that fix. Keep working capabilities and add testable code only for the remaining gap when its reliability, reuse, or efficiency benefit outweighs implementation and maintenance costs. Keep contextual judgment in the LLM; use code for stable mechanical work or required execution guarantees. Do not replace necessary safeguards with prompts or count fewer scripts as success.

| Situation | Default approach |
| --- | --- |
| Understanding intent, weighing options, semantic review, or open-ended work | Prefer prompts and LLM judgment. |
| Simple operations already supported by mature CLI tools or APIs | Use prompts to guide existing tools; add a wrapper only for a concrete gap with justified net benefit. |
| Repeated mechanical processing with stable inputs and outputs | Consider bundling a reusable script. |
| Exact computation, structural validation, or batch completeness checks | Prefer mature tools or testable code. |
| Exploratory workflows or context-dependent branches | Avoid hardcoding orchestration prematurely. |
| Reliable state persistence, recovery, or concurrency | Check existing harness capabilities first; reuse or add only the necessary engineering mechanisms within the agreed scope. |
| Permissions, isolation, budget limits, or other hard constraints | Preserve or rely on required execution-layer enforcement; prompts provide guidance, not enforcement. |

## Entry
Naming a skill or an instruction path is a request to run this gate in full: candidate, saved draft review, matched runs, a judgment per arm, a verdict. If the request only names an existing skill, evaluate it for worthwhile improvements. Only an explicit request for a read-only review stops at the verdict, changing nothing and skipping the runs. Ask only if the target cannot be resolved.

Read the installed skill-creator. For skill lifecycle requests, enter its current workflow at the requested stage, including evaluation, description optimization, or packaging without an edit.

A skill that invokes another skill must declare its installed path (`~/.agents/skills/<name>/SKILL.md`) and install command under `## Preflight`. Never vendor it or rely on context injection. Give one install command per source, listing all of that source's skills (`--skill a --skill b`). Resolve and read each before invoking its workflow; a missing required dependency blocks execution and acceptance.

## Candidate
Identify the target, the behavior to change or preserve, its real loading entry point, and the evidence that would expose a regression. Freeze the old version before editing; for creation, the baseline has no target instruction. Consider the skill's instructions and bundled resources together, including affected consumers.

Before drafting, use **Context Concise Principles** to decide what to add, keep, cut or rewrite in the affected instruction path. Write instructions in English. Apply the installed skill-creator's current authoring guidance to skills, and the host's format, scope and loading rules to non-skill instructions. Review the draft against the applicable authoring rules, **Skill Design Principles**, and **Context Concise Principles**. Save the findings against that draft before making the frozen candidate; if the text changes, review it again.

## Evaluation
Complete skill-creator's full behavioral evaluation for every instruction change, including wording and formatting, even inside another workflow. Whoever runs the gate owns the launch and uses this position's own mechanism — the `subagent` tool when present, otherwise a fresh non-interactive process of this harness; a missing arm is a gap to report, never a reason to skip the evaluation. Before launching, verify that the saved review predates freeze and covers the frozen bytes, and that both versions, evals.json and must-pass criteria are ready. Map each explicit, applicable behavioral requirement to a verifiable must-pass check in evals.json; map requirements independent of agent behavior to deterministic checks. Check that the task is feasible with each arm's available inputs and tools. Check behavior preservation for cosmetic edits. Use matched, isolated fresh runs, not forked contexts; the target version is the only intended difference.

Run both arms on the harness’s configured default model and thinking level, not the gate-running session’s selection, unless the user explicitly approves an override.

**Loading:** Use the skill entry point for skills. For non-skill targets, adapt only loading: place each version where its isolated host normally loads it and invoke the real entry point, such as context discovery, template invocation, or snippet assembly. Keep outputs and run evidence compatible with skill-creator's evaluation workflow. Verify each arm loaded its exact frozen version (or that the target was absent for a creation baseline) with a probe that only one version can answer: each versioned arm must quote text its own version contains. A configured path, self-report, or pasted copy is not evidence. If the entry point or compatible evaluation cannot be verified, report the gap.

Test changed skill discovery separately from explicit invocation, using positive and near-miss tasks. Obtain authorization before any check with live external side effects.

For bundled code, configuration and resources, run relevant deterministic regressions, adding coverage where it is missing and showing a bug fix's test catches the original defect. Check affected callers, defaults, validation and compatibility. Also run behavior evals if the agent-facing contract changes; deterministic evidence is sufficient for pure internal fixes with an unchanged contract. An eval merely executing a script does not prove its regression coverage. Combine applicable checks for mixed changes.

## Acceptance
Use the official Viewer to review both arms yourself; record one judgment per arm linking an observed output to its grading evidence. A generated Viewer, marker search, or aggregate score does not establish review. Recheck the final instructions for conciseness before judging them. A changed candidate or evaluation fixture requires a new documented round with matched runs; keep the failed or invalid round separate from the new evidence.

For skill changes, inspect affected execution paths, including loaded references, for undeclared invocations and broken paths. Run `scripts/check-declared-deps.py <skill-dir> ...` and `scripts/check-doc-paths.py <skill-dir> ...` on the changed skill and affected callers; inspect indirect references the checks miss. The changed skill must pass. Compare caller failures with the baseline: new or worsened failures block acceptance; report unchanged failures separately as unresolved, not as passes.

Accept an optimization only if matched A/B evidence supports a concrete benefit for each independently optional change or inseparable group on an agreed goal. Equal pass rates suffice only when the runs rule out relevant regressions and direct comparison demonstrates a concrete gain under Skill Design Principles or Context Concise Principles. Keep the baseline if benefit is unproven. Do not apply this additional benefit test to required fixes or compatibility changes.

Report each explicit, applicable requirement's verdict and evidence. Report `ACCEPT` only when every such requirement is covered and all required checks pass on the final candidate; benchmark gains cannot offset a failed must-pass check. Report `ITERATE` for a verified failure or missing evidence, stating what ran and what remains unproven. On a verified must-pass failure, revert only this round's changes before revising. If prerequisites or evidence are missing, keep the draft uncommitted. Iterate while the gap can be resolved within scope.

A commit that touches an instruction path (a `SKILL.md`, `AGENTS.md` or `CLAUDE.md`, or a `.md` under `prompts/` or `references/`) carries the record as a trailer: `Gate-record: target=…; baseline=…; arms=…; verdict=ACCEPT`. `scripts/check-gate-record.py` reports any commit missing it.

## Context Concise Principles
Apply these principles to text that instructs the agent, including references loaded on demand, rather than mechanically to business code. Edit to **minimum effective instruction** — four tests, applied when adding, keeping, or shortening:
- delete if redundant (LLM reliably reaches the right judgment without it, incl. edge cases). Keep one authoritative statement per rule; prefer direct environment lookups over cached configuration or command facts, retaining necessary discovery pointers and non-obvious constraints.
- reword if verbose (same behavior reachable from fewer words)
- rewrite/omit if harmful (wrong instruction > no instruction)
- generalize if patch-style (LLM-facing instructions state principles in natural language; enumerated flags, shapes, or incident-specific mechanisms fail unless specificity is load-bearing — a deterministic check where exactness is the point, or evidence that the general form failed)

Unit of analysis is the **sentence**: apply all four tests to every sentence this edit adds or modifies — never to the net patch; a length-neutral or anecdote-for-anecdote swap gets no exemption. Delete rationale that leaves judgment fully determined by the remaining operative text; keep that history in the commit message, design doc or PRD, not runtime instructions. Retain explanations that change a necessary judgment. Reject dangling references — sentences citing a value or fact this same edit deletes.

At **document level**, judge the edit as a whole and inspect the affected execution paths, not just individual sentences: reject additions that hurt maintainability, crowd out model judgment or narrow task generality; keep steps visible, co-locate each concept's definition, rules and caveats, and disclose branch-specific reference behind pointers stating when to read it. Keep shared essentials on the execution path; split only when selective reading earns the navigation cost, not to meet a length quota. For critical steps, make completion observable and sufficient for the task's intent, not merely the production of an artifact; sharpen the criterion before adding stages or handoffs.

