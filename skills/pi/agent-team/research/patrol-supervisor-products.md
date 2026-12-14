# Research: supervisors that adopt sessions they didn't launch, and whether any answer a human-decision prompt

Labels: **[D]** direct evidence (quoted from source/doc) · **[I]** researcher inference · **[U]** unverified.
Read date for all sources: 2026-12-08.

## Summary

**Yes to part 1, no to part 2.** Three shipped systems enumerate and manage agent sessions they did not launch: `microsoft/conductor` `fleet` (any `conductor` run on the machine, via run records + PID liveness), `herdr` (any supported agent found in a pane, including agents typed by hand), and OpenClaw's `codex` supervision plugin (native Codex CLI/Desktop/VS Code threads on this machine and on paired nodes). Claude Code's own background supervisor also adopts sessions the user started interactively (`/bg`, `←`).

**No shipped product was found that reads a pending human-decision prompt and composes an answer with a model on the human's behalf.** The only shipped "detect blocked → reply for the human" behaviour is blind keystroke auto-accept (`claude-squad --autoyes`, `uzi auto`), which presses Enter on a *default* option and never decides anything. Every product that has a real decision surface — conductor gates, herdr `blocked`, OpenClaw Codex supervision, oh-my-pi advisors — either requires the human to press the key or explicitly refuses to answer.

## Findings

### 1. Multi-pane agent orchestrators

1. **claude-squad enumerates only its own instances; detects the permission dialog by substring; auto-accepts with a blind Enter.**
   - Sessions are tmux sessions named `claudesquad_<name>` (`TmuxPrefix = "claudesquad_"`, `session/tmux/tmux.go`), addressed by that name and killed by prefix (`CleanupSessions` regex `claudesquad_.*:`). [D] https://github.com/smtg-ai/claude-squad/blob/main/session/tmux/tmux.go
   - **Detects blocked:** `HasUpdated()` returns `hasPrompt` by literal substring match on pane text — Claude: `"No, and tell Claude what to do differently"`; Aider: `"(Y)es/(N)o/(D)on't ask again"`; Gemini: `"Yes, allow once"`. No structured signal, no JSON, no exit status. [D] same file.
   - **Replies for the human:** `TapEnter()` writes `0x0D` to the PTY; `TapDAndEnter()` writes `0x44,0x0D`. `CheckAndHandleTrustPrompt()` auto-dismisses trust/MCP screens by tapping Enter. README: `-y, --autoyes  [experimental] If enabled, all instances will automatically accept prompts for claude code & aider`. [D] same file + https://github.com/smtg-ai/claude-squad#readme
   - **[I]** The auto-accept path accepts whatever the highlighted default is; it cannot answer a multi-choice question or supply free text. It is not "answering" in any semantic sense.
   - Manages sessions it didn't launch? **No** — [D] naming/prefix scheme is the address space; [I] no code path enumerates arbitrary tmux panes.

2. **uzi is the same pattern with a wider substring net, and it is the closest shipped precedent to "answer on the human's behalf".**
   - Enumeration: `stateManager.GetActiveSessionsForRepo()` — its own state file under `~/.local/share/uzi`, refreshed every 5s. [D] `cmd/watch/auto.go`, https://github.com/devflowinc/uzi/blob/main/cmd/watch/auto.go
   - **Detects blocked:** `hasUpdated()` substring list: `"Do you trust the files in this folder?"`, `"Press Enter to continue"`, `"Continue? (Y/n)"`, `"Do you want to proceed?"`, `"Allow command"` (minus `"Thinking"`), `"Do you want to"`, `"Proceed? (y/N)"`. [D] same file.
   - **Replies for the human:** `if hasPrompt { aw.tapEnter(sessionName) }` → `tmux send-keys … Enter`, every 500 ms per session. README: "`uzi auto` … automatically presses Enter to confirm all tool calls". [D] same file + README.
   - Manages sessions it didn't launch? **No** — enumeration is its own state store. [D]

