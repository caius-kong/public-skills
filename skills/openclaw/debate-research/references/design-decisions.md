# Design Decisions

Design rationale for the debate-research skill. Not loaded during execution;
kept here for human readers and future reviewers.

## Pipeline Overview

Structured multi-agent debate: Pre-flight → 3 debate stages
(stance / rebuttal / judgment) → report assembly, with optional evidence
audit. Fixed-round pipeline produces a Markdown consensus report.

## Key Design Decisions

1. **Fixed rounds, no dynamic convergence** — predictable cost, reproducible output. Industry approaches (MAD, AutoGen) favor dynamic iteration until convergence, but result predictability is low. Our 3-stage pipeline (stance → rebuttal → judgment) is a dialectical closed loop: linear, controllable, and optimized for generating formal consensus documents.

2. **Socratic element in Phase 2** — "attack weakest premise" forces higher-quality rebuttals. Instead of surface-level point-by-point counters, agents must identify the single weakest assumption and challenge it, inspired by Socratic Multi-Agent Reasoning approaches.

3. **Confidence + source tagging** — judge weighs by evidence quality, not just rhetoric. Each argument carries a confidence score (0.0-1.0) and source type tag, preventing the debate from devolving into pure language-game wheel-spinning.

4. **Phase 2 web_search disabled** — prevents information drift: rebuttals must challenge the opponent's logic on the fixed Phase 1 evidence base. Allowing search here lets agents patch weak arguments with freshly found sources instead of engaging the actual logic — and shifts the shared evidence base that Phase 3 judges on, invalidating confidence scores and source tags.

5. **Default two-sided, extensible** — default Proponent + Opponent covers most debates; expand to 2-4 roles when multi-dimensional analysis is needed (e.g., cost expert, security expert, feasibility expert).

---

## Explore Mode Design Decisions

6. **mode split instead of a single "research" skill** — debate and explore share the same pipeline skeleton (parallel Phase 1, cross-inject Phase 2, single-agent Phase 3) but differ fundamentally in intent: debate seeks a verdict, explore seeks understanding. Merging them into one skill with flags would force every user to reason about which output structure applies. Separate `mode` parameter makes the intent explicit at invocation time while reusing infrastructure.

7. **No winner selection in explore mode** — forcing a recommendation when perspectives are genuinely complementary (not competing) produces false confidence. The synthesizer is explicitly instructed to surface tensions and open questions instead of resolving them artificially. Users who need a decision can switch to debate mode.

8. **Auto-generated topic-adaptive roles** — explore mode defaults to generating 3 perspectives from the topic domain rather than requiring the user to specify roles. The orchestrator infers domain (tech / business / ethics / policy / etc.) and assigns appropriate expert lenses. This lowers the activation cost for research tasks where the user doesn't know which angles matter upfront.

9. **GAPS and Open Questions merged into a single section** — both Phase 1 gaps (what this perspective can't answer) and Phase 3 unresolved tensions point to the same thing: genuine unknowns that could change the conclusion. Splitting them into two sections creates redundancy and forces the reader to mentally merge them anyway. One unified "Open Questions & Gaps" section in the final report is more actionable.

10. **reliability tier (A/B/C) added to Evidence Audit** — the original source type tags ([official-docs], [community-feedback], etc.) describe *what kind* of source was cited. The reliability tier adds *how trustworthy* it is, independent of category. A community blog post ([community-feedback]) about a benchmark can be tier C if it's unverified, while an [official-docs] citation is tier A by definition. The two dimensions together let the judge/synthesizer weight evidence more precisely than source type alone.
