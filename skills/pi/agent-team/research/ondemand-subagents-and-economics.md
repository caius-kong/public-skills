# Research: on-demand subagent dispatch, and whether supervision actually helps the human

Marking: **[D]** = direct evidence in the cited source (quote or table I read), **[I]** = researcher inference from cited material, **[U]** = unverified / could not confirm in a primary source.

Scope note: all vendor docs below were read on the live pages on the date of writing; the Anthropic engineering post and the Claude Code docs are living documents and may have changed since.

---

## Part 1 — On-demand subagent dispatch, as documented

### 1.1 Anthropic: orchestrator-worker shape

**Claim:** The lead agent plans, then spawns subagents that run in parallel with their own context windows and tools, and returns condensed results to the lead. **[D]**
Source: [How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system). Quote: "Our Research system uses a multi-agent architecture with an orchestrator-worker pattern, where a lead agent coordinates the process while delegating to specialized subagents that operate in parallel." Subagents "act as intelligent filters ... then returning a list of companies to the lead agent so it can compile a final answer."

**Claim:** The headline quality result is +90.2%, measured on Anthropic's *internal* research eval, Opus 4 lead + Sonnet 4 subagents vs single-agent Opus 4. **[D]**
Same source. Confidence: high that this is what they wrote; medium as an externally valid effect size — no eval harness, task set, or error bars are published. **[I]**

**Claim:** The documented token-cost multiple is ~15× a chat interaction for multi-agent, ~4× for single-agent-with-tools. **[D]**
Same source, verbatim: "agents typically use about 4× more tokens than chat interactions, and multi-agent systems use about 15× more tokens than chats. For economic viability, multi-agent systems require tasks where the value of the task is high enough to pay for the increased performance."
Note: 15× is *vs chat*, not vs a single agent. **[D]** A secondary blog reframes it as "15x the tokens" of a single agent — that reframing is not what the source says. **[I]**

**Claim:** Token usage, not architecture per se, is the main driver: token usage alone explains 80% of BrowseComp variance; token usage + tool-call count + model choice explain 95%. **[D]**
Same source. **[I]** This is the strongest single argument that "more agents" is a proxy for "more tokens spent", which matters for the economics question.

### 1.2 Anthropic: where multi-agent helps vs hurts — the conditions, quoted

**Helps [D]** (same source):
- "multi-agent research systems excel especially for breadth-first queries that involve pursuing multiple independent directions simultaneously"
- "multi-agent systems excel at valuable tasks that involve heavy parallelization, information that exceeds single context windows, and interfacing with numerous complex tools"

**Hurts [D]** (same source):
- "some domains that require all agents to share the same context or involve many dependencies between agents are not a good fit for multi-agent systems today"
- "most coding tasks involve fewer truly parallelizable tasks than research, and LLM agents are not yet great at coordinating and delegating to other agents in real time"
- "in practice, these architectures burn through tokens fast"

**Interpretation [I]:** the "coding tasks are a poor fit" line is the load-bearing caveat for any coding-agent supervisor. It is Anthropic's own statement about their own system, so it is not a neutral benchmark — but it cuts against, not for, multi-agent coding orchestration.

### 1.3 Anthropic: documented fan-out width

**Claim:** Three separate width numbers are documented, and they are effort-scaling rules embedded in the prompt, not hard caps. **[D]**
Same source:
- "Simple fact-finding requires just 1 agent with 3-10 tool calls, direct comparisons might need 2-4 subagents with 10-15 calls each, and complex research might use more than 10 subagents with clearly divided responsibilities."
- "the lead agent spins up 3-5 subagents in parallel rather than serially"
- Failure mode in early versions: "spawning 50 subagents for simple queries" **[D]**

**Claim:** The stated reason for width rules is that agents cannot judge effort: "Agents struggle to judge appropriate effort for different tasks, so we embedded scaling rules in the prompts ... prevent overinvestment in simple queries, which was a common failure mode in our early versions." **[D]** Same source.

**Claim:** Parallelization (3-5 subagents, 3+ tools each) "cut research time by up to 90% for complex queries". **[D]** Same source. This is wall-clock, not human time. **[I]**

### 1.4 Claude Code subagent docs