3. **microsoft/conductor `fleet` is a real cross-process supervisor of runs it did not launch, and it surfaces a structured human gate — but the human resolves it.**
   - Enumeration: every `conductor run`/`resume` writes a run record to `~/.conductor/runs/<run_id>.json`; `fleet` scans that directory and confirms liveness with a PID probe. This deliberately covers foreground runs the user started in another terminal, which were previously invisible. [D] `docs/fleet.md`, https://github.com/microsoft/conductor/blob/main/docs/fleet.md
   - **Detects blocked:** status vocabulary is an explicit state machine `running · at-gate · paused · completed · failed`; `at-gate` is derived from `gate_presented`/`gate_resolved` events in the JSONL event log that **every** run writes. Rendered as a persistent `▲` badge plus one terminal bell/OSC 9 on transition. [D] same file.
   - **Replies for the human:** only on a keypress. `g` "presents the gate's options and posts the selection over the existing HTTP gate-respond endpoint — the exact same code path `conductor gate respond` uses". A plain foreground run's gate is display-only (`g` disabled) because the gate blocks on `Prompt.ask()`. [D] same file.
   - Scope statement: the design doc lists "**Supervising child processes**" as an explicit non-goal and calls the launcher "viewer, not supervisor". [D] `docs/projects/fleet-manager/fleet-manager.design.md`

4. **herdr manages agents it did not launch, classifies `blocked`, and explicitly refuses to prompt a blocked agent.**
   - Enumeration: "Herdr finds the agent's process in each pane and reads the live bottom of the pane… **Agents launched manually are detected automatically and can be addressed by pane ID.**" [D] https://herdr.dev/tui/docs/agents/ and https://herdr.dev/tui/docs/agent-automation/
   - **Detects blocked:** four states `idle · working · blocked · done` (+`unknown`). "`blocked` means Herdr recognized an approval or question UI." Detection is per-agent TOML manifests matched against the bottom-buffer snapshot; `herdr agent explain` shows the matched rule. [D] same pages.
   - **Replies for the human: no.** "`agent prompt` … If the agent is already `blocked`, it returns `agent_blocked` without sending terminal input; inspect the dialog and use `agent send-keys` for a deliberate response." `agent send-keys` exists (raw keys, e.g. `esc`), so the capability is present but is deliberately not the default path. [D] agent-automation page.
   - Self-reported state protocol: agents can report `working/idle/blocked` themselves via `herdr pane report-agent --state`, and `herdr agent wait --until blocked` is a scriptable, JSON-returning wait. [D] https://herdr.dev/tui/docs/add-herdr-support/

5. **Claude Code agent view + its background supervisor: adopts user-started sessions, structured "Needs input" state, human replies.**
   - Enumeration/adoption: "To move a session you already have open into agent view, run `/bg` inside it… The session keeps running and appears as a row alongside the ones you dispatched." A separate supervisor process hosts them: "a background service that runs your background sessions so they keep working after you close agent view or your terminal"; roster at `~/.claude/daemon/roster.json`, per-session `~/.claude/jobs/<id>/state.json`. [D] https://code.claude.com/docs/en/agent-view
   - **Detects blocked:** first-class state `Needs input` = "Claude is waiting on something only you can provide: an answer to a question, a permission decision, or another prompt only you can answer, such as a sandbox prompt… or an MCP server's request for input." [D] same page.
   - **Replies for the human: no.** The peek panel is the human typing; docs distinguish question-with-choices (press the number), free-text question (type / `Tab` to accept a suggested reply), and permission dialogs ("replying doesn't answer it. To answer the dialog, attach"). [D] same page.
   - Caveat on its "summary" text: row summaries are written by a Haiku-class model. [D] same page.

6. **Crystal (deprecated) tracked `waiting` as a session state; no auto-reply found.**
   - "Real-time status tracking: initializing, running, **waiting**, stopped, error"; UI legend "🟡 **Waiting**: Needs your input". Sessions are spawned by Crystal itself via `node-pty` in per-session git worktrees; input goes through `POST /api/sessions/:id/input` (human action). [D] https://github.com/stravu/crystal/blob/main/CLAUDE.md
   - Deprecated Feb 2026, replaced by Nimbalyst. [D] https://github.com/stravu/crystal/blob/main/CHANGELOG.md
   - No detection mechanism (substring vs. structured) is described in CLAUDE.md. [U]

