# Patrol Landscape: autonomous supervisor for long-running coding agents

Primary sources only (official docs, specs, source repos, papers). Legend: **[D]** direct evidence · **[I]** researcher inference · **[U]** unverified.

**Design target:** a supervisor that stands in for a human, keeps multiple long-running coding agents moving until their tasks complete, and does not race the human. A recorded-but-**unconfirmed** v1 proposal (60 s grace after new user messages, no focused-pane detection, answer questions + permission requests, refuse scope/acceptance/budget/external actions) is used in §3 only as a mapping target — not an adopted decision.

---

## 1. Named patterns, and what each actually does

### 1.1 Sheridan & Verplank levels (1978) — the origin scale

Ten levels of *decision and action selection* automation **[D]**, verbatim: 1 no assistance, human decides all · 2 offers a complete set of alternatives · 3 narrows to a few · 4 suggests one · 5 executes that suggestion **if the human approves** · 6 **allows the human a restricted time to veto before automatic execution** · 7 executes automatically, then informs · 8 informs only if asked · 9 informs only if it decides to · 10 decides everything, ignoring the human.

Source: MIT 16.422 lecture 1 slide 12 (Cummings), reproducing Sheridan & Verplank — `https://ocw.mit.edu/courses/16-422-human-supervisory-control-of-automated-systems-spring-2004/6cb73391272fcbf537e50790c002d186_020504hmancenter.pdf`; original report DTIC ADA057655, 1978-07-15, `https://doi.org/10.21236/ada057655`.

It is a scale for **one decision step**, not a system rating. **L6 is the only level in the HCI canon that describes "act unless the human intervenes inside a time window"** — the patroller's core move. [D] for the text; [I] for that reading.

### 1.2 Parasuraman / Sheridan / Wickens (2000) — four dimensions, not one slider

Automation applies independently to (1) information acquisition, (2) analysis, (3) decision & action selection, (4) action implementation; each gets its own level. Introduces **adaptive automation** (level varies at runtime with situational demand). **[D]** `http://www.geocities.ws/tgsrao/parasuraman.pdf` (IEEE T-SMC-A 30(3):286–297, DOI 10.1109/3468.844354). Verbatim: "at a higher level 6, the system gives the human only a limited time for a veto before carrying out the decision choice." Explicitly non-prescriptive: "the model should not be treated as a static formula or as a prescription." **[D]**

### 1.3 Feng / McDonald / Zhang (2025) — L1–L5 for LLM agents, framed by user role

**[D]** arXiv:2506.12469 `https://arxiv.org/abs/2506.12469`. Levels and their *must-have controls*:
- **L1 operator** — user-managed planning; invocation or approval before actions.
- **L2 collaborator** — bidirectional control transfer; shared representation of progress.
- **L3 consultant** — rich feedback elicitation *in addition to* simple approvals.
- **L4 approver** — "Agent requests user involvement only when it reaches a failure or high-risk state, or requires approval from user"; controls: approval elicitation for consequential actions + *customizable conditions for seeking approval*.
- **L5 observer** — "no means for user involvement"; monitoring via activity logs; only control is an emergency off-switch.

Two of its own open questions land on the patroller **[D]**: "How to prevent user disengagement and meaningless approvals?"; "How to detect consequential actions to seek approval for if not pre-specified by user?" And the strongest academic argument against full autonomy here **[D]**: at L5 "simple errors can compound over multiple steps without user intervention"; "the risks of L5 agents may outweigh the benefits in most cases" — L5 is defensible mainly inside a sandbox. Also proposes **autonomy certificates** (a declared *maximum* permitted level) for single- and multi-agent systems. The certificate is per-agent; **no level is defined for a supervisor acting on another agent's behalf** (§4).

### 1.4 Kubernetes controller / reconciliation loop

"A controller is a control loop that watches the state of your cluster, then makes or requests changes where needed ... tries to move the current cluster state closer to the desired state." **[D]** `https://kubernetes.io/docs/concepts/architecture/controller/`

Loop-safety rules, all **[D]** from `https://raw.githubusercontent.com/kubernetes/community/main/contributors/devel/sig-api-machinery/controllers.md`:
- **"Level driven, not edge driven."** You cannot assume you saw `false → true`; only the current value. Remedy: write the decision basis into the object's `status` so a restarted controller can re-derive it.
- **"Operate on one item at a time."** `workqueue` "guarantee[s] that no two goroutines will work on the same item at the same time."
- **"There are other actors in the system."** Absence of an object does not mean nobody changed it.
- **Leader election is not correctness:** "even when using leader election it is still possible — although very unlikely — that multiple copies of your controller may be active."
- Rate-limited requeue as the anti-hotloop mechanism; `ObservedGeneration` records "I processed this version"; labels disambiguate controllers touching the same object kind.