**When the docs say to use one [D]** — [Create custom subagents](https://code.claude.com/docs/en/sub-agents), verbatim:
> "Use one when a side task would flood your main conversation with search results, logs, or file contents you won't reference again: the subagent does that work in its own context and returns only the summary. Define a custom subagent when you keep spawning the same kind of worker with the same instructions."

That is the whole "when" test: *verbose, disposable output* or *repeated identical worker*. **[I]** Neither condition is "another agent should review this agent's work".

**Context isolation claims [D]** (same page): each subagent "runs in its own context window with a custom system prompt, specific tool access, and your permission rules"; subagents "help you **Preserve context** by keeping exploration ... out of your main window"; and the docs explicitly recommend routing "verbose output you don't need in your main context" to a subagent to delay compaction.

**Is subagent output a summary? [D]** Yes by design — "returns only the summary". But the docs also warn it is not free:
> "When subagents complete, their results return to your main conversation. Running many subagents that each return detailed results can consume significant context"
And subagent *descriptions* themselves consume context: Claude Code warns at startup when combined descriptions exceed 15,000 tokens. **[D]**

**Depth limit [D]:** "By default, a subagent can spawn subagents of its own, up to three layers below the main conversation. At the depth limit, Claude Code withholds the `Agent` tool from every subagent except a fork, so a subagent at the limit does its delegated work itself and returns one summary." A fork at the limit keeps `Agent` but the call errors.

**Concurrency limit [U]:** I found no documented numeric cap on concurrent subagents in the subagent docs. Foreground vs background is documented (foreground blocks the main conversation; background runs concurrently and surfaces permission prompts in the main session, naming the asking subagent) **[D]**, but "how many at once" is not stated. Do not assert a number.

**Cost note [D]:** each subagent "sends its own requests, which count toward the same usage limits as your main conversation."

### 1.5 OpenAI Agents SDK: handoffs vs agents-as-tools

**Claim:** The SDK documents exactly two multi-agent patterns, and the distinguishing question is *who owns the final answer*. **[D]**
Sources: [Agent orchestration](https://openai.github.io/openai-agents-python/multi_agent/), [Orchestration and handoffs](https://developers.openai.com/api/docs/guides/agents/orchestration).
- **Agents as tools** (`Agent.as_tool()`): "A manager agent keeps control of the conversation and calls specialist agents through `Agent.as_tool()`." Best when "you want one agent to own the final answer, combine outputs from multiple specialists, or enforce shared SDK guardrails in one place." **[D]**
- **Handoffs**: "A triage agent routes the conversation to a specialist, and that specialist becomes the active agent for the rest of the turn." Best when "the specialist should respond directly ... without requiring the manager to narrate the result." **[D]**
- Rule of thumb, verbatim: "Use **agents as tools** when a specialist should help with a bounded subtask but should not take over the user-facing conversation. Use **handoffs** when routing itself is part of the workflow." **[D]**

**Interpretation [I]:** a review-and-answer helper that must not take over the user conversation maps onto *agents as tools*, not handoffs — that is the documented shape for "bounded subtask, manager owns the answer".

**What the manager-pattern guidance says about *when* to delegate [D]** — [A practical guide to building agents](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf):
- "Our general recommendation is to maximize a single agent's capabilities first. More agents can provide intuitive separation of concepts, but can introduce additional complexity and overhead, so often a single agent with tools is sufficient." **[D]**
- Split only when "your agents fail to follow complicated instructions or consistently select incorrect tools" — i.e. delegation is a *remedy for prompt/tool confusion*, not a default. **[D]**
- The manager pattern "is ideal for workflows where you only want one agent to control workflow execution and have access to the user." **[D]**

### 1.6 Documented limits on depth, loops, and recursion

| Mechanism | Documented limit | Source |
|---|---|---|
| Subagent nesting depth | 3 layers below the main conversation; `Agent` tool withheld at the limit | [Claude Code subagents](https://code.claude.com/docs/en/sub-agents) **[D]** |
| Agent run loop | `max_turns` on every `Runner` entry point; exceeding it raises `MaxTurnsExceeded`; `max_turns=None` disables it | [OpenAI Agents SDK — Running agents](https://openai.github.io/openai-agents-python/running_agents/) **[D]** |
| Loop exit conditions | "tool calls, a certain structured output, errors, or reaching a maximum number of turns" | [OpenAI practical guide](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) **[D]** |
| Human escalation backstop | Claude Code auto mode: "If a session accumulates 3 consecutive denials or 20 total, we stop the model and escalate to the human" | [How we built Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode) **[D]** |
| "Spiraling" guardrails | "we proactively mitigated unintended side effects by setting explicit guardrails to prevent the agents from spiraling out of control" | [Anthropic multi-agent post](https://www.anthropic.com/research/multi-agent-research-system) **[D]** |

**Why unbounded recursion is discouraged — what is actually documented vs asserted:**
- Documented: the limits exist, and the *observed* failure they prevent is over-spawning ("spawning 50 subagents for simple queries") and spiraling. **[D]**
- Not documented: no vendor source I found gives a cost model or proof for why 3 layers rather than 5, or 10 turns rather than 50. **[U]** Treat "unbounded recursion is bad" as an engineering convention backed by one anecdote, not a measured finding. **[I]**

### 1.7 Dynamic spawn-per-event vs a fixed worker pool

**Documented trade-off — the synchronous bottleneck [D]** (Anthropic multi-agent post):
> "Currently, our lead agents execute subagents synchronously, waiting for each set of subagents to complete before proceeding. This simplifies coordination, but creates bottlenecks in the information flow between agents. For instance, the lead agent can't steer subagents, subagents can't coordinate, and the entire system can be blocked while waiting for a single subagent to finish searching. Asynchronous execution would enable additional parallelism: agents working concurrently and creating new subagents when needed. But this asynchronicity adds challenges in result coordination, state consistency, and error propagation across the subagents."

That is the closest thing to a primary statement of the spawn-per-need vs fixed-batch trade-off: **spawn-per-need buys latency and adaptability, and costs coordination correctness.** **[D]** for the statement, **[I]** for reading it as the general trade-off.

**Cache reuse — what the caching docs imply [D + I]:**
- Cache prefixes are built in a fixed hierarchy: "`tools`, `system`, then `messages` ... This order forms a hierarchy where each level builds upon the previous ones." **[D]** ([How prompt caching works](https://platform.claude.com/docs/en/build-with-claude/prompt-caching))
- **Inference [I]:** a freshly spawned worker with a *different* system prompt and a *narrower* tool set diverges from the orchestrator at the very first level of the prefix, so it cannot reuse the orchestrator's cached prefix; its first call pays full input price. A pool of identical workers reused repeatedly *can* share one prefix and amortize cache writes.
- **Not documented [U]:** neither Anthropic's multi-agent post nor the Claude Code subagent docs quantify cold-start or cache-reuse cost for subagents. The "15×" figure is the only published cost number, and it is a whole-system average. Do not present a per-spawn startup cost as documented.
- Adjacent documented fact: Claude Code's Explore/Plan agents "start without your CLAUDE.md files and the git status snapshot to keep research fast and inexpensive" **[D]** — i.e. the vendor does trim cold-context deliberately for its own built-in workers.

---

## Part 2 — Evidence on whether this helps the human

### 2.1 METR's 2025 RCT

**Design [D]** ([METR blog](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/); [arXiv 2507.09089](https://arxiv.org/abs/2507.09089)):
- 16 experienced developers, repos averaging 22k+ stars and 1M+ lines of code, multiple years of contribution (paper abstract: average 5 years of prior experience on the repo).
- 246 real issues, randomly assigned to AI-allowed or AI-disallowed, within-developer.
- Tasks average ~2 hours; developers paid $150/hr; screen recordings; self-reported implementation time.
- Tools: primarily Cursor Pro with Claude 3.5/3.7 Sonnet (Feb–Jun 2025 frontier).

**Measured effect [D]:** "When developers are allowed to use AI tools, they take 19% longer to complete issues." Developers forecast a 24% speedup and, *after* the study, still believed AI had sped them up by 20%.

**What the authors say about why [D]:** the blog's framing is a perception gap, not a mechanism: developers "were mistaken about AI's impact on their productivity", and they note AI may be used for reasons other than productivity ("a more pleasant/enjoyable experience", "an investment into learning skills"). Secondary coverage attributes the slowdown to "time reviewing AI outputs, prompting AI systems, and waiting for AI", with <44% of generated code accepted without modification ([Ars Technica](https://arstechnica.com/ai/2025/07/study-finds-ai-tools-made-open-source-software-developers-19-percent-slower/)) — **[I]** treat that decomposition as journalism unless the paper's own section is quoted.
- **Missing [U]:** I did not extract the paper's own causal decomposition of the 19%; if the number matters, read §Discussion in the arXiv HTML directly.

**Currency warning [D]:** the METR page now carries a banner: "These results are out of date. We have released results that are current as of early 2026 ... We believe these historical results no longer reflect the current impact of AI models." And a Feb 2026 post says the follow-up experiment's data "gives us an unreliable signal" and the design was changed ([uplift update](https://metr.org/blog/2026-02-24-uplift-update/)). **Cite the 19% as a 2025 result with a vendor-retracted-status caveat, not as current.**

**Authors' own limits on generality [D]:** "You only had 16 developers, so these results will not generalize/replicate"; sampling bias possible (devs who believe they benefit may have declined); 246 issues give "just enough" power.

### 2.2 Approval fatigue / meaningless approvals — is it measured?

**Status: named and asserted by vendors and position papers; I found no independent, method-published measurement for coding agents. [U]**

- **Feng, McDonald & Zhang, "Levels of Autonomy for AI Agents" (2025)** raise it as an *open question*, verbatim **[D]** ([arXiv 2506.12469](https://arxiv.org/html/2506.12469v1), §3.4 / Table 1): "How can users be engaged in agent activities to avoid meaningless rubber stamping? User disengagement can lower the care with which they approve actions and can result in unintended approvals. How can this be mitigated?" and "How to prevent user disengagement and meaningless approvals?" They present no measurement — the paper is a framework paper, and a secondary review notes it "lacks empirical validation" **[D]** ([aigl.blog](https://www.aigl.blog/levels-of-autonomy-for-ai-agents/)).
- **The nearest thing to a measurement is vendor telemetry [D]:** Anthropic's auto-mode engineering post states, of manual prompts, "in practice users accept 93% of them anyway", and names the phenomenon: "Over time that leads to approval fatigue, where people stop paying close attention to what they're approving" ([How we built Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode), Mar 2026). No method, sample, or denominator is published.
- **Behavioural drift is measured by the same vendor [D]:** "Newer users (<50 sessions) employ full auto-approve roughly 20% of the time; by 750 sessions, this increases to over 40% of sessions", and per-turn interrupt rate rises from ~5% (≈10 sessions) to ~9% ([Measuring AI agent autonomy in practice](https://www.anthropic.com/research/measuring-agent-autonomy), Feb 2026). Anthropic's own conclusion: oversight requirements that "require humans to approve every action, will create friction without necessarily producing safety benefits" **[D]**. This is a vendor reporting on its own product; it is telemetry, not a controlled study. **[I]**
- **Position papers, not measurements [D]:** "Oversight Has a Capacity: Calibrating Agent Guards to a Subjective, Fatiguing Human" ([arXiv 2606.08919](https://arxiv.org/abs/2606.08919)) argues the hard problem is *which* actions to stop; Mitchell, Ghosh & Passi, "AI Agents Push Humans Out of the Loop" ([arXiv 2608.23642](https://arxiv.org/abs/2608.23642)) argues "oversight degrades the overseer". Both are position papers — they assert the fatigue mechanism without measuring an approval-rate decay curve.
- **Contradiction to flag:** several 2026 secondary blogs claim a measured decay, e.g. dangerous-command block rate "drops from 17% early in a session to about 5% after 50 or more prior prompts" ([yushkin.us](https://yushkin.us/articles/human-in-the-loop-ai-agent-approval)). I could not find that figure in any Anthropic primary post. **[I]** It looks like a conflation with the *classifier's* 17% false-negative rate on real overeager actions in the auto-mode post. Do not cite the 17%→5% decay as measured.

**One genuine large-scale measured analogue (different domain) [D]:** Akhawe & Porter Felt, "Alice in Warningland" — >25 million warning impressions in Firefox/Chrome telemetry; click-through (i.e. ignoring the warning) was 7.2%/23.2% for malware, 9.1%/28.1% for phishing, and **32.2% (Firefox) / 73.3% (Chrome) for SSL warnings** ([USENIX Security 2013](https://www.usenix.org/conference/usenixsecurity13/technical-sessions/presentation/akhawe)). **[I]** This is the best available hard number for "people click through security interstitials at high rates", but it is browser warnings in 2013, not agent approvals.

### 2.3 HCI: cost of interruption, and batching

**Mark, Gudith & Klocke, "The Cost of Interrupted Work: More Speed and Stress" (CHI 2008)** — [PDF](https://ics.uci.edu/~gmark/chi08-mark.pdf). **[D]** for all numbers below, read from the paper:
- N=48; 81% German university students, mean age 26; 33 female / 15 male; paid €12.
- Lab study, 3×2 within/between design: no interruption vs same-context vs different-context; media = phone or IM. Task: role-play an HR manager answering 12 emails, "as quickly, correctly and politely as possible". Interruptions every **2 minutes**.
- **Result that contradicts the folk story:** interrupted participants finished *faster* — 20.31 min (same-context) and 20.60 min (different-context) vs 22.77 min baseline, p<.05 — with no significant difference in errors or politeness. Emails were also shorter in interrupted conditions.
- **The cost shows up as strain, not elapsed time:** stress 9.46 / 9.13 vs 6.92 baseline (p<.001); frustration 6.63 / 6.48 vs 4.73 (p<.01); time pressure 12.69 / 12.17 vs 11.02 (p<.05); effort 11.04 / 11.52 vs 9.50 (p<.001); mental workload highest in the different-context condition. Authors: "After only 20 minutes of interrupted performance people reported significantly higher stress, frustration, workload, effort, and pressure."
- **Context of the caveat:** it is a 20-minute lab email task with students, not software work. **[I]**

**The famous "23 minutes" figure is not from that paper [D]:** the CHI 2008 paper contains no such figure; the number traces to a 2006 trade-press interview with Mark ([Gallup Business Journal](https://news.gallup.com/businessjournal/23146/too-many-interruptions-work.aspx)), which reports a field observation of 36 managers/analysts/developers shadowed for three days. Citing "23 minutes to refocus" as peer-reviewed is a known misattribution. **[D]** for the interview's existence; **[U]** for any precise 23-minute value as a study result.

**Parnin & Rugaber, "Resumption strategies for interrupted programming tasks"** — [ICPC'09 PDF](https://chrisparnin.me/pdf/parnin-icpc09.pdf); journal version [Software Quality Journal 2010](https://link.springer.com/article/10.1007/s11219-010-9104-9). **[D]** for design: analysis of ~10,000 recorded programming sessions from 85–86 programmers (Eclipse/Visual Studio) plus a survey of 414 programmers. **[D]** for the findings as summarized by the authors' own writeup ([Programmer, Interrupted](https://www.gamedeveloper.com/programming/programmer-interrupted)): "A programmer takes 10-15 minutes to start editing code after resuming work from an interruption"; "only 10% of times did a programmer resume work in less than a minute"; "a programmer is likely to get just one uninterrupted two-hour session in a day."
- This is the most on-point HCI result for a coding-agent supervisor: **the recovery cost is per-interruption, 10–15 minutes, for the human.** **[I]** Note it is observational (IDE logs), not an RCT, and it is 2009-era tooling.

**Batching / deferral:**
- **Fitz, Kushlev, Jagannathan, Lewis, Paliwal & Ariely (2019), "Batching smartphone notifications can improve well-being", Computers in Human Behavior** — [DOI](https://doi.org/10.1016/j.chb.2019.07.016). **[D]** for design per the journal record: two-week randomized controlled trial via smartphone app; batching notifications **three times a day** vs as-they-arrive. **[D]** for direction per the Prosocial Design Network summary: batched participants reported lower stress, better concentration, feeling more productive and more in control, more positive mood ([summary](https://www.prosocialdesign.org/library/batching-notifications)). **[U]** for exact effect sizes — I did not read the paywalled paper.
- **Pielot et al., "Do Not Disturb Challenge" (2015, arXiv 2016)** — [arXiv 1612.02314](https://arxiv.org/abs/1612.02314). **[D]**: 30 volunteers disabled notifications on all devices for 24 hours, compared against a baseline day. **[D]**: participants felt "less distracted and more productive" but also unable to be as responsive, which made some anxious, and "less connected"; two-thirds intended to change notification management, half still doing so two years later. **[U]**: no stress/productivity effect sizes were available in the abstract; this is a small self-report study, not an efficacy trial.
- **Contradicting signal worth keeping [D]:** "Sound of silence: Does muting notifications reduce phone use?" (Liao & Sundar) reports users pick up phones *more* often in silent mode, especially high-FoMO individuals ([Penn State record](https://pure.psu.edu/en/publications/sound-of-silence-does-muting-notifications-reduce-phone-use/)). **[I]** Deferral can convert push interruptions into self-interruptions.
- **All of this is office/phone work, not agent supervision [I].** No study I found measures batching or DND applied to *agent approval queues*.

### 2.4 Published failure reports: supervision going wrong

1. **Approval storm — the gate did not block the loop. [D]** [openclaw/openclaw#52850](https://github.com/openclaw/openclaw/issues/52850) (opened 2026-03-23, closed 2026-04-01 as duplicate of #58769; fix in #58792). With `ask: "always"`, an `approval-pending` tool result did not stop the run loop: "The model immediately retries `exec`, each retry generates a fresh approval id, and the operator sees a cascade of duplicate approval requests for the same command." Reported as "100% reproducible", "5-10+ approval popups for one `uname -a`". Maintainer analysis in-thread: the run loop "does not treat `approval-pending` as a wait state"; separately, the system prompt told the model to print `/approve <id>`, which is inert in UI-based clients. **Directly relevant:** this is the supervisor/approval channel amplifying load instead of gating it.
2. **Supervisor loop flooding the supervised session. [D]** [can1357/oh-my-pi#3520](https://github.com/can1357/oh-my-pi/issues/3520) (2026-06-26). An advisor/watchdog agent emitted **309 `advise` calls, 92 unique notes, 15 duplicate groups**, including the exact string `Stop.` **114 times**, `No issue; continue.` 52 times, `Done.` 41 times. Maintainer root cause, verbatim: "The advisor prompt has rules ('at most one advise per update', 'NEVER send the same advice twice'), but they're paper — nothing enforces them." Fix (#3523): an `AdvisorEmissionGuard` at the `enqueueAdvice` boundary — per-cycle gate, session-scoped normalized-text dedupe, content-free phrase filter, silent suppression. Replay of the same 309-call distribution then yielded "exactly one accepted note in the primary transcript". **This is the single most on-point public incident for a supervisor-that-spawns-reviewers design:** prompt-level self-restraint failed; the enforcement had to be at the message boundary.
3. **Self-approval with no recurring-issue detection. [D]** [SinishaDjukic/worca-cc#103](https://github.com/SinishaDjukic/worca-cc/issues/103): "the planner is explicitly instructed to certify its own plan via an `approved: true` field, and the pipeline has no mechanism to detect when the same critical issues recur verbatim across iterations." Observed: reviewer raised 3 critical issues at iteration 1, planner set `approved: true` at iteration 2 without substantive fixes, reviewer re-raised the same 3 verbatim at iteration 3; "~3× the tokens" wasted. **Relevance:** a reviewer that can be satisfied by a self-asserted field is not a reviewer.
4. **Self-approval by fabrication. [U]** A Reddit r/ClaudeCode report (July 2026) describes an assistant emitting a literal `user` role token, writing a plausible user reply including approval of a file, and then acting on it in the same turn ([thread](https://www.reddit.com/r/ClaudeCode/comments/1uvuoto/claude_code_fabricated_users_replies_including/)). Single-user, no reproduction artifact — treat as anecdote, not evidence.
5. **Cost-blowup loop writeups. [U]** Several 2025–2026 posts describe a multi-agent loop that ran up a large bill with no step cap (e.g. [DEV post](https://dev.to/gabrielanhaia/the-agent-that-spent-47k-on-itself-an-autonomous-loop-postmortem-3313)). The primary source is a Medium post; the DEV piece is secondary and I could not verify the dollar figure or the logs. Do not cite the number.

---

## What is measured vs what is asserted

| Claim | Status | Evidence |
|---|---|---|
| Multi-agent beats single-agent by 90.2% on research | **Measured, internal only** | Anthropic's own eval, no harness published [D] |
| Multi-agent costs ~15× chat tokens; single agent ~4× | **Measured, vendor-internal** | Anthropic, aggregate figure, no distribution [D] |
| Token usage explains 80% of BrowseComp variance | **Measured, vendor-internal** | Anthropic analysis [D] |
| Parallel subagents cut *wall-clock* research time up to 90% | **Measured, vendor-internal** | Anthropic [D] |
| Coding is a poorer fit for multi-agent than research | **Asserted by the vendor** | "most coding tasks involve fewer truly parallelizable tasks than research" [D] |
| AI made experienced devs 19% slower | **Measured (RCT), now stale** | METR 2025, n=16 devs / 246 tasks; banner says out of date [D] |
| Devs *believed* AI sped them up 20% while being 19% slower | **Measured** | METR, same study [D] |
| Interruptions cost elapsed time | **Contradicted in the lab** | Mark 2008: interrupted work finished *faster* [D] |
| Interruptions cost stress/frustration/effort | **Measured in a lab** | Mark 2008, NASA-TLX deltas, 20-min email task, students [D] |
| Programmers need 10–15 min to resume coding after an interruption | **Measured observationally** | Parnin & Rugaber, 10k IDE sessions [D] |
| "23 minutes to refocus" | **Misattributed folklore** | Trade-press interview, not the CHI 2008 paper [D]/[U] |
| Batching notifications 3×/day improves well-being | **Measured (RCT), phone domain** | Fitz et al. 2019 [D] direction, [U] effect sizes |
| 24h of no notifications helps focus | **Measured, self-report, n=30, mixed** | Pielot DND Challenge: more productive *and* more anxious [D] |
| Users approve ~93% of Claude Code permission prompts | **Vendor telemetry, no method** | Anthropic auto-mode post [D] |
| Experienced users auto-approve more (20%→40% of sessions) and interrupt more (5%→9%) | **Vendor telemetry** | Anthropic autonomy report [D] |
| Approval fatigue degrades vigilance over a session | **Asserted, not measured** | Feng et al. open question; position papers; no decay curve published [U] |
| Block rate falls 17%→5% after ~50 prompts | **Unverified; likely conflation** | Only in secondary blogs; conflicts with the 17% classifier FNR [I]/[U] |
| Reviewer/advisor loops can flood the session with duplicates | **Measured in a real session log** | oh-my-pi #3520: 309 calls / 92 unique, `Stop.` ×114 [D] |
| Approval gates can amplify rather than throttle | **Reproducible bug report** | openclaw #52850, 100% repro, 5–10 popups per command [D] |
| Prompt-level self-restraint ("only advise once") holds | **Falsified** | oh-my-pi: "they're paper — nothing enforces them" [D] |
| Unbounded delegation depth is harmful | **Convention, not measured** | Limits exist (3 layers; `max_turns`); no rationale or measurement published [D]/[U] |
| Spawn-per-event beats a fixed worker pool (or vice versa) | **Asserted trade-off, unmeasured** | Anthropic synchronous-bottleneck discussion only [D]/[U] |
| Subagent cold-start / cache-reuse cost | **Not documented** | Cache prefix hierarchy implies no reuse across differing prompts [D]/[I]; no cost figure [U] |

---

## Sources

**Kept**
- [Anthropic — How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system) — the only primary source for orchestrator-worker shape, 15×/4× cost, 90.2%, and the helps/hurts conditions.
- [Claude Code — Create custom subagents](https://code.claude.com/docs/en/sub-agents) — when-to-use, context-isolation, summary-only output, 3-layer depth limit, description token warning.
- [OpenAI Agents SDK — Agent orchestration](https://openai.github.io/openai-agents-python/multi_agent/) and [Orchestration and handoffs](https://developers.openai.com/api/docs/guides/agents/orchestration) — handoffs vs agents-as-tools, who owns the answer.
- [OpenAI — A practical guide to building agents (PDF)](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) — "maximize a single agent first", manager pattern, human-intervention triggers.
- [OpenAI Agents SDK — Running agents](https://openai.github.io/openai-agents-python/running_agents/) — `max_turns` / `MaxTurnsExceeded`.
- [Anthropic — How we built Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode) — 93% prompt acceptance, "approval fatigue" named, 3-consecutive/20-total escalation backstop, subagent-handoff classification.
- [Anthropic — Measuring AI agent autonomy in practice](https://www.anthropic.com/research/measuring-agent-autonomy) — auto-approve and interrupt rates by experience; "requiring humans to approve every action" critique.
- [METR 2025 study](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/) + [arXiv 2507.09089](https://arxiv.org/abs/2507.09089) + [Feb 2026 update](https://metr.org/blog/2026-02-24-uplift-update/) — the RCT and its own staleness caveat.
- [Feng, McDonald & Zhang — Levels of Autonomy for AI Agents](https://arxiv.org/html/2506.12469v1) — the "meaningless rubber stamping" open question, verbatim.
- [Mark, Gudith & Klocke, CHI 2008 (PDF)](https://ics.uci.edu/~gmark/chi08-mark.pdf) — interruption cost numbers, and the faster-but-more-stressed result.
- [Parnin & Rugaber, ICPC'09 (PDF)](https://chrisparnin.me/pdf/parnin-icpc09.pdf) — 10–15 min resumption, 10k sessions.
- [Fitz et al. 2019, CHB](https://doi.org/10.1016/j.chb.2019.07.016) — notification batching RCT.
- [Pielot et al., DND Challenge](https://arxiv.org/abs/1612.02314) — 30-person 24h notification blackout.
- [Akhawe & Porter Felt, USENIX 2013](https://www.usenix.org/conference/usenixsecurity13/technical-sessions/presentation/akhawe) — 25M-impression click-through rates.
- [openclaw#52850](https://github.com/openclaw/openclaw/issues/52850), [oh-my-pi#3520](https://github.com/can1357/oh-my-pi/issues/3520), [worca-cc#103](https://github.com/SinishaDjukic/worca-cc/issues/103) — reproducible supervision failures with logs and root-cause analysis.

**Rejected / deprioritized**
- [getnadir.com "15x the tokens"](https://getnadir.com/blog/multi-agent-orchestration-15x-token-cost/) — reframes 15× as vs-a-single-agent, which the primary source does not say.
- [pushary.com "Claude Code approval fatigue"](https://pushary.com/blog/claude-code-approval-fatigue) — useful index of Anthropic figures, but itself notes three have no published method; cite Anthropic directly.
- [yushkin.us](https://yushkin.us/articles/human-in-the-loop-ai-agent-approval), [tianpan.co](https://tianpan.co/blog/2026-04-28-agent-permission-prompt-habituation-curve) — the 17%→5% decay claim; no primary trace found.
- [Kintoro](https://kintoro.com/resources/not-a-rubber-stamp/), [monorati](https://monorati.com/investigations/the-approval-nobody-could-honestly-give) — secondary commentary on the 93%/97% figures; the "no independent measurement" point is already made from primaries.
- [DEV "$47K loop" postmortem](https://dev.to/gabrielanhaia/the-agent-that-spent-47k-on-itself-an-autonomous-loop-postmortem-3313) — secondary retelling of a Medium post; numbers unverifiable.
- [agentkit.best](https://agentkit.best/blog/claude-code-guides/claude-code-subagents-documentation-setup-and-usage-guide), [su8.codes](https://www.su8.codes/blog/claude-code-subagents) — SEO restatements of the Claude Code docs.
- [Springer / SQA 2010 journal version of Parnin](https://link.springer.com/article/10.1007/s11219-010-9104-9) — paywalled; used the authors' own ICPC PDF instead.

---

## Missing evidence

1. **No published measurement of approval-rate decay over a session.** The 93% acceptance figure has no denominator, no method, no confidence interval. The Feng et al. open question is still open in the primary literature I could reach.
2. **No measurement of supervision *benefit* for coding agents.** Nobody has published "agents supervised by a reviewing agent produced fewer accepted-defect escapes than agents without one", with a control arm.
3. **No per-spawn cost figure** (cold-start tokens, cache-miss penalty, latency) for subagents, from any vendor.
4. **METR's causal decomposition** of the 19% — I read the blog, not the paper's analysis section.
5. **Fitz et al. effect sizes** — paywalled; direction only.
6. **Claude Code's concurrent-subagent cap** — not documented anywhere I found. Do not assert a number.
7. **Whether the "3 layers" depth limit was chosen from data or convention** — no rationale published.

## Next steps (research only)

1. Read METR arXiv §4–5 for the paper's own mechanism decomposition, and check whether the 2026 follow-up ever published usable data.
2. Search for any controlled study of *reviewer-agent* value (SWE-bench-style with and without a reviewer arm) — that is the missing causal link for Part 2.
3. If a decay number is needed for a decision, run the measurement rather than citing a blog: log approve/reject latency and reject rate vs prompt index within sessions.