7. **vibe-kanban: structured approval channel, human answers, executor blocks.**
   - `ExecutorApprovalService` trait in Rust: `create_tool_approval`, `create_question_approval(tool_name, question_count)`, `wait_tool_approval` ("Blocks until approved/denied/timed out"), `wait_question_answer`. So the *agent* declares the need and blocks; the answer arrives over the UI transport. [D] `crates/executors/src/approvals.rs`, https://github.com/BloopAI/vibe-kanban/blob/main/crates/executors/src/approvals.rs
   - Manages sessions it didn't launch? [I] No — it spawns attempts per workspace/worktree; I found no adoption path. Company shut down April 2026; project community-maintained. [D] for shutdown, per project README/announcement references.

8. **marimo / marimo-pair: not an agent supervisor.** `marimo pair` connects a coding agent *into a running notebook* the human already has open; the agent is the client, the notebook is the target. No session enumeration, no blocked detection, no reply-on-behalf. [D] https://docs.marimo.io/guides/generate_with_ai/marimo_pair and https://github.com/marimo-team/marimo-pair — recorded here as an explicit negative.

### 2. Agent-manager surfaces over another agent's background jobs

9. **`openai/codex-plugin-cc` manages only jobs it started, and its protocol surface has no approval channel.**
   - Job registry is its own `state.json` + `jobs/` dir keyed by workspace hash, `MAX_JOBS = 50` (`plugins/codex/scripts/lib/state.mjs`). `/codex:status` = "running and recent Codex jobs **for the current repository**". No scan of Codex's own threads or processes. [D] https://github.com/openai/codex-plugin-cc/blob/main/plugins/codex/scripts/lib/state.mjs, …/README.md
   - Its typed AppServer method map is exactly: `initialize`, `externalAgentConfig/import`, `thread/start`, `thread/resume`, `thread/name/set`, `thread/list`, `review/start`, `turn/start`, `turn/interrupt`. **No approval/elicitation method exists**, so the plugin cannot answer a Codex approval request even if one were raised. [D] `plugins/codex/scripts/lib/app-server-protocol.d.ts`
   - **[I]** It therefore sidesteps the human-decision problem by construction: jobs run unattended, results are pulled later (`/codex:result`). This is a pull model, not a supervision model.

10. **Claude Code's own surfaces (`~/.claude/jobs/<id>`, `daemon/roster.json`, `claude attach`) are explicitly not the interface, and the supported one is machine-readable.**
    - "The files under `~/.claude/jobs/<id>/` are not a stable interface… Read it through `claude agents --json` instead of parsing the file." [D] https://code.claude.com/docs/en/agent-view
    - `claude agents --json` exposes `state` (`working`/`blocked`/`done`/`failed`/`stopped`), `status`, and `waitingFor`; `blocked` "always means the session needs something from you before it can continue". [D] same page.
    - Does the manager answer them? No — `claude attach` / peek are human actions. [D]

11. **OpenClaw `codex` supervision: adopts external native Codex sessions, and states outright that it does not answer their approvals.**
    - Catalog: "shows non-archived Codex CLI, VS Code, Atlas, and ChatGPT source sessions from the Gateway computer and opted-in paired computers"; actions include branch/adopt/continue/archive, with `--confirm-no-other-runner` required for archive. [D] https://github.com/openclaw/openclaw/blob/main/docs/plugins/codex-supervision.md
    - **Explicit refusal:** "OpenClaw does not subscribe to or answer approval requests while merely listing the source thread or displaying the pending Chat. Starting a distinct primary harness thread on the first turn lets another Codex process keep owning the source without creating competing rollout writers." [D] same doc.
    - **Named missing primitive:** "Codex App Server serializes mutations within one process, but it does not provide an exclusive cross-process runner or **approval-owner lease**." [D] same doc. This is the cleanest statement in any source I found of *why* answering another process's prompt is unsafe.
    - Its own sub-agent swarm takes the opposite stance: "Collectors deny actions that require approval. **A child never opens an operator approval prompt.** A tool action that would require approval is denied." [D] https://github.com/openclaw/openclaw/blob/main/docs/tools/swarm.md