### 1.5 Erlang/OTP supervision trees — escalation with a budget

Strategies `one_for_one | one_for_all | rest_for_one | simple_one_for_one`. **[D]** `https://www2.erlang.org/documentation/doc-12.0.2/doc/design_principles/sup_princ.html`

**Maximum restart intensity** is the escalation trigger and the most transferable idea: *"If more than MaxR number of restarts occur in the last MaxT seconds, the supervisor terminates all the child processes and then itself ... When the supervisor terminates, then the next higher-level supervisor takes some action. It either restarts the terminated supervisor or terminates itself."* **[D]**

Defaults `intensity => 1`, `period => 5`. Documented nesting trap **[D]**: "the total number of restarts (before the top level supervisor gives up ...) will be the **product** of the intensity values of all the supervisors above the failing child process" — worked example 10 × 10 → 100 restarts. Also `auto_shutdown` (`never | any_significant | all_significant`), with a warning that an auto-shutdown supervisor must not be a `permanent` child or it thrashes the parent's budget. **[D]**

### 1.6 Fencing tokens / idempotency keys / CAS

- **Fencing token** (Kleppmann): a number that increases on every lock acquisition, sent with every write; "the storage server remembers that it has already processed a write with a higher token number (34), and so it rejects the request with token 33." Requires "the storage server to take an active role in checking tokens." Redlock "does not have any facility for generating fencing tokens", so it is unsafe where correctness depends on the lock. **[D]** `https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html`
- **Idempotency key**: "a unique value generated by the client which the resource uses to recognize subsequent retries of the same request"; "MUST be unique and MUST NOT be reused with another request." **[D]** `https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09`
- **Optimistic concurrency**: operational form is Kubernetes `resourceVersion` / `ObservedGeneration` (§1.4). **[D]**

### 1.7 Incident escalation policies — the timers that actually exist in shipping software

**PagerDuty** **[D]** `https://docs.pagerduty.com/incident-management/schedules/escalation-policies`: first rule notified **immediately, no delay** ("There is no setting to delay this initial notification"); "escalates after ___ min" = the per-rule **escalation timeout** — time to *acknowledge, resolve, or reassign* before moving to the **next** rule; **default 30 minutes**; **minimum 3 minutes** when a level has multiple targets; ack "stops the policy from escalating and pauses further notifications" but "does not resolve the incident"; if an acknowledged incident re-triggers it "resumes following the escalation policy"; repeat up to **nine times**; low-urgency incidents "will not automatically move to higher escalation levels if no one acknowledges it." A separate **Acknowledgement Timeout** service setting exists — full sentence not retrievable **[U]** (`https://docs.pagerduty.com/incident-management/services/configurable-service-settings`).

**Opsgenie** **[D]** `https://support.atlassian.com/opsgenie/docs/acknowledge-and-unacknowledge-an-alert/`: "Acknowledge ... prevents escalation according to the defined escalation rules. The user who Acknowledges an alert becomes the owner of that alert." Rules can be conditioned on ack state so unacked alerts re-notify (`https://support.atlassian.com/opsgenie/docs/alert-notifications-flow/`).

**The critical negative finding.** Asked "is it possible to auto-acknowledge alerts?", an Atlassian answer: "It isn't currently possible to auto-acknowledge alerts and **that's by design**. In Opsgenie, the acknowledged state is there to explicitly indicate 'I have seen this alert and acknowledge it exists.'" **[D]**, community-forum source → **confidence: medium**. `https://community.atlassian.com/forums/discussion/1482950/is-it-possible-to-auto-acknolwedge-alerts`

**[I]** The most on-point prior art for "automated responder acks before the human": the incident industry has the mechanism, considered it, and refused it — ack is a *human attestation*, not a routing signal. A patroller that acks on the human's behalf is a different object and needs a different name (e.g. "claimed"), or it corrupts every downstream metric.

### 1.8 Claude Code hooks — the richest documented surface for acting "on behalf of" a human

