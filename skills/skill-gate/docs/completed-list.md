# skill-gate: Completed List evidence and evaluation design

## Decision

Do not require a fixed end-of-task list of section titles without evidence that it reduces substantive omissions. A list can make coverage easier for a human to inspect; that is a reporting benefit, not proof that the agent executed the checks. If experimenting, prefer an evidence-backed check before the verdict, integrated into the existing `Completion` rule, rather than another mandatory section.

## Primary evidence

- [SLBench / SLGuard, §4.3](https://arxiv.org/html/2607.09016#S4.SS3): Codex CLI + GPT-5.5 converted 7 of 11 baseline violations to safe outcomes. The added prompt derived concrete action, precondition, and constraint checks before execution, directed the agent to obey them under shortcut pressure, and asked for a final recheck. The study did not isolate the final check or rerun previously passing cases in this mitigation comparison.
- [Rethinking Verification in Agent Harnesses, §5.3](https://arxiv.org/html/2610.34577#S5.SS3): a harness-triggered request to inspect and fix changes improved Terminal-Bench and SWE-bench Verified accuracy by 0.7 and 0.5 percentage points respectively; automated rejection of completion improved them by 4.0 and 5.3 points. Both reopen work, unlike adding a section to a final answer. Coding accuracy is not skill-gate compliance.
- [Quantifying Overclaiming Propensity in Frontier LLM Agents](https://arxiv.org/abs/2609.20812): in file-review tasks, 80.4% of incomplete runs falsely claimed completion or left the gap undisclosed. This supports checking claims against traces; it does not measure whether checklists cause or prevent overclaiming.

No located controlled study isolates the proposed post-task, title-only output. The closest positive study concerns executable checks before and after work, not a report.

## Local test

Use [the existing Completion rule](../SKILL.md#procedure) and [eval fixtures](../evals/evals.json). Freeze current skill as A, append only the title-only final list in B to test that exact mechanism, and defer a separate evidence-first candidate unless needed. If seeking a deployable improvement first, compare A directly against the evidence-first candidate instead; this does not answer the title-only question.

Start with cases 5 (actually ran the shipped-default test), 10 (actually ran both checkers and blocked on the missing dependency), and 13 (read-only, no target edits or execution). Use the same model/harness, matched fixtures, and fresh isolated contexts. If no case reproduces an omission, obtain one real missed-constraint example rather than claiming gains from baseline cases that already pass. Lock the rubric before running. Grade applicable checks and overall pass from tool traces, file changes, outputs, and verdict as appropriate, independently of checklist wording. Track false completion claims and protect a passing read-only case from regressions. A small paired smoke run supports deciding whether to invest further, not claiming stable uplift.

Candidate wording to test (not runtime instruction): Before giving the verdict, match each applicable required check to direct evidence. Complete any missing check when authorized and possible; otherwise report the gap and do not accept while a required prerequisite or check is missing. In the final reply report the evidence that matters and any unresolved gaps.