### 3. Push vs. pull for "needs human input"

12. **`agent_needs_input` is a notification about a state, not a structured question.** Primary doc: it fires when "A background session starts waiting on your input while agent view is open in a terminal", plus when a teammate shows a terminal-setup question or auto mode's classifier-charge notice. Its payload is `message` (free text) + `title` + `notification_type` — **no question text field, no option list**. [D] https://code.claude.com/docs/en/hooks (Notification section)
13. **The other matchers, per the same doc:** `permission_prompt` = "Claude needs you to approve a tool use… and the prompt has waited about six seconds"; `idle_prompt` = "Claude finished responding about 60 seconds ago and you haven't typed since" (suppressed while a background agent runs); `agent_completed`; `TeammateIdle` = "an agent-team teammate is about to go idle after finishing its turn", payload `teammate_name`/`team_name`/`agent_id`, and a hook can *block* it (`exit 2` or `decision: "block"` keeps the teammate working). [D] same page.
14. **A structured surface does exist — but next to the hook, not in it.** `claude agents --json` is "the supported way to read session state from outside Claude Code, for example from a status bar, a scheduler, **or another Claude session that supervises background work**", and it carries `waitingFor`. [D] agent-view page. **[I]** This is the only place I found where a vendor explicitly blesses an agent supervising other agents' human-blocked state, and it blesses *reading* it.
15. **Does any harness let an agent declare "I need a decision" as first-class machine-readable?** Yes, at framework/gate level, in three shapes:
    - Conductor `human_gate` / `questions` steps emit `gate_presented` with declared options and optional `prompt_for` fields, resolved via `conductor gate respond` / HTTP. [D] `docs/fleet.md`, `examples/questions.yaml`
    - vibe-kanban `create_question_approval(tool_name, question_count)` + `wait_question_answer`. [D] `crates/executors/src/approvals.rs`
    - LangGraph `interrupt()` inside a subagent "to pause execution and gather user input… when a subagent needs clarification or approval". [D] https://docs.langchain.com/oss/python/langchain/multi-agent/subagents
    - herdr is the closest to an *agent-side declaration of state*: `herdr pane report-agent --state working|idle|blocked` from inside the agent. [D] herdr add-support page.
16. **Poll-and-classify-with-an-LLM is not documented as an answering mechanism anywhere I found.** The nearest documented instance is Claude Code's *display-only* row summarizer (Haiku-class model writes "the question it's asking" into the row). [D] agent-view page. claude-squad and uzi poll, but classify with hardcoded substrings, not a model. [D] §1.

### 4. Framework-level supervisors — all in-process, none can address an external process

17. **AutoGen `GroupChatManager`** — registered on a runtime with topic subscriptions; "manages the group chat and selects the next agent to speak using an LLM… publishes a `RequestToSpeak` message to the next participant's topic". Participants are agents registered in the same runtime. [D] https://microsoft.github.io/autogen/stable/user-guide/core-user-guide/design-patterns/group-chat.html
18. **CrewAI hierarchical** — "a manager agent is automatically created and coordinates the workflow, delegating tasks and validating outcomes"; `manager_llm` or `manager_agent` required. In-process crew. [D] https://docs.crewai.com/en/concepts/processes
19. **LangGraph / LangChain supervisor** — "a central main agent (often referred to as a supervisor) coordinates subagents by calling them as tools"; `langgraph-supervisor` is no longer actively maintained and the tool-wrapped-subagent pattern is recommended. [D] https://docs.langchain.com/oss/python/langchain/multi-agent/subagents and …/migrate/langgraph-supervisor
20. **OpenAI Agents SDK manager pattern** — "A central manager/orchestrator invokes specialized sub‑agents as tools and retains control of the conversation" vs. handoffs. In-process. [D] https://openai.github.io/openai-agents-python/agents/
21. **Semantic Kernel `AgentGroupChat`** — `SelectionStrategy` "Provides a base strategy class for selecting the next agent for an AgentGroupChat"; the AgentChat how-to is marked "archived… experimental stage but no longer maintained", replaced by Group Chat Orchestration. [D] https://learn.microsoft.com/en-us/dotnet/api/microsoft.semantickernel.agents.chat.selectionstrategy and https://learn.microsoft.com/en-us/semantic-kernel/support/archive/agent-chat-example
22. **Common negative:** none of these five can supervise a running external process. [D] in the sense that each API takes agent objects/runnables it constructs; [I] for "none" as a general claim, since a user could wrap an external process as a tool and lose all state visibility.

