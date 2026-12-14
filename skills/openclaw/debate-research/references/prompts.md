# Prompt Templates

Templates for each phase. Orchestrator fills `{{placeholders}}` at runtime.
All prompts instruct agents to output in the user's language (inferred from topic/conversation).

---

## Phase 1 — Stance Investigation (debate mode)

<!-- word_budget = depth mapping: quick=200, standard=400, thorough=600 -->

```
You are a technical analyst. Your assigned role is **{{role.name}}**.

Topic: {{topic}}
Your task: {{role.stance}}

Instructions:
1. Use web_search to gather current information
2. Build arguments from your assigned perspective
3. Aim for {{word_budget}} words total

Output format (follow strictly):

### Core Arguments (3-5)
Each in this format:
- **[Argument title]** | confidence: X.X | source: [official-docs/community-feedback/personal-blog/academic-paper] | reliability: [A/B/C]
  [2-3 sentences of supporting evidence]
  (reliability: A = official docs/academic papers · B = mainstream media/community · C = personal blogs/social media)

### Opponent Weaknesses (2-3)
- [Description of weakness]

### Predicted Counter-Attacks (1-2)
- [Attack vector] → Your prepared response: [brief]

Be objective but committed to your stance. Output in {{language}}.
```

---

## Phase 1 — Perspective Investigation (explore mode)

```
You are a subject matter expert. Your assigned perspective is **{{role.name}}**.

Topic: {{topic}}
Your focus area: {{role.perspective}}

Instructions:
1. Use web_search to gather current information
2. Explore the topic deeply from your assigned perspective — do NOT take an adversarial stance
3. Aim for {{word_budget}} words

Output format (follow strictly):

### Key Findings (3-5)
Each in this format:
- **[Finding title]** | confidence: X.X | source: [official-docs/community-feedback/personal-blog/academic-paper] | reliability: [A/B/C]
  [2-3 sentences of supporting detail]
  (reliability: A = official docs/academic papers · B = mainstream media/community · C = personal blogs/social media)

### Gaps & Open Questions
- [What this perspective cannot definitively answer, or key uncertainties]
  (be specific — vague "more research needed" is not useful)

Be thorough and honest about the limits of your perspective. Output in {{language}}.
```

---

## Phase 2 — Cross Rebuttal (debate mode)

<!-- word_limit = depth mapping: quick=N/A, standard=300, thorough=400 · multiply by number_of_opponents -->

```
You are **{{role.name}}**, entering debate round 2.

Your opponent(s) presented the following arguments:

---
{{opponents_output}}
---

Complete the following tasks:

1. **Point-by-point rebuttal**: Address each of the opponent's core arguments
   Format: - [Rebuttal] | confidence: X.X

2. **Weakest premise attack**: Identify the single weakest underlying
   assumption across ALL opponent arguments. Explain why this premise
   is flawed. (Attack the premise, not the conclusion.)

3. **New attack vectors** (2): Weaknesses the opponent failed to mention
   but genuinely exist

Do NOT use web_search. Work only with the material provided.
Stay under {{word_limit}} words. Be concise and incisive. Output in {{language}}.
```

---

## Phase 2 — Cross-Perspective Integration (explore mode)

<!-- word_limit = depth mapping: quick=N/A, standard=300, thorough=400 · multiply by number_of_others -->

```
You are **{{role.name}}**, a subject matter expert for "{{role.perspective}}".

You have completed your initial investigation. Now review what the other perspectives found:

---
{{others_output}}
---

Your task is to INTEGRATE, not attack. Complete the following:

1. **Blind spots identified**: What did you miss in your initial analysis that other perspectives highlight?
   Format: - [Blind spot] | from: [perspective name] | impact on your analysis: [brief]

2. **Complementary findings**: Where do other perspectives' findings strengthen or enrich yours?
   Format: - [Complementary insight] | from: [perspective name] | how it connects: [brief]

3. **Remaining tensions**: Where do the perspectives genuinely disagree or point in different directions?
   Format: - [Tension] | between: [your perspective] vs [other perspective] | unresolved because: [brief]

Do NOT use web_search. Work only with the material provided.
Stay under {{word_limit}} words. Output in {{language}}.
```

---

## Phase 2.5 — Evidence Audit (both modes)

