---
name: debate-research
description: "Multi-perspective structured debate or research for complex topics. Spawn parallel subagents with opposing stances (debate) or complementary perspectives (explore/research), cross-inject results, then synthesize into a report. Use when: (1) user asks for deep comparison, pros/cons, or X vs Y analysis — use debate mode, (2) user asks for multi-angle research, exploration, or investigation — use explore mode. NOT for: simple factual lookups or quick opinion questions."
---

# Debate Research

## 两种模式定义（必读，优先于所有实现细节）

本 skill 覆盖两种本质不同的工作模式，名称 `debate-research` 包含两层含义：

| 模式 | 核心机制 | 适合任务类型 | 产出 |
|------|----------|------------|------|
| **Debate** | 多个模型带**不同立场**看同一问题，立场对抗 | 争议性/取舍性问题（A vs B、要不要做 X、方案甲 vs 方案乙） | 通过正反碰撞形成判断 |
| **Explore** | 多个模型从**不同视角**探索同一主题，视角扩展 | 探索性/调研性问题（摸清设计空间、多角度理解复杂主题） | 多视角研究地图，不是裁决 |

**选择规则（未指定 mode 时必须先判别）：**
- 问题天然有正反、优劣、取舍？→ **debate**
- 想先看全貌、补视角，不急着裁决？→ **explore**

> ⚠️ 两种模式机制不同、产出不同，不可混用。agent 在未收到明确 mode 时，必须判别任务类型后再进入对应流程，禁止默认进入 debate 流程。

## Skip Heuristic (Self-Check)

Before Phase 0, the agent must evaluate the topic complexity:
- If topic is **common knowledge** or **opinionated without data needs** (e.g., "iPhone vs Android"), AND the agent already has high-confidence answers:
- **Action**: Prompt the user first. "I can answer this directly with existing knowledge. Do you still want a multi-agent debate (standard skill flow) or a direct summary?"
- Do NOT skip without asking.

## Input Parameters

Collect from user before starting. Only `topic` is required; all others have defaults.

| Param | Required | Default | Description |
|-------|----------|---------|-------------|
| `topic` | yes | — | Debate/research subject |
| `mode` | no | null（必须判别） | `debate`（立场对抗，形成判断）/ `explore`（视角探索，形成研究地图）— 未指定时见上方选择规则 |
| `depth` | no | "standard" | `quick` / `standard` / `thorough` — applies to both modes; see Depth Matrix below |
| `roles` | no | mode-dependent | 2-4 role objects: `{name, stance/perspective, model?}`. debate default: Proponent + Opponent. explore default: auto-generated from topic (see Phase 1). |
| `goal` | no | inferred | What question to answer |
| `audience` | no | "self" | Who reads the report: self / team / public |
| `decision_type` | no | "personal-choice" | personal-choice / team-standardization / market-analysis. Ignored in explore mode. |
| `evidence_round` | no | "auto" | false / true / auto. Explicit true/false overrides depth; auto = depth-driven. |
| `confirm_plan` | no | true | Show plan and wait for user OK before execution |
| `model` | no | inherit | Global subagent model; role-level override takes priority |
| `output_path` | no | null | File path for report; null = return in conversation |

**Implicit parameter:** `language` — inferred from the user's topic/conversation language.

### Depth Matrix (both modes)

| depth | Phases executed | Word budget/role | Evidence Audit |
|-------|----------------|-----------------|----------------|
| `quick` | Phase 1 only | ~200 words | skip (unless `evidence_round: true`) |
| `standard` | Phase 1 + 2 | ~400 words | auto (topic-driven heuristic) |
| `thorough` | Phase 1 + 2 + Phase 2.5 (forced) | ~600 words | forced |

Phase 2 word limit scales with depth: `300/400 × number_of_opponents` words per agent (standard/thorough; quick skips Phase 2).

**Priority rule:** explicit `evidence_round: true/false` overrides depth-derived audit setting.

## Example User Prompts

- `Claude Code vs OpenCode (gpt-5.4, claude-4.6-sonnet)` → debate mode
- `Research the challenges of LLM enterprise adoption` → explore mode

## Execution Pipeline

### Phase 0 — Pre-flight

**Step 0a: Model reachability check**

Collect all unique models. Probe each via `sessions_spawn` with a minimal task ("Reply OK").

If probe fails:
- User-specified model → **abort**, report failure, suggest alternatives
- Default-assigned model → warn, fall back to session default, continue

**Step 0b: Plan presentation** (if `confirm_plan: true`)

Present:
- Topic + inferred mode. If mode not specified, suggest based on topic keywords: "vs/compare/which is better" → debate; "research/explore/investigate" → explore
- Role × model assignment table
- `depth` level + which phases will execute
- Evidence audit: on/off/auto (rationale if auto)
- Estimated subagent call count

**[STOP — wait for user confirmation]**

Any inbound message that is NOT a clear confirmation → treat as correction, re-present plan.

If `confirm_plan: false`, skip to Phase 1.

---

### Phase 1 — Investigation (parallel)