**[D]** `https://code.claude.com/docs/en/hooks.md`
- `PermissionRequest` — "Runs when Claude Code is about to ask you for permission to use a tool." Its decision object carries `behavior: "allow" | "deny"`: `"allow"` grants the permission, `"deny"` denies it, and "The hook can't approve what a deny rule refuses."
- `PreToolUse` may return `hookSpecificOutput.permissionDecision: "allow"` → "the tool runs without prompting". But "A hook that returns `allow` doesn't skip the deny-rule and ask-rule steps"; and "PreToolUse hook decisions don't bypass permission rules" (`https://code.claude.com/docs/en/permissions`). A hook is an **additive** gate, never an override of policy. **[D]**
- `Notification` matcher values enumerate exactly the states a supervisor would watch: `permission_prompt`, `idle_prompt`, `agent_needs_input`, `agent_completed`, `quota_auto_resume_fired`, `quota_auto_resume_stale`, `quota_auto_resume_disabled`, `elicitation_dialog`, `auth_success`. **[D]**
- **A real documented timer:** the `permission_prompt` notification "only [fires] after the prompt has waited about six seconds." **[D]** The closest thing in any harness to a documented grace period before telling a third party a human is needed.
- `TeammateIdle` fires "When an agent team teammate is about to go idle" — a *pre*-idle hook, i.e. the documented moment to intervene before an agent stalls. Hooks also run **inside subagents** with `agent_id` / `agent_type` on the input; `allowManagedHooksOnly` restricts which hooks run. **[D]**

**[I]** Claude Code gives a per-tool-call approve/veto surface, but answering the model's *conversational* questions only works by echoing `AskUserQuestion.answers` through `updatedInput` — documented as an allow-hook capability ("echo back the original `questions` array and add an `answers` object"). **[D]**

### 1.9 Codex CLI — `approve-for-me`: a shipping automated approval responder

- `approval_policy = "on-request" | "never" | { granular = { sandbox_approval, rules, mcp_elicitations, request_permissions, skill_approval } }`; `sandbox_mode = "read-only" | "workspace-write" | "danger-full-access"`. **[D]** `https://learn.chatgpt.com/docs/config-file/config-reference` (snippet).
- `--ask-for-approval` / `-a`: "Control when Codex pauses for human approval before running a command." **[D]**
- `--approve-for-me, --not-so-yolo`: "Use automatic approval review with `on-request` approvals and the `workspace-write` sandbox"; mutually exclusive with `--sandbox`. **[D]** `https://learn.chatgpt.com/docs/cli/reference.md` (snippet).
- **Auto-review**: "Auto-review sends eligible approval requests to a **separate reviewer agent** ... The reviewer decides whether those actions can proceed. Auto-review only applies when approvals are interactive." **[D]** snippet from `https://learn.chatgpt.com/docs/sandboxing/auto-review` — page body unfetchable, **confidence: medium**, wording approximate.
- `codex exec` "defaults to the `read-only` sandbox with approval policy `never` ... nothing waits for a human." **[D]** `https://learn.chatgpt.com/docs/non-interactive-mode` (snippet).

**[I]** Strongest existing precedent for the patroller's core mechanism: a *separate agent* whose only job is to adjudicate another agent's approval requests. Guards: scoped to interactive prompts, and sandbox / command rules still decide which actions ever reach it.

### 1.10 Cursor — Run Modes and Cloud Agents

Run Modes under Settings → Agents → Approvals & Execution: **Auto-review / Allowlist / Run Everything**; `permissions.json` configures allowlists and "steer[s] the Auto-review mode classifier". **[D]** for existence and filename — `https://prod.cursor.com/docs/reference/permissions` (fetch error; text via snippet only, **confidence: medium**). Cloud Agents run in isolated VMs, auto-run terminal commands, and can be triggered by cron / PR events / Slack / Linear / webhooks **[D]** `https://cursor.com/blog/automations`. The "no approval in cloud" contrast comes from a third-party comparison (`https://blaxel.ai/blog/cursor-background-agents`) → **[U]**.

### 1.11 GitHub Copilot cloud agent — the anti-self-approval guard

Assign an issue → agent works → "raise a pull request, then request a review from you when it's finished." **[D]** `https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-on-github`

**Guard against an actor approving its own work:** "your approval of a Copilot pull request won't count toward the required number. Another reviewer must approve the pull request before it can be merged." **[D]** `https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/review-copilot-output`

**Guard against acting before review:** "By default, GitHub Actions workflows will not run automatically when Copilot pushes changes to a pull request"; a human approves the run, admins may opt out. **[D]** `https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/configuring-agent-settings`

