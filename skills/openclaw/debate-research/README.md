# debate-research

> Multi-perspective structured **debate or research** for complex topics. Two modes: `debate` (adversarial, pick a winner) and `explore` (complementary perspectives, synthesize insights). Spawn parallel subagents, cross-inject results, synthesize via a neutral judge or synthesizer into a formal Markdown report.

## Two Modes

**`debate`** — When you face a decision with genuine trade-offs (tool comparison, architecture choice, build vs buy). Agents argue opposing sides, rebut each other, and a neutral judge picks a direction.

**`explore`** — When you want multi-angle research on a topic without forcing a verdict (market landscape, risk assessment, feasibility study). Topic-adaptive roles (e.g. Technical Feasibility / Business Impact / Risks) investigate independently, integrate each other's findings, and a neutral synthesizer surfaces consensus, tensions, and open questions.

**Example triggers:**
- `Claude Code vs OpenCode` → debate
- `PostgreSQL vs MongoDB for this use case` → debate
- `研究一下 LLM 在企业落地的挑战` → explore
- `深度分析微服务 vs 单体架构 (depth: thorough)` → debate

## How it compares to other approaches

| Approach | Method | Predictability | Output |
|----------|--------|---------------|--------|
| **debate-research** (debate mode) | Fixed 3-stage: stance → rebuttal → judgment | ✅ High — fixed rounds, known cost | Formal report + recommendation |
| **debate-research** (explore mode) | Fixed 3-stage: perspective → integration → synthesis | ✅ High | Research report, no winner |
| **Multi-Agent Debate (MAD)** (Liang et al. 2023) | Agents iterate until convergence | ⚠️ Low — unbounded rounds | Emergent consensus |
| **Devil's Advocate** (AutoGen/CrewAI) | Dedicated Critic red-teams the main agent | ⚠️ One-sided | Critique only, no synthesis |
| **Single-agent pros/cons** | One LLM lists trade-offs | ✅ Fast | Shallow — no adversarial pressure |

**Where debate-research wins:**
- **Reproducible cost** — fixed rounds, predictable token budget
- **Evidence discipline** — confidence scores + source tags + reliability tier (A/B/C) per claim; judge/synthesizer weights by evidence quality, not rhetoric
- **Socratic pressure** (debate) — Phase 2 agents attack the opponent's *weakest premise*, not just surface counters
- **Information control** — Phase 2 disables `web_search`: rebuttals work on the fixed Phase 1 evidence base, preventing argument patching
- **No forced verdict** (explore) — synthesizer surfaces tensions and open questions instead of picking a winner when the answer is genuinely uncertain

## Install

```bash
npx clawhub@latest install debate-research
```

## Requirements

- OpenClaw with `sessions_spawn` + `sessions_yield` support
- At least one configured LLM provider
- `web_search` tool available (used in Phase 1)

## Further Reading

- `SKILL.md` — full parameter reference and execution pipeline
- `references/design-decisions.md` — rationale behind key design choices
- `references/workflows.md` — ASCII workflow diagrams for both modes
- `references/prompts.md` — exact prompt templates used in each phase