Spawn one subagent per role, **all in parallel**.

**debate mode:** Each agent argues its assigned stance. Uses web_search.

**explore mode:**
- If `roles` not specified: orchestrator auto-generates 3 topic-adaptive perspectives (e.g., for a tech topic: Technical Feasibility / Business Impact / Risk & Blind Spots; for an ethics topic: Ethical Framework / Practical Implications / Stakeholder Impact). Roles adapt to topic domain.
- **角色生成约束**：视角必须彼此非重叠、覆盖不同分析维度；禁止把正反立场（proponent/opponent）误生成为 explore 角色——那是 debate 模式的结构，不是 explore 的视角扩展。
- Each agent is a "subject matter expert" for its perspective — no adversarial stance.
- Task: deep exploration from assigned perspective. Output: key findings + confidence + sources.

**Required output format (explore):** (aim for `{{word_budget}}` words per role)
```
### Key Findings (3-5)
- [Finding] | confidence: X.X | source: [tag] | reliability: [A/B/C]
  [2-3 sentences]

### Gaps & Open Questions
- [What this perspective cannot answer / uncertainties]
```

Use `sessions_spawn` + `sessions_yield` to wait for all completions.

**Error handling:** Agent timeout → mark `[INCOMPLETE]`, continue pipeline.

---

### Phase 2 — Cross Integration (parallel)

Spawn one subagent per role, **all in parallel**.

Each agent receives all other roles' Phase 1 output.

**debate mode:** Cross-rebuttal (attack opponent arguments).

**explore mode:**
- Task: integrate other perspectives' findings, identify own blind spots, find complementary insights
- NOT adversarial — cross-complement, not cross-attack
- Word limit: `[200/300/400 by depth] × number_of_others` words per agent

**Error handling:** Agent timeout → mark `[INCOMPLETE]`, continue.

---

### Phase 2.5 — Evidence Audit (conditional)

Triggered when: `evidence_round: true` OR (`evidence_round: auto` AND `depth ≠ quick` AND topic is fact-dense).

Auto-enable heuristic: topic involves performance benchmarks, cost comparisons, security assessments, market data, or quantitative metrics.

Spawn 1 subagent as "evidence auditor":
- Input: all Phase 1 + Phase 2 output
- web_search: disabled
- Task: extract every factual claim, tag each:
  - Source type: `[official-docs] [community-feedback] [personal-blog] [no-source] [exaggerated]`
  - **New — reliability tier** (new column, not replacement): `A` (official docs/academic papers) / `B` (mainstream media/community) / `C` (personal blogs/social media)
- Output: concise fact checklist with both source type tag AND reliability tier

---

### Phase 3 — Synthesis / Judgment

Spawn 1 subagent.

**debate mode:** Neutral judge. Produces recommendation (pick winner/direction).

**explore mode:** Neutral synthesizer. **NO winner selection.**

**explore mode only — required output:**
1. **Consensus Findings** — what all perspectives agree on
2. **Key Tensions** — genuine disagreements between perspectives
3. **Confidence Map** — overall confidence per finding cluster
4. **Open Questions & Gaps** — merged gaps from all perspectives
5. **One-Sentence Summary**
6. **Scenario Matrix** *(optional appendix, explore only)*: Situation → Action Recommendation → Rationale — 仅当用户明确需要行动建议时输出

Input: Phase 1 + Phase 2 + Phase 2.5 (if available). web_search: disabled.

---

### Phase 4 — Report Assembly

Orchestrator assembles all outputs into Markdown.

**explore mode report structure:**
```markdown
# [topic]: Research Report

> **Date**: YYYY-MM-DD
> **Method**: Multi-agent explore (debate-research skill)
> **Mode**: explore | **Depth**: [depth]
> **Perspectives**: [role1] | [role2] | [role3]
> **Audience**: [audience]
> **Completion**: [success | degraded-success | aborted]

## Key Findings by Perspective
[Phase 1 output, organized by perspective]

## Cross-Perspective Insights
[Phase 2 output — complementary findings and identified blind spots]

## Evidence Audit
[Phase 2.5 output with reliability tiers, or "Not requested"]

## Synthesis
[Phase 3 sections 1-3: Consensus / Key Tensions / Confidence Map]

## Open Questions & Gaps
[Phase 3 section 4 — merged]

## Scenario Matrix
[Phase 3 section 5]

> **One-line summary**: [Phase 3 section 6]
```

**debate mode report structure:** unchanged (see original).

If `output_path` specified → write file. Otherwise → return in conversation.

---

## Completion States

| State | Condition | Behavior |
|-------|-----------|----------|
| `success` | All phases completed normally | Full report |
| `degraded-success` | 1+ agents timed out or `[INCOMPLETE]` | Report with degradation note |
| `aborted` | Model pre-check failed / user cancelled | No report; return error summary |

## Prompt Templates

See `references/prompts.md` for exact prompt templates used in each phase.

## Workflow Diagrams

See `references/workflows.md` for ASCII workflow diagrams (debate mode + explore mode) with per-step prompt annotations.