**[I]** "Your approval doesn't count" is the only *normative* statement found anywhere that a delegate's approval must not be fungible with the principal's — the exact guard a patroller needs.

### 1.12 Devin Bots — own an outcome, with an explicit Needs-you queue

"The Bot starts these sessions and monitors them"; it "plans the work, starts a Devin session for each piece, **follows up on those sessions**, and comes back to you when something needs you." **[D]** `https://docs.devin.ai/work-with-devin/bots`

**"Needs you"** is a *typed* escalation queue **[D]**: `Decision` (pick an option; "The Bot marks the one it recommends"), `Review PR`, `Merge PR`, `Permission request` ("a change the Bot can't make alone, such as new access, an automation, a network host, or a usage limit increase"), `Report`/`FYI`. Items can be replied to in free text, snoozed, or dismissed. "A Bot asks before it takes on new access." Automations can run "without a message from you" and "may ask you to approve it before it takes effect." **[D]**

**[I]** Closest shipped analogue: follow-up + typed escalation. It **queues** escalations; it does not auto-answer them.

### 1.13 Factory Missions + Autonomy Level

**Autonomy Level** `Off | Low | Medium | High`, orthogonal to interaction mode **[D]** `https://docs.factory.com/autonomy-and-safety/auto-run`: Off = built-in read tools + policy-allowed commands; Low = file edits + low-risk commands/MCP; Medium = + reversible workspace changes, pushes, PRs (`git commit`, `git push`, `gh pr create`); High = high-risk "unless command policy, a sandbox rule, or an org control requires a stop or approval". `--skip-permissions-unsafe` skips prompts but command *blocks* still apply. Org cap `maxAutonomyLevel`. Policy precedence `block > ask > allow`. **[D]**

**Mission Mode** runs "a mission orchestrator session with Mission Control"; workers "use their own configured model and autonomy settings"; there are also **validators**. **[D]** `https://docs.factory.com/missions/overview`, `https://docs.factory.com/autonomy-and-safety/specification-mode.md`

**The explicit anti-fire-and-forget statement:** "Missions are not fire-and-forget. The orchestrator is an agent, and you can talk to it. When something goes wrong, pause the orchestrator, describe what you are seeing in plain language, and ask it to recover." **[D]** Vendor's own open questions **[D]**: "Is parallelization necessary?"; "Long-running plans accumulate errors. What validation and correction strategies work best at each stage?"; "How aggressive should the orchestrator be?"

Nothing in the autonomy doc mentions human presence, focus, or idle state — searched full page text for `human`, `supervis`, `unattended`, `present`: no matches. **[D] by absence.**

### 1.14 OpenHands — risk-thresholded confirmation

A **confirmation policy** (when approval is required) plus a **security analyzer** (risk classification). Levels `LOW | MEDIUM | HIGH | UNKNOWN`; `ConfirmRisky` takes a `threshold` defaulting to `HIGH` and `confirm_unknown` defaulting to `true`. **[D]** `https://docs.openhands.dev/sdk/guides/security` + `.../conversations/set-conversation-confirmation-policy`. **[I]** `confirm_unknown: true` is the only explicit *fail-closed* default for unclassifiable actions found.

### 1.15 OSS parallel-agent orchestrators — what they actually implement

| Tool | Mechanism | Auto-approves for the human? | Source |
|---|---|---|---|
| `claude-squad` | tmux + per-task git worktree; "Complete tasks in the background (including yolo / auto-accept mode!)"; "Review changes before applying them" | Yes, opt-in via the *agent's own* yolo flag; no supervisor logic | `https://github.com/smtg-ai/claude-squad/blob/main/README.md`, `.../session/tmux/tmux.go` **[D]** |
| `uzi` | CLI for "running large numbers of coding agents in parallel with git worktrees" | Not documented | `https://github.com/devflowinc/uzi` **[D]** |
| `vibe-kanban` | Kanban board dispatching cards to agents | Not documented; **sunset — company shut down 2026-04-10** | `https://github.com/BloopAI/vibe-kanban` **[D]** (stale) |
| `crystal` | Parallel Codex/Claude sessions in worktrees | Not documented; **deprecated → Nimbalyst** | `https://github.com/stravu/crystal` **[D]** (stale) |
| `microsoft/conductor` | "CLI tool for defining and running multi-agent workflows with the GitHub Copilot SDK and Anthropic Agents SDK" | Not documented | `https://github.com/microsoft/conductor/` **[D]** |

**[I]** from reading each README: they multiplex, they do not adjudicate.