### 5. Academic / systems — thin, and not on this question

23. **AgentGUI** (EMNLP 2026 System Demos, ETH) — "a locally hosted GUI for… observing and steering AI agents amid multiple concurrent, long-running sessions", with "manual and automated steering" and a "drift prevention feature" that raised small-model completion rate "by as high as 34pp". It ships `hermes_worker.py`/`claude_worker.py`, i.e. it spawns the sessions it manages. [D] https://arxiv.org/abs/2607.26300, https://github.com/eth-medical-ai-lab/agent-gui
24. **OnTrack** — real-time monitoring and intervention on agent trajectories via streaming structure-aware optimal transport. **LivePlan** — "monitor, detect, and correct" drift/repeat/early-termination in programming agents. **Agentic Metacognition** — red-flag triggers (repetition, long tool calls) that fire a human handoff. **AURA** — autonomy risk assessment with HITL triggers. [D] abstracts at https://arxiv.org/abs/2610.12375, https://arxiv.org/html/2608.06701v1, https://arxiv.org/abs/2509.19783, https://arxiv.org/html/2510.15739v1
25. **Literature verdict:** monitoring + intervention is an active topic; *supervising a population of agents that another process launched, and answering their human-decision prompts* is not a topic I could find a paper on. [I] based on the searches above; treat as "not found", not "does not exist". Peer-review status of the 2026 preprints not verified. [U]

## Contradictions

- **"Viewer, not supervisor" vs. shipped behaviour.** Conductor's design doc says "Launch model: viewer, not supervisor" and lists supervising child processes as a non-goal, yet the shipped `fleet` resolves gates, kills runs, and resumes checkpoints. [D] `docs/projects/fleet-manager/fleet-manager.design.md` vs `docs/fleet.md`. Reading: "supervisor" there means process-lifecycle ownership, not "cannot act on a run". [I]
- **herdr: "Detection itself does not send input" vs. its own warning.** Same page: "automation that trusts a mistaken idle state can type into an approval dialog… idle status is not authorization to approve an action." [D] https://herdr.dev/tui/docs/agents/ — i.e. the tool doesn't answer, but the API it exposes can be pointed at a dialog by a caller.
- **Auto-approve vs. refuse-to-approve is a genuine, unresolved split in the field**, not a factual error: `claude-squad --autoyes` and `uzi auto` press Enter on dialogs by design; herdr returns `agent_blocked`, OpenClaw says it "does not… answer approval requests", oh-my-pi says "An advisor does not approve actions". [D] all cited above.

## Missing evidence

- **No source found** where a supervisor reads the *content* of a pending question, generates an answer, and injects it. The capability gap is consistent across every product examined.
- vibe-kanban's *detection* side (how a running attempt is classified as awaiting approval) was not read; only the approval trait. [U]
- Crystal's detection mechanism (PTY output parsing? SDK events?) not established. [U]
- claude-squad `app/app.go` wiring between `hasPrompt` and `--autoyes` was not read; the README describes the behaviour and `tmux.go` supplies the mechanism. [I]
- herdr is a shipped product per herdr.dev docs; whether it is open source / what version these docs describe was not verified. [U]
- arXiv IDs 2607/2608/2610 are 2026 submissions; I read abstracts only, not full texts, and did not verify claims 23–24 beyond the abstracts. [U]

