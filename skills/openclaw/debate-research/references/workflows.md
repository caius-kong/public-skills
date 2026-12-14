# Workflow Diagrams

ASCII diagrams for both modes. Each box includes the key prompt fragment used at that step.

---

## debate mode

```
┌─────────────────────────────────────────────────────────┐
│  Phase 0a — Model Reachability Check                    │
│  sessions_spawn: "Reply OK" → probe each unique model   │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│  Phase 0b — Plan Presentation          ⏸ STOP           │
│  show: topic / roles×model / depth                      │
│  phases to run / evidence audit on|off|auto             │
│  → wait user confirm                                    │
└────────────────────────┬────────────────────────────────┘
                         │
          ┌──────────────▼──────────────┐
          │  Phase 1 — Stance Investigation  (parallel)   │
          │                                               │
          │  ┌───────────────────────┐  ┌──────────────────────────┐
          │  │  Proponent            │  │  Opponent                │
          │  │  ─────────────────    │  │  ─────────────────       │
          │  │  "You are a technical │  │  "You are a technical    │
          │  │  analyst. Argue FOR   │  │  analyst. Argue AGAINST  │
          │  │  [topic]. web_search. │  │  [topic]. web_search.    │
          │  │  {{word_budget}} wds" │  │  {{word_budget}} wds"    │
          │  │  ─────────────────    │  │  ─────────────────       │
          │  │  → Core Arguments     │  │  → Core Arguments        │
          │  │  → Opponent Weaknesses│  │  → Opponent Weaknesses   │
          │  │  → Counter-Attacks    │  │  → Counter-Attacks       │
          │  │  → source | tier      │  │  → source | tier         │
          │  └───────────────────────┘  └──────────────────────────┘
          └──────────────┬──────────────┘
                         │
          ┌──────────────▼──────────────────────────────────────────┐
          │  Phase 2 — Cross Rebuttal  (parallel)                   │
          │                                                         │
          │  ┌──────────────────────────┐  ┌──────────────────────────┐
          │  │  Proponent rebuttal      │  │  Opponent rebuttal       │
          │  │  ─────────────────       │  │  ─────────────────       │
          │  │  "Your opponent said:    │  │  "Your opponent said:    │
          │  │  [Opponent P1 output]    │  │  [Proponent P1 output]   │
          │  │  1. Point-by-point rbttl │  │  1. Point-by-point rbttl │
          │  │  2. Weakest premise attk │  │  2. Weakest premise attk │
          │  │  3. New attack vectors   │  │  3. New attack vectors   │
          │  │  ≤{{word_limit}} words"  │  │  ≤{{word_limit}} words"  │
          │  └──────────────────────────┘  └──────────────────────────┘
          └──────────────┬──────────────────────────────────────────┘
                         │
                  evidence_round?
                  /             \
           skip                  run
    (quick / false)       (true / auto+fact-dense)
           │                     │
           │     ┌───────────────▼──────────────────────────────┐
           │     │  Phase 2.5 — Evidence Audit  (1 agent)       │
           │     │  "Extract every factual claim.               │
           │     │  Tag each: [source-type] | [A/B/C tier]      │
           │     │  Do NOT judge. Only audit quality."          │
           │     └───────────────┬──────────────────────────────┘
           │                     │
           └──────────┬──────────┘
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│  Phase 3 — Neutral Judge  (1 agent)                             │
│  "You are a neutral analytical judge.                           │
│  Decision type: {{decision_type}}                               │
│  Produce:                                                       │
│    1. Strong Arguments Per Side                                 │
│    2. Exaggerated Claims Per Side                               │
│    3. Shared Limitations                                        │
│    4. Core Disagreements                                        │
│    5. Consensus Points                                          │
│    6. Recommendation  ← adapted to decision_type               │
│    7. Open Questions & Gaps                                     │
│    8. Scenario Selection Matrix                                 │
│    9. One-Sentence Summary"                                     │
└─────────────────────┬───────────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│  Phase 4 — Report Assembly  (orchestrator)                      │
│  # [topic]: Debate Research Report                              │
│  ## Core Arguments by Side                                      │
│  ## Cross Rebuttals                                             │
│  ## Evidence Audit                                              │
│  ## Neutral Judgment → Recommendation                           │
│  ## Open Questions & Gaps                                       │
│  ## Scenario Matrix                                             │
│  > One-line summary                                             │
└─────────────────────────────────────────────────────────────────┘
```

---

## explore mode