### 1.16 Long-running-agent harness pattern (Anthropic)

An **initializer agent** writes `init.sh`, a `claude-progress.txt` log, and an initial git commit; then a **coding agent** per session makes incremental progress and leaves structured updates. The feature list is kept as **JSON** (not Markdown) because "the model is less likely to inappropriately change or overwrite JSON files". **[D]** `https://www.anthropic.com/research/effective-harnesses-for-long-running-agents`

Three documented failure modes **[D]**: (1) one-shotting → context exhausted mid-feature → next session inherits a half-implemented, undocumented feature; (2) **premature completion** — "a later agent instance would look around, see that progress had been made, and declare the job done"; (3) marking a feature complete without end-to-end testing. Load-bearing claim: "compaction isn't sufficient ... even with compaction, which doesn't always pass perfectly clear instructions to the next agent." **[D]**

---

## 2. Settled vs contested

**Settled**
1. A **veto window** is a legitimate, named automation level (Sheridan–Verplank L6). **[D]**
2. Autonomy must be **scoped per action class**, not globally: Parasuraman's four dimensions **[D]**, Feng's per-level controls **[D]**, and every shipping product implements a scalar dial *over action risk classes* (Factory Off/Low/Medium/High; Codex approval_policy × sandbox_mode; OpenHands threshold). **[D]**
3. **Ack stops escalation; ack ≠ resolve.** PagerDuty and Opsgenie independently. **[D]**
4. **Level-triggered beats edge-triggered** for a background reconciler, with the remedy spelled out (persist the decision basis in `status`). **[D]**
5. A supervisor needs a **restart/escalation budget**, and nested budgets **multiply**. **[D]**
6. A lock alone is insufficient; the **guarded resource** must check a monotonic token. **[D]**
7. A **delegate's approval must not count** as the principal's. **[D]**
8. **Compaction alone does not preserve intent** across sessions. **[D]**
9. **Long contexts degrade non-uniformly, even on trivial tasks** — Chroma, 18 models: "even under these minimal conditions, model performance degrades as input length increases, often in surprising and non-uniform ways." **[D]** `https://research.trychroma.com/context-rot`
10. **No incident vendor ships auto-ack on the human's behalf, and at least one says that is deliberate.** **[D]** (medium conf.)

**Contested / unresolved**
1. **Scalar level vs per-action policy table.** Parasuraman rejects a single scalar **[D]**; Feng's "customizable conditions" implies a policy table **[D]**; Factory, Codex, and Cursor all ship a *scalar* dial plus a rule list. No source reconciles the two. **Contested in practice.**
2. **Whether more autonomy helps.** Feng: L5 "risks may outweigh benefits in most cases" **[D]**; Factory: "Is parallelization necessary? ... We are testing this." **[D]** No controlled study found. **Open.**
3. **Whether a supervisor should *act* or only *queue*.** Devin queues **[D]**; Codex auto-review acts **[D]**; Factory says "not fire-and-forget" **[D]**. Three shipping vendors, contradictory stances.
4. **Ack timeout semantics: relative vs absolute.** PagerDuty's "escalates after N min" is per-rule and relative to when that rule was notified **[D]**. A third-party claims Opsgenie measures `delay` from *alert creation* **[U]** (`https://alertkick.com/blog/opsgenie-escalation-policies-explained/` — blog, contradicts primary). **Unresolved.**
5. **HITL / HOTL / HOOTL as normative categories** — no spec or peer-reviewed definition; only secondary sources. Usable as vocabulary, not as a citation. **[U]**

---

## 3. Which mechanisms map onto this design