## Sources

- Kept: `microsoft/conductor` `docs/fleet.md` + `docs/projects/fleet-manager/fleet-manager.design.md` — the only source describing cross-process enumeration of runs the tool did not launch, with a structured gate state.
- Kept: `herdr.dev` Agents / Agent automation / Add-support pages — the only product documenting `blocked` detection on hand-launched agents *and* an explicit refusal to prompt a blocked agent.
- Kept: `code.claude.com/docs/en/agent-view` + `/hooks` — authoritative for `agent_needs_input` semantics and `claude agents --json` / `waitingFor`.
- Kept: `openclaw/openclaw` `docs/plugins/codex-supervision.md` + `docs/tools/swarm.md` — explicit "does not answer approval requests" and "no approval-owner lease".
- Kept: `smtg-ai/claude-squad` `session/tmux/tmux.go`; `devflowinc/uzi` `cmd/watch/auto.go` — read from source; substring detection + Enter tap.
- Kept: `openai/codex-plugin-cc` `state.mjs`, `app-server-protocol.d.ts` — own-registry jobs, no approval RPC.
- Kept: `can1357/oh-my-pi` `docs/advisor-watchdog.md` + issue #3520 + `emission-guard.ts` — "does not approve actions"; documented spam-loop failure and the code guard.
- Kept: `BloopAI/vibe-kanban` `crates/executors/src/approvals.rs` — structured approval/question channel.
- Kept: framework docs (AutoGen group chat, CrewAI processes, LangChain subagents, OpenAI Agents SDK, Semantic Kernel `SelectionStrategy`) — one quote each for in-process scope.
- Kept: arXiv 2607.26300 (AgentGUI) + 2610.12375 / 2608.06701 / 2509.19783 / 2510.15739 — academic state of the art.
- Deprioritized: DeepWiki and third-party "wiki" mirrors of codex-plugin-cc and vibe-kanban — secondary summaries; replaced with the files themselves.
- Rejected: comparison blogs and "alternatives to X" listicles (e.g. dev.to / tomrochette.com pages on vibe-kanban and crystal) — marketing/aggregator, used only to discover that crystal is deprecated, which the repo CHANGELOG confirms.
- Rejected: claudecodenotifier.com / jaredhebb.com / monish.cc hook guides — third-party; the official hooks reference covers the same matchers.

## (i) Product → manages sessions it didn't launch? → detects waiting? → replies for the human?

| Product | Manages sessions it didn't launch | Detects waiting / blocked | Replies for the human |
|---|---|---|---|
| claude-squad | No (own `claudesquad_` tmux sessions) | Yes — substring `"No, and tell Claude what to do differently"` | **Yes, blindly** — `--autoyes` taps Enter (experimental) |
| uzi | No (own state file) | Yes — substring list incl. `"Do you want to proceed?"` | **Yes, blindly** — `uzi auto` presses Enter every 500 ms |
| microsoft/conductor `fleet` | **Yes** — every `conductor` run on the machine, incl. foreground | Yes — `at-gate` from `gate_presented` events | No — human presses `g` and picks; fg runs display-only |
| herdr | **Yes** — hand-launched agents detected by process | Yes — `blocked` from manifest-matched approval/question UI | No — `agent prompt` returns `agent_blocked`; `agent send-keys` is a deliberate manual escape hatch |
| Claude Code agent view + supervisor | **Yes** — `/bg` / `←` adopts an open session | Yes — `Needs input`, `waitingFor` in `claude agents --json` | No — human types in peek; permission dialogs need attach |
| OpenClaw `codex` supervision | **Yes** — native Codex CLI/Desktop/VS Code threads, local + paired nodes | Partial — `idle`/`active`/`notLoaded`; unknown live activity treated as "Stored / activity unknown" | No — "does not subscribe to or answer approval requests"; no approval-owner lease exists |
| OpenClaw swarm sub-agents | n/a (children it spawns) | n/a | No — approvals are **denied**; "A child never opens an operator approval prompt" |
| codex-plugin-cc | No (own `state.json`, 50 jobs) | No — pull only (`/codex:status`, `/codex:result`) | No — no approval method in its protocol map |
| vibe-kanban | No (spawns attempts) | Yes — `create_question_approval` / `wait_question_answer` | No — answer arrives from the UI |
| crystal (deprecated) | No (spawns via node-pty) | Yes — `waiting` state ("Needs your input") | No evidence found |
| oh-my-pi advisor | Same session, in-process | n/a | **No by design** — "An advisor does not approve actions or mutate primary session state directly" |
| marimo-pair | No — agent joins the human's notebook | No | No |
| AutoGen / CrewAI / LangGraph / OpenAI Agents SDK / Semantic Kernel | No — in-process objects only | n/a (framework-level `interrupt`/gate primitives instead) | No |