```
┌─────────────────────────────────────────────────────────┐
│  Phase 0a — Model Reachability Check                    │
│  sessions_spawn: "Reply OK" → probe each unique model   │
└────────────────────────┬────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────┐
│  Phase 0b — Plan Presentation          ⏸ STOP           │
│  show: topic / depth / mode suggestion                  │
│  auto-generate 3 perspectives if roles not set          │
│  → wait user confirm                                    │
└────────────────────────┬────────────────────────────────┘
                         │
  ┌──────────────────────▼──────────────────────────────────────────────┐
  │  Phase 1 — Perspective Investigation  (parallel, topic-adaptive)    │
  │                                                                     │
  │  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
  │  │  Analyst            │  │  Strategist          │  │  Critic             │
  │  │  e.g. Tech Feasibil │  │  e.g. Business/ROI   │  │  e.g. Risks/Blind   │
  │  │  ───────────────    │  │  ───────────────     │  │  ───────────────    │
  │  │  "Subject matter    │  │  "Subject matter     │  │  "Subject matter    │
  │  │  expert for:        │  │  expert for:         │  │  expert for:        │
  │  │  Tech Feasibility.  │  │  Business Impact.    │  │  Risks & Blind Spts │
  │  │  Explore [topic].   │  │  Explore [topic].    │  │  Explore [topic].   │
  │  │  NOT adversarial.   │  │  NOT adversarial.    │  │  NOT adversarial.   │
  │  │  {{word_budget}} w" │  │  {{word_budget}} w"  │  │  {{word_budget}} w" │
  │  │  ───────────────    │  │  ───────────────     │  │  ───────────────    │
  │  │  → Key Findings     │  │  → Key Findings      │  │  → Key Findings     │
  │  │  → source | tier    │  │  → source | tier     │  │  → source | tier   │
  │  │  → Gaps & OpenQs    │  │  → Gaps & OpenQs     │  │  → Gaps & OpenQs   │
  │  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘
  └──────────────────────┬──────────────────────────────────────────────┘
                         │
  ┌──────────────────────▼──────────────────────────────────────────────┐
  │  Phase 2 — Cross-Perspective Integration  (parallel)                │
  │                                                                     │
  │  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
  │  │  Analyst integrates │  │  Strategist integrt  │  │  Critic integrates  │
  │  │  ───────────────    │  │  ───────────────     │  │  ───────────────    │
  │  │  "Review others'    │  │  "Review others'     │  │  "Review others'    │
  │  │  findings.          │  │  findings.           │  │  findings.          │
  │  │  INTEGRATE not attk │  │  INTEGRATE not attk  │  │  INTEGRATE not attk │
  │  │  1. Blind spots     │  │  1. Blind spots      │  │  1. Blind spots     │
  │  │  2. Complementary   │  │  2. Complementary    │  │  2. Complementary   │
  │  │  3. Tensions        │  │  3. Tensions         │  │  3. Tensions        │
  │  │  ≤{{word_limit}} w" │  │  ≤{{word_limit}} w"  │  │  ≤{{word_limit}} w" │
  │  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘
  └──────────────────────┬──────────────────────────────────────────────┘
                         │
                  evidence_round?
                  /             \
           skip                  run
    (quick / false)       (true / auto+fact-dense)
           │                     │
           │     ┌───────────────▼──────────────────────────────┐
           │     │  Phase 2.5 — Evidence Audit  (1 agent)       │
           │     │  "Extract every factual claim.               │
           │     │  Tag each: [source-type] | [A/B/C tier]      │
           │     │  Do NOT judge. Only audit quality."          │
           │     └───────────────┬──────────────────────────────┘
           │                     │
           └──────────┬──────────┘
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│  Phase 3 — Neutral Synthesizer  (1 agent)                       │
│  "You are a neutral synthesizer.                                │
│  NOT to pick a winner.                                          │
│  Produce:                                                       │
│    1. Consensus Findings  (high/medium/low confidence)          │
│    2. Key Tensions  (perspA vs perspB | why unresolved)         │
│    3. Confidence Map  (per finding cluster)                     │
│    4. Open Questions & Gaps  ← merged from all P1 gaps          │
│    5. One-Sentence Summary                                      │
│    6. Scenario Matrix  ← optional, only if user requested"       │
└─────────────────────┬───────────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│  Phase 4 — Report Assembly  (orchestrator)                      │
│  # [topic]: Research Report                                     │
│  ## Key Findings by Perspective                                 │
│  ## Cross-Perspective Insights                                  │
│  ## Evidence Audit                                              │
│  ## Synthesis  (Consensus / Tensions / Confidence Map)          │
│  ## Open Questions & Gaps                                       │
│  > One-line summary                                             │
│  ## Scenario Matrix  (optional, only if user requested)         │
└─────────────────────────────────────────────────────────────────┘
```

---

## word budget reference

| depth    | Phase 1 word_budget | Phase 2 word_limit (per agent) | Phase 2 runs? |
|----------|--------------------|---------------------------------|---------------|
| quick    | ~200               | N/A                             | ❌ skip        |
| standard | ~400               | 300 × n_others                  | ✅             |
| thorough | ~600               | 400 × n_others                  | ✅             |