| Design need | Best-evidenced mechanism | Source | Fit / caveat |
|---|---|---|---|
| "Act unless human objects in N seconds" | Sheridan–Verplank **L6** veto window; PagerDuty **escalation timeout** (default 30 min, min 3 min multi-target) | MIT 16.422 slide 12; PagerDuty escalation-policies | **[D]** L6 legitimises the pattern, PagerDuty supplies real numbers. PagerDuty measures *time to ack*, not *time to veto* — **[I]** borrow the number, not the meaning. |
| "Don't act while the human is present" | Nothing in agent products. Nearest: Claude Code `permission_prompt` fires only after **~6 s**; OS idle APIs (§3.1) | hooks.md; Apple CGEventSource | **[D]** for the 6 s timer as precedent for "wait before escalating". **[I]** it is a *notification* delay, not a presence gate. |
| "Two responders must not both reply" | **Fencing token** on the reply write; `workqueue` single-consumer; **Idempotency-Key** for retries | Kleppmann; k8s controllers.md; IETF draft-09 | **[D]** Kleppmann's rule is the right primitive: the *agent's inbox*, not the supervisor's lock, must reject stale tokens. §3.2. |
| "Don't re-answer the same question twice" | Idempotency key on (agent id, request id); CAS on a sequence number | IETF draft-09; k8s `ObservedGeneration` | **[D]** |
| "Retry budget before giving up" | Erlang **max restart intensity** (default 1 per 5 s) + **escalate to parent**; nesting multiplies | Erlang sup_princ | **[D]** Directly transferable; the multiplication warning is a real trap above N agents. |
| "Recover after the patroller restarts" | Kubernetes **level-driven**: persist the decision basis in the target's `status` | controllers.md | **[D]** |
| "Escalation must be typed, not a chat message" | Devin **Needs you** item kinds | docs.devin.ai/work-with-devin/bots | **[D]** |
| "Answer permission requests only, not deliverables" | Claude Code `PermissionRequest` `behavior: allow\|deny`; Codex auto-review as a separate reviewer | hooks.md; auto-review doc | **[D]** for the surface; **[D]** hooks cannot override deny/ask — additive, not authoritative. |
| "Don't approve your own work" | Copilot "your approval won't count" | docs.github.com review-copilot-output | **[D]** Only normative anti-self-approval rule found. **[I]** ⇒ patroller approvals should be tagged delegate-approvals and be non-fungible. |
| "Fail closed on unclassifiable requests" | OpenHands `confirm_unknown: true`; Factory `block > ask > allow` | docs.openhands.dev; docs.factory.com auto-run | **[D]** |
| "One long session will rot" | Isolate per-event contexts; shared external progress artefact | Chroma; Anthropic harnesses | **[D]** for degradation; **[I]** for the architectural response. §3.3. |
| "Ack means 'I saw it'" | Do **not** reuse "ack" for an automated claim | Opsgenie auto-ack refusal | **[D]** (medium conf.) |

### 3.1 Human-presence detection — what actually exists

- **macOS system-wide idle:** `CGEventSource.secondsSinceLastEventType(_:eventType:)` returns "the elapsed time since the last event for a Quartz event source", macOS 10.4+. **[D]** for existence and signature — `https://developer.apple.com/documentation/coregraphics/cgeventsource/secondssincelasteventtype(_:eventtype:)` (page JS-rendered; signature read from search extraction and the .NET binding mirror `https://learn.microsoft.com/en-us/dotnet/api/coregraphics.cgeventsource.getsecondssincelasteventtype`). **Confidence: high on existence, medium on exact doc wording.** The "any input event" token gives idle-since-last-input-of-any-type. **[D]**
- **macOS focus/app change:** `NSWorkspace.didActivateApplicationNotification` **[D]** (`https://developer.apple.com/documentation/AppKit/NSWorkspace/didActivateApplicationNotification`).
- **Process-level yield:** `runwhenidle` sends `SIGSTOP`/`SIGTSTP` to a process tree when the user is active and `SIGCONT` when idle, re-checking once per second. **[D]** `https://github.com/perk11/runwhenidle`
- **Session-level yield (agent harnesses, OSS):** `deferWhileActive` skips scheduled jobs while a user is actively chatting (`https://github.com/openclaw/openclaw/pull/23431`) **[D]**; a loop serializer so "user sessions always win" over scheduled "patrol" tasks (`https://github.com/MarimerLLC/rockbot/pull/115`) **[D]**; a test asserting "every background agent stops between steps while a person is using the computer, and resumes where it stopped once they are idle" (`https://github.com/hertz-ai/HARTOS/blob/ca0852c/tests/unit/test_yield_pauses_every_agent.py`) **[D]**.
- **Terminal-level:** tmux `monitor-activity` / `monitor-silence` (seconds of silence before alerting) **[D]** (`https://github.com/tmux/tmux/wiki/Advanced-Use`). **CI-level:** GitHub Actions `concurrency` groups with `cancel-in-progress` **[D]** (`https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency`).

**[I]** Presence-gating is *implementable* (two lines of CoreGraphics on macOS) but has **no standard, no shared vocabulary, and no vendor that ships it**. Every example is either an OS API with no agent semantics attached or a small OSS project. The 6-second Claude Code notification delay is the only vendor-authored timer in the same family.

### 3.2 Which anti-race primitive is correct