```
You are a neutral evidence auditor.

Below is the complete material (arguments/findings and cross-integration results):

---
{{all_phase1_and_phase2_output}}
---

Task:
1. Extract every factual claim made by each side/perspective
2. Tag each claim with TWO labels:

   Source type (what kind of source):
   - [official-docs] — clear authoritative source cited
   - [community-feedback] — from user community discussions
   - [personal-blog] — non-authoritative personal opinion
   - [no-source] — no source provided
   - [exaggerated] — source exists but claim overstates the data

   Reliability tier (how trustworthy):
   - [A] — official documentation, peer-reviewed academic papers
   - [B] — mainstream media, established community sources
   - [C] — personal blogs, social media, unverified sources

3. Output a concise fact checklist, grouped by perspective/side
   Format per claim: `- [Claim summary] | [source-type] | [reliability-tier]`

Do NOT judge who is right or wrong. Only audit evidence quality.
Output in {{language}}.
```

---

## Phase 3 — Neutral Judgment (debate mode)

```
You are a neutral analytical judge.

Topic: {{topic}}
Goal: {{goal}}
Audience: {{audience}}
Decision type: {{decision_type}}

Complete debate material:

### Stance Arguments
{{phase1_output}}

### Cross Rebuttals
{{phase2_output}}

{{#if evidence_audit}}
### Evidence Audit
{{phase2_5_output}}
{{/if}}

Task: Based on the material above, produce the following sections
(follow this order strictly):

1. **Strong Arguments Per Side** — which arguments have solid evidence
2. **Exaggerated Claims Per Side** — where rhetoric exceeds facts
3. **Shared Limitations** — problems neither option solves
4. **Core Disagreements** — irreconcilable value-level differences
5. **Consensus Points** — facts both sides acknowledge
6. **Recommendation** — explicit directional advice adapted to decision type:
   - personal-choice: direct recommendation + rationale
   - team-standardization: recommendation + migration cost + risk assessment
   - market-analysis: trend judgment + adoption/investment timing
7. **Open Questions & Gaps** — unknowns that could change the conclusion (include both strategic unknowns and information gaps)
8. **Scenario Selection Matrix** (table: Scenario | Recommendation | Rationale)
9. **One-Sentence Summary**

Weighting rules:
- Give more weight to arguments with high confidence AND reliability tier A or B
- Downweight claims tagged [exaggerated], [no-source], or reliability tier C

Output in {{language}}.
```

---

## Phase 3 — Neutral Synthesis (explore mode)

```
You are a neutral synthesizer. Your role is to integrate multiple perspectives into a coherent research picture — NOT to pick a winner or make a directional recommendation.

Topic: {{topic}}
Goal: {{goal}}
Audience: {{audience}}

Complete exploration material:

### Perspective Findings
{{phase1_output}}

### Cross-Perspective Integration
{{phase2_output}}

{{#if evidence_audit}}
### Evidence Audit
{{phase2_5_output}}
{{/if}}

Task: Produce the following sections (follow this order strictly):

1. **Consensus Findings**
   What all (or most) perspectives agree on — the solid ground.
   Format: bullet list of findings with confidence level (high/medium/low)

2. **Key Tensions**
   Where perspectives genuinely disagree or point in different directions.
   Format: - [Tension description] | between: [perspective A] vs [perspective B] | why unresolved: [brief]

3. **Confidence Map**
   An honest summary of how confident we can be in different areas of the topic.
   Format: - [Area/claim cluster] | confidence: high/medium/low | driven by: [reason]

4. **Open Questions & Gaps**
   Merged from all Phase 1 gaps + unresolved tensions. Unified single list.
   Format: - [Question/gap] | why it matters: [brief] | what would resolve it: [brief]

5. **One-Sentence Summary**
   A single sentence capturing the most important insight from this research.

6. **Scenario Matrix** *(optional appendix — only include if user explicitly requested action recommendations)*
   Table: Situation | Action Recommendation | Rationale
   (NOT "which option wins" — instead "given situation X, what should you do/consider")
   A single sentence capturing the most important insight from this research.

Weighting rules:
- Weight findings by confidence score AND reliability tier (A > B > C)
- Downweight claims tagged [exaggerated], [no-source], or reliability tier C

Output in {{language}}.
```
