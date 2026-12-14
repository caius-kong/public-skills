# Keep the skill lifecycle in skill-creator and acceptance in skill-gate

A request naming an existing skill without another task requests an optimization; explicit requests for fixes, compatibility changes, or read-only review keep their own intent. Use skill-creator's lifecycle and matched runs, and keep the acceptance policy in skill-gate rather than in a shortcut or a second evaluation workflow. This keeps one source of acceptance rules without making skill-gate maintain its own lifecycle.

## Consequences

- Accept an optimization only when all must-pass criteria pass and each independently optional change (or inseparable group) has evidence of benefit. Equal A/B pass rates may still support acceptance if the matched results show no relevant regression and a direct comparison demonstrates a concrete benefit under Skill Design Principles or Context Concise Principles; a shorter draft or a whole-candidate score alone does not establish that benefit for every change. Keep the baseline if benefit is unproven.
- Check that every explicit, applicable behavioral requirement maps to a verifiable check in `evals.json` before launching the runs. Use deterministic tests for requirements that do not depend on agent behavior. Report each requirement's verdict and evidence; uncovered requirements block acceptance.