"Two responders must not both reply to one agent" is a **write-once resource** problem, not a mutual-exclusion problem. **[I]**, derived from: Kleppmann — the guarded resource must check a monotonic token and reject backwards writes, so a lock the *supervisor* holds does not protect the *agent's* inbox **[D]**; Kubernetes — leader election is explicitly documented as imperfect, so correctness must not depend on it **[D]**; idempotency keys are for *retries of the same request* and must never be reused **[D]**.

**[I]** Therefore: the agent (or session file) accepts at most one response per request id and rejects any response carrying a lower fencing token than one already accepted. A supervisor-side lock is an optimisation, not a guarantee. No agent-harness doc states this; it is inference from three sources.

### 3.3 Context isolation for concurrent reviewers

Documented degradation (Chroma, 18 models) **[D]**; documented insufficiency of summarisation (Anthropic: "compaction isn't sufficient") **[D]**; documented mitigation and it is a **shared external artefact, not a shared conversation** — `claude-progress.txt` + git history + JSON feature list, because "the key insight here was finding a way for agents to quickly understand the state of work when starting with a fresh context window" **[D]**.

A four-way failure taxonomy for long contexts — *poisoning* (an error becomes a believed fact), *distraction*, *confusion*, *clash* — exists **[D]** but only in a practitioner blog (`https://www.dbreunig.com/2025/06/22/how-contexts-fail-and-how-to-fix-them.html`); **[U]** as academic evidence — use Chroma for the primary claim. **Event-sourced append-only decision logs for agents** appear only in practitioner blogs (`https://dev.to/pat9000/give-your-ai-agents-an-append-only-event-log-1ncp`, `https://agentpatterns.ai/observability/event-sourcing-for-agents`) — **no primary source, vendor doc, or paper found.** **[U]**

---

## 4. Explicit "no precedent found"

1. **No autonomy taxonomy defines the *supervisor* role.** Sheridan–Verplank, Parasuraman, and Feng all level the actor doing the work. None levels an actor whose job is adjudicating another actor's escalations. Nearest is Parasuraman's *adaptive automation*, but that varies the level of the *same* actor. **[D] by absence.**
2. **No vendor documents an automated responder that acknowledges an incident before the human, with guards.** Opsgenie: auto-ack impossible *by design*; PagerDuty's escalation terminates at a human ack. Closest shipping analogue is Codex `--approve-for-me` / Auto-review, which adjudicates *permission prompts*, not incidents. **[D]**
3. **No coding-agent product gates automation on human presence** (keyboard idle, app focus, DND). Factory's autonomy doc contains no mention of `human`, `supervis`, `unattended`, `present`. **[D] by absence** across Factory, Codex, Claude Code, Devin, Copilot docs reviewed here.
4. **No primary source specifies fencing/lease/CAS semantics for "who may reply to an agent".** No harness doc mentions leases, fencing tokens, or optimistic concurrency. **[D] by absence.**
5. **No peer-reviewed or vendor source on event-sourced decision journals for agent supervision.** **[U]**
6. **No documented failure taxonomy of the "one long supervisor context" specifically.** Chroma covers long context generally; the four-way taxonomy is a blog. Nobody has published a study of a supervisor agent's context over a multi-hour patrol. **No precedent.**
7. **No standard for a "grace period" in agent harnesses.** Only vendor number found: Claude Code's ~6 s `permission_prompt` delay. PagerDuty's 30 min / 3 min are for humans. **[D]**

---

## 5. Method notes and validation limits

**Unfetchable primary pages** (snippet-only, marked medium confidence above): all `learn.chatgpt.com/*` Codex docs (repeated HTTP-level fetch failures), `prod.cursor.com/docs/reference/permissions`, and the `developer.apple.com` CoreGraphics page (JS-rendered). Claims from these are quoted as snippets, not as verified page text. **`source_check` was not available** in this run's registered provider set; validation was done by fetching and reading originals directly, and where an original could not be fetched that is stated inline rather than silently upgraded. **Stale sources flagged and deprioritised:** `vibe-kanban` (company shut down 2026-04-10), `crystal` (deprecated → Nimbalyst) — included only because the brief named them.

---

## 6. Sources