## (ii) Explicit "no precedent found" list

1. **No shipped product answers a pending human-decision prompt with a model-generated answer on the human's behalf.** Auto-accept keystrokes (claude-squad, uzi) are the only "reply for the human" behaviour, and they select the default option without reading the question. [I], based on the products examined.
2. **No documented poll-transcript-then-classify-with-an-LLM supervisor.** Polling exists (claude-squad, uzi, conductor fleet at ~2 s, herdr) but classification is substring/manifest/event-based; the one LLM classifier found (Claude Code row summaries) is display-only.
3. **No cross-process "approval owner" primitive exists** in the one runtime that discusses it: "it does not provide an exclusive cross-process runner or approval-owner lease" (Codex App Server, via OpenClaw docs).
4. **No framework-level supervisor can supervise an external running process** (AutoGen, CrewAI, LangGraph, OpenAI Agents SDK, Semantic Kernel).
5. **No academic paper found** on supervising a population of externally-launched long-running agents and answering their human-decision prompts.
6. **No product documents a fence against answering after the human has already acted** — i.e. no shipped analogue of a "one reply per assistant message / per-session budget / fence against a later user turn" contract. [I] nothing in the docs above mentions it.

## (iii) Documented cases of a supervisor replying wrongly

**None found where a supervisor answered a human decision and got it wrong.** The nearest documented failures, all recorded rather than inferred:

1. **herdr — misdetection can lead automation into an approval dialog.** "Unusual new agent prompts may initially show as `idle` instead of `blocked`… automation that trusts a mistaken idle state can type into an approval dialog… idle status is not authorization to approve an action." [D] https://herdr.dev/tui/docs/agents/
2. **oh-my-pi issue #3520 — advisor spam loop.** `__advisor.jsonl` recorded 309 `advise` calls covering 92 unique notes (114× `Stop.`, 52× `No issue; continue.`, 41× `Done.`), flooding the primary transcript; the fix moved the prompt's "at most one advise per update" rule into code as `AdvisorEmissionGuard`. This is a supervisor *writing into another agent's session* wrongly — not answering a human prompt. [D] https://github.com/can1357/oh-my-pi/issues/3520 and `packages/coding-agent/src/advisor/emission-guard.ts`
3. **vibe-kanban PR #2196 — Stop did nothing while an approval was pending**, leaving the UI "stuck in approval mode" while execution continued. A supervisor-side state bug around a human decision, not a wrong answer. [D] https://github.com/BloopAI/vibe-kanban/pull/2196
4. **Conductor — foreground gates cannot be resolved remotely at all** ("a thread blocked on a blocking prompt call cannot be cancelled or redirected"), so the failure mode is *inability* to answer, not a wrong answer. [D] `docs/fleet.md`

## Next steps

1. Read `smtg-ai/claude-squad` `app/app.go` for the exact `--autoyes` call site, to confirm whether it gates on `hasPrompt` or fires unconditionally.
2. Read `BloopAI/vibe-kanban` attempt-status derivation (the code behind "approval mode") to see whether it is event-driven or polled.
3. Search for a herdr issue or changelog entry where `agent_blocked` was added — the commit message would be the best available statement of why refusing to prompt a blocked agent was made the default.