**Kept (primary)**
- Sheridan & Verplank 1978 — `https://doi.org/10.21236/ada057655` · verbatim table: MIT 16.422 lecture 1 — `https://ocw.mit.edu/courses/16-422-human-supervisory-control-of-automated-systems-spring-2004/6cb73391272fcbf537e50790c002d186_020504hmancenter.pdf`
- Parasuraman, Sheridan & Wickens 2000 — `http://www.geocities.ws/tgsrao/parasuraman.pdf` — four dimensions, adaptive automation, L6 veto wording.
- Feng, McDonald & Zhang 2025 — `https://arxiv.org/abs/2506.12469` — L1–L5, required controls, autonomy certificates, disengagement question.
- PagerDuty escalation policies — `https://docs.pagerduty.com/incident-management/schedules/escalation-policies` — timers, ack semantics, repeat limit.
- Opsgenie ack — `https://support.atlassian.com/opsgenie/docs/acknowledge-and-unacknowledge-an-alert/` — ack stops escalation, ack = ownership. Auto-ack refusal — `https://community.atlassian.com/forums/discussion/1482950/is-it-possible-to-auto-acknolwedge-alerts`.
- Kubernetes controllers — `https://kubernetes.io/docs/concepts/architecture/controller/` · loop rules — `https://raw.githubusercontent.com/kubernetes/community/main/contributors/devel/sig-api-machinery/controllers.md`.
- Erlang Supervisor Behaviour — `https://www2.erlang.org/documentation/doc-12.0.2/doc/design_principles/sup_princ.html` — restart intensity, escalation, nested-budget multiplication.
- Kleppmann, How to do distributed locking — `https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html` · IETF Idempotency-Key draft-09 — `https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header-09`.
- Claude Code hooks reference — `https://code.claude.com/docs/en/hooks.md` · permissions — `https://code.claude.com/docs/en/permissions` (hook decisions don't bypass rules).
- Codex CLI reference — `https://learn.chatgpt.com/docs/cli/reference.md` · auto-review — `https://learn.chatgpt.com/docs/sandboxing/auto-review` · config — `https://learn.chatgpt.com/docs/config-file/config-reference` (all snippets).
- Devin Bots — `https://docs.devin.ai/work-with-devin/bots` — outcome ownership, follow-up, Needs-you queue.
- Factory Missions — `https://docs.factory.com/missions/overview` · Autonomy Level — `https://docs.factory.com/autonomy-and-safety/auto-run` · Interaction Modes — `https://docs.factory.com/autonomy-and-safety/specification-mode.md`.
- Copilot cloud agent kick-off — `https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-on-github` · review output (approval-doesn't-count) — `https://docs.github.com/en/copilot/how-tos/copilot-on-github/use-copilot-agents/review-copilot-output` · settings (Actions won't auto-run) — `https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/configuring-agent-settings`.
- OpenHands security — `https://docs.openhands.dev/sdk/guides/security` — risk levels, ConfirmRisky, confirm_unknown.
- Anthropic, Effective harnesses for long-running agents — `https://www.anthropic.com/research/effective-harnesses-for-long-running-agents` · Chroma, Context Rot — `https://research.trychroma.com/context-rot`.
- claude-squad — `https://github.com/smtg-ai/claude-squad/blob/main/README.md` + `session/tmux/tmux.go` · uzi — `https://github.com/devflowinc/uzi` · microsoft/conductor — `https://github.com/microsoft/conductor/`.
- Presence gating: `https://github.com/perk11/runwhenidle` · `https://github.com/openclaw/openclaw/pull/23431` · `https://github.com/MarimerLLC/rockbot/pull/115` · `https://github.com/hertz-ai/HARTOS/blob/ca0852c/tests/unit/test_yield_pauses_every_agent.py` · `https://github.com/tmux/tmux/wiki/Advanced-Use` · `https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency`.

**Rejected / deprioritised:** `vibe-kanban` (company shut down 2026-04-10, mechanism claims stale); `crystal` (deprecated → Nimbalyst); AI-vendor marketing and comparison blogs (Rootly, incident.io comparisons, blaxel, continuumcode, augmentcode, agentstacklist, emergentmind, botminds, decagon, trantor, votito, uxbri); `alertkick.com` Opsgenie delay claim (third-party, contradicts primary — recorded as [U] in §2); `dbreunig.com` kept only as a labelled practitioner source.

---

## 7. Next steps

1. **Read the Opsgenie escalation API reference directly** to settle relative-vs-absolute delay semantics — the only contested timer detail that would change a design number.
2. **Re-fetch the Codex Auto-review page through a different path** (the `learn.chatgpt.com` block) to confirm the exact guards on the reviewer agent — closest shipped analogue to the patroller, currently snippet-only.
