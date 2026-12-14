# Research: shipped products that take the human out of the chat-window-coordinator job

Intent researched: the human should only appear at a **typed decision point**, not act as message router between agents.
Labels: **[D]** direct evidence (quoted/stated in vendor docs or source), **[I]** researcher inference, **[U]** unverified / docs silent.
Every claim carries a URL or exact doc path. No design proposed; evidence and gaps only.

Method note / limitation: `cursor.com`, `docs.grok.com`, `docs.x.ai`, `learn.chatgpt.com` and `developers.openai.com` refused direct fetches from this environment (network/UA). For those, evidence comes from search-provider extraction of the *official* page and is marked accordingly; where extraction is the only source I say so. `docs.devin.ai`, `code.claude.com`, `antigravity.google`, `jules.google`, `docs.factory.com`, `ampcode.com` were fetched in full.

---

## 1. Devin Bots + Devin API (Cognition)

Source of record: https://docs.devin.ai/work-with-devin/bots, https://docs.devin.ai/work-with-devin/advanced-capabilities, https://docs.devin.ai/work-with-devin/bots/slack, https://docs.devin.ai/work-with-devin/bots/access-and-security, https://docs.devin.ai/api-reference/overview

**a) Where the human is pulled in.** [D] Three surfaces: (1) the Bot's own chat in the web app — "A Bot has one chat for everything it owns"; (2) **Needs you**, "which opens from the Bot's name at the top of its chat"; (3) Slack/iMessage — the Bot gets its own Slack app and "replies in the thread" (docs.devin.ai/work-with-devin/bots/slack). There is also an "All Bots" page to "see every Bot's sessions at once" (docs.devin.ai/work-with-devin/bots/all-bots).

**b) Typed/queued or undifferentiated chat?** [D] Typed. "Items the Bot can't handle alone are collected under **Needs you**" with an explicit item taxonomy: **Decision** ("Pick one of the options. The Bot marks the one it recommends."), **Review PR** or **Merge PR**, **Permission request**, **Report** or **FYI**. [D] Queue verbs exist: "You can also reply to an item in your own words, **snooze** it, or **dismiss** it." No documented *assign* action. [I] This is the closest shipped analogue to "typed decision point" found in this research — item kinds + snooze + dismiss, distinct from chat.

**c) Does it act on the human's behalf?** [D] Yes, in a bounded way. The Bot "follows up on those sessions" and "resolves conflicts" (advanced-capabilities), i.e. it speaks into child sessions without the human. [D] It can also author PRs as the human: "**Pull requests as you** — A Bot opens pull requests as itself unless the person who asked for the work lets it open them as that person", per-person toggle "Open pull requests as me", with the invariant "**A grant never exceeds the giver**" and "A sign-in lasts only while the giver still has it" (bots/access-and-security). [D] It does **not** self-answer decisions: a permission request appears as "an approval card that says what approving will share". [U] Docs do not state whether a `Decision` item auto-resolves or escalates on timeout — no timeout/escalation policy is documented.

**d) Vendor-recommended human cadence.** [D] Explicitly low-cadence: "Give a Bot an outcome to own, not a task to finish… After that, a message to the Bot is usually a check-in: `anything waiting on me?`". [D] Monitoring is the product's job: the coordinator is "woken automatically, even if it is asleep, so it doesn't poll and you don't have to prompt it to check" (advanced-capabilities). [D] Human action list is exactly the Needs-you table (decide / review or merge PR / approve permission / read report).

**e) On-demand spawning, depth-bounded?** [D] Yes, on demand and implicit: "Devin automatically breaks down large tasks and delegates to managed Devins when it makes sense… 'spin up a managed Devin for each module'". [D] Depth bound is documented only as *approval*, not depth: "By default it starts child sessions without asking first; to review each batch before it launches, turn off **Auto-approve child sessions**". [U] No documented maximum depth, fan-out cap, or recursion guard for child sessions. [D] A separate structured form exists: **Dynamic Workflows** — "a deterministic Python script that orchestrates a team of Devin agents" (docs.devin.ai/work-with-devin/dynamic-workflows).
[D] API: sessions are first-class (`POST /v3/organizations/{org}/sessions`, `child_session_ids`, `parent_session_id`); "you can create sessions on behalf of any user… `create_as_user_id`… sessions appear in that user's session list" (api-reference/overview). [U] No documented API resource for *Needs you* items — the taxonomy appears UI-only; not found in the v3 reference index.

---

## 2. Anthropic (Claude Code agent teams, Agent SDK subagents, cloud sessions, Projects, multi-agent writeup)

Sources: https://code.claude.com/docs/en/agent-teams, https://code.claude.com/docs/en/claude-code-on-the-web, https://code.claude.com/docs/en/claude-projects, https://code.claude.com/docs/en/pr-steward, https://code.claude.com/docs/en/agent-sdk/subagents, https://www.anthropic.com/research/multi-agent-research-system

**a) Where the human is pulled in.** Four distinct surfaces:
- [D] Agent teams: the **terminal**, via the lead's agent panel — "The lead's terminal lists teammates in the agent panel below the prompt input"; teammates' permission prompts "appear in the lead session, so approve them there yourself".
- [D] Cloud sessions: claude.ai/code sidebar + the **Changes** card ("Click the line counts on the Changes card to open the diff view").
- [D] Projects: the **Overview** pane beside the coordinator conversation — "See what needs you in Overview… While the pane is closed, the button shows a dot when a thread is waiting on you"; desktop notifications fire "when Claude posts in the conversation, a thread hits an error, or a thread needs your input".
- [D] PRs: GitHub review threads, via **Auto-fix** and **PR Steward**.

**b) Typed/queued or undifferentiated chat?** [D] Projects is typed and queued — the Overview pane's Threads tab has fixed states: **Ready for review** (PR open awaiting review), **Waiting on you** (needs reply/approval, or failed), **Working**, **Landing** (PR queued to merge / auto-merge on), **Idle**, **Resolved**. [D] Agent teams is **not** typed: coordination is natural language ("Tell the lead what you want in natural language") plus a shared task list with three states (pending / in progress / completed) that agents, not humans, claim. [I] So Anthropic ships both ends: a typed state machine in Projects, raw chat in agent teams.

**c) Does it act on the human's behalf?** [D] Yes, and this is the most explicit precedent found. Auto-fix: "Claude receives GitHub events for the PR… **Clear fixes**: if Claude is confident in a fix and it doesn't conflict with earlier instructions, Claude makes the change, pushes it… **Ambiguous requests**: if a reviewer's comment could be interpreted multiple ways or involves something architecturally significant, Claude asks you before acting." [D] Reply-as-you with a disclosure guard: "Claude may reply to review comment threads on GitHub… These replies are posted using your GitHub account, so they appear under your username, but each reply is labeled as coming from Claude Code". [D] Documented hazard of that: it "can trigger those workflows" (comment-triggered CI/Atlantis).
[D] PR Steward: "pushes commits and replies to comments **without asking first**" while the `claude-pr-steward-watching` label is present; guards are structural: "Steward is **designed not to approve or merge** pull requests. Use branch protection to require the approvals you want"; "**Choice of approach**: Picks one itself, and doesn't ask you which to take"; "**Large or design-level review requests**: Replies, and doesn't push or resolve the thread, unless the reviewer says which change to make"; per-user opt-outs include "Don't reply to reviewers for me".
[D] Crucially, the coordinator cannot clear a human gate: "When a thread needs your approval, the prompt is inside that thread and the thread waits until you answer it there. If you tell Claude in the project conversation to proceed, the thread keeps waiting."

**d) Vendor-recommended cadence.** [D] Agent teams: active steering is recommended — "**Monitor and steer**: Check in on teammates' progress, redirect approaches that aren't working… **Letting a team run unattended for too long increases the risk of wasted effort**"; tasks should be sized so teammates don't "work too long without check-ins". [D] Projects is the opposite recommendation: "**Walk away and come back to finished work**"; "you can send a batch of tasks, tell Claude to start without asking you to confirm, and walk away. When you're back, you can find the threads that need you under **Waiting on you**". [I] The two docs recommend opposite human cadences for the same vendor — evidence that cadence is tied to surface, not to a house doctrine.
[D] Agent SDK: subagents are described as context/tooling isolation ("Define and invoke subagents to isolate context, run tasks in parallel, and apply specialized instructions"), with no human-in-the-loop recommendation (code.claude.com/docs/en/agent-sdk/subagents).
[D] Research writeup: no human decision point is described at all — the loop is lead agent → parallel subagents → synthesis; the documented bottleneck is machine-to-machine ("our lead agents execute subagents synchronously… the lead agent can't steer subagents"). The only human-adjacent guidance is evaluative: "Human evaluation catches what automation misses." [I] Anthropic's research post therefore recommends *no* human role inside the loop; humans appear before (query) and after (eval).

**e) On-demand spawning, depth-bounded?** [D] Agent teams: on demand by the lead — "Claude decides the number of teammates to spawn based on your task, or you can specify exactly"; spawning is silent ("Claude Code doesn't ask you to confirm the launch"); no hard cap — "There's no hard limit on the number of teammates, but practical constraints apply", with guidance "Start with 3-5 teammates". [D] Not available headless: "In non-interactive mode with the `-p` flag, including Agent SDK sessions, Claude doesn't spawn teammates". [D] Subagents (SDK): spawning is programmatic via the `agents` parameter. [D] Research system: effort scaled by prompt rules — "Simple fact-finding requires just 1 agent with 3-10 tool calls… complex research might use more than 10 subagents"; early failure mode was "spawning 50 subagents for simple queries" — a prompt-level, not hard, bound.

---

## 3. OpenAI (Codex cloud, Codex-as-reviewer, Agents SDK, background surfaces)

Sources: https://learn.chatgpt.com/docs/cloud, https://learn.chatgpt.com/docs/notifications, https://learn.chatgpt.com/docs/codex-manual, https://learn.chatgpt.com/docs/automations, https://learn.chatgpt.com/docs/agent-configuration/subagents, https://learn.chatgpt.com/docs/developer-commands, https://openai.github.io/openai-agents-python/multi_agent/ (all via search-provider extraction of the official page; direct fetch blocked)

**a) Where the human is pulled in.** [D] Codex Cloud: web / mobile / desktop app — "Review changes and continue from the web, mobile, or desktop app"; per-task "Review the work: Inspect changed files and check results, request follow-up changes, and commit or open a pull request". [D] A dedicated attention surface exists: **Activity view** — "select the bell in the sidebar to see chats that are unread, running, or waiting for your response" (learn.chatgpt.com/docs/notifications). [D] The desktop app has a floating "pet" that "can show when a chat is Running, **Needs input**, Ready, or **Blocked**". [D] Notifications are configurable per kind: "Separate controls let you turn **permission and question notifications** on or off." [D] Scheduled runs get their own inbox: "The Scheduled view acts as your inbox… an unread indicator shows when a run needs your attention" (docs/automations). [D] PR review: comments on GitHub and in the Code Review plugin; "Use your personal inbox to find GitHub pull requests… Choose Assigned to me…".

**b) Typed/queued or undifferentiated chat?** [D] Partly typed. Typed *states* exist (unread / running / waiting for your response; Running / Needs input / Ready / Blocked; review "Assigned to me / my team / authored by me"). [D] Typed *actions* also exist at the CLI: `codex queue --thread <SESSION_ID> --message "…"` queues a message into an existing session, `codex cloud list --json` returns per-task `status`, `is_review`, `attempt_total`. [U] No documented per-item decision taxonomy (no decision kinds, no snooze/dismiss/assign) equivalent to Devin's *Needs you*; the pull-in unit remains the chat/task.

**c) Does it act on the human's behalf?** [D] Codex-as-reviewer does: automatic cloud reviews post findings on GitHub before you open the PR ("Codex can review a GitHub pull request before you open it. Comments appear on GitHub and in Code Review"), plus `@codex review` triggers and AGENTS.md review rules. [D] Follow-ups inside a task are agent-driven ("ask for any changes in the same chat"). [U] No documented feature where Codex answers a reviewer's comment or a human decision *as the human*; automatic review comments are posted by the integration, not as the human. [I] Asymmetry vs Anthropic: OpenAI automates the reviewer role, Anthropic automates the author's reply-to-reviewer role.

**d) Vendor-recommended cadence.** [D] Delegate, then return: "Each task has its own workspace and can keep working while your computer is asleep"; "Keep work moving"; "Start three small, separate tasks and review them as each finishes" (cloud). [D] Explicit warning against a set-and-forget reading of delegation appears in third-party handbook, not vendor docs — excluded. [I] The vendor's own cadence guidance is thin: it documents *where* to look (Activity, Scheduled inbox, notifications) but not *how often*; no "check every N minutes" statement found.

**e) On-demand spawning, depth-bounded?** [D] Yes: "ChatGPT Work and Codex can run subagent workflows by spawning specialized agents in parallel and then collecting their results in one response… The app surfaces each subagent thread so you can inspect its work" (codex-manual); "Current local Codex releases delegate when you ask directly or when applicable `AGENTS.md` or skill instructions request it" (agent-configuration/subagents). [U] No documented depth bound or fan-out cap for Codex subagents. [D] SDK side has the two canonical patterns with an explicit "who owns the answer" rule: **Handoffs** ("Control moves to the specialist agent") vs **Agents as tools** ("A manager should stay in control and call specialists as b…"), and the SDK page names the pattern "Manager (agents as tools): A central manager/orchestrator invokes specialized sub-agents as tools and retains control of the conversation" (openai.github.io/openai-agents-python/multi_agent/ and /agents/). [D] No human-decision surface is defined by the SDK — it is a library, not a product surface.
[D] "Background mode": no vendor doc uses that phrase for Codex. Documented async surfaces are cloud tasks, `codex queue`, scheduled tasks, and the Claude-Code plugin's "manage background jobs" (`/codex:rescue`, `/codex:status`, `/codex:result`, `/codex:cancel` — github.com/openai/codex-plugin-cc). [U] Whether an official `codex exec` background mode is documented: not found.

---

## 4. xAI / Grok

**What actually exists (verified).** [D] **Grok Build** (`grok`) is xAI's documented coding agent: "SpaceXAI's terminal-based AI coding agent… a full-screen TUI… interactively, headlessly for scripting/CI, or embedded in editors via the Agent Client Protocol (ACP)" — README of the official source repo, https://github.com/xai-org/grok-build (fetched raw). [D] Same README points to `docs.x.ai/build/overview` and says the user guide ships in-tree at `crates/codegen/xai-grok-pager/docs/user-guide/`.
[D] Search-extracted content from `docs.grok.com/build/*` (branded "SpaceXSI Docs") documents a desktop **Agents Window**, Bugbot, Automations, and Plan/Ask/Auto/Always-approve modes; `docs.grok.com/build/whats-new` states the CLI "combines the best of the two CLIs, the Grok CLI and the Cursor CLI… runs a new, improved version of Cursor's agent harness underneath, with features like third-party models, **agent messaging**, **dynamic workflows**, **Remote Control**, and **cloud send**." [U] I could not fetch docs.grok.com or docs.x.ai directly, so these statements are unverified against rendered pages; the Cursor-harness claim also makes the two doc surfaces hard to attribute (see Contradictions).

**a)–e) Answers, with gaps stated:**
- a) [D-extracted] Surfaces: TUI, headless `-p`, ACP for editors, plus a desktop Agents Window and Slack/Linear/PagerDuty/webhook-triggered automations. [U] No documented inbox/"needs you" page found for Grok.
- b) [D] Typed gates exist but are *permission* gates, not decision queues: Plan mode gates file edits ("only Markdown files can be edited until you approve"), and modes cycle Agent → Plan → Ask → Auto → Always-approve. [U] No queue/snooze/dismiss/assign verbs documented.
- c) [U] No documented "reply as the human". Grok Build docs describe the agent acting inside its own session; no equivalent of PR Steward or Devin's "pull requests as you" was found.
- d) [U] No vendor cadence guidance found. [I] The documented loop (agent messaging + Remote Control + cloud send) implies the human steers from a remote surface rather than being paged.
- e) [D] Sub-agents exist and depth is bounded by *policy*, not depth: Gemini-style recursion protection is a Google property, not xAI's — for Grok the only bound found is the agent definition's own limits (see Google/Gemini CLI for the contrast). [U] No xAI-documented spawn depth bound.

**Verdict:** the surface is **thin for this intent**. xAI ships a capable single-agent harness with remote control and messaging, but no documented typed decision inbox, no documented act-as-human path, and no documented "manager of agents" role. [I]

---

## 5. Google (Jules, Antigravity, Gemini CLI subagents)

Sources: https://jules.google/docs/review-plan/, https://jules.google/docs/api/reference/types/, https://antigravity.google/docs/swarm/, https://antigravity.google/docs/teamwork/, https://antigravity.google/docs/subagents/, https://antigravity.google/docs/cli/commands/agents/, https://antigravity.google/docs/overview/, https://geminicli.com/docs/core/subagents/

**Jules**
- a) [D] Web app task list / repo view + **plan review** + GitHub PR ("Jules will present its plan… Click **approve plan**").
- b) [D] Typed at the API level, and unusually explicit: `Session.state` enum = `QUEUED | PLANNING | AWAITING_PLAN_APPROVAL | AWAITING_USER_FEEDBACK | IN_PROGRESS | PAUSED | FAILED | COMPLETED`; `requirePlanApproval` boolean; `automationMode` = `AUTO_CREATE_PR`; `Activity` kinds include `PlanGenerated`, `PlanApproved`, `UserMessaged`, `AgentMessaged`, `ProgressUpdated`, `SessionCompleted`, `SessionFailed`. Endpoints: `sessions.approvePlan`, sendMessage. [U] No snooze/dismiss/assign verbs.
- c) [D] Partly, by *policy*: `AUTO_CREATE_PR` "Automatically create a pull request when code changes are ready". [U] No documented act-as-human (no replies as you).
- d) [D] Explicit no-babysitting guidance: "**If you navigate away, Jules will eventually auto-approve the plan, which is set on a timer. So there is no need to babysit.**" [I] This is the strongest vendor statement found that the decision point is *optional* — the product proceeds without the human.
- e) [D] Multiple tasks can run simultaneously ("You can launch multiple tasks at a time"); [U] no documented sub-agent spawning or depth bound inside a Jules session.

**Antigravity** — note the naming shift: [D] "Evolved from the **Agent Manager** into a standalone desktop command center (Antigravity App)" (antigravity.google/docs/overview/). So "Agent Manager" is now the App plus its panels, and `/agents` in the CLI opens "the interactive Agent Manager panel" for "Custom agent selection and discovery" and "Subagent monitoring and control".
- a) [D] Surfaces: Overview/side panel **Subagents** list ("open Subagents and select a subagent to follow its conversation"); `/agents` panel in the TUI; a **Review** pane for diffs with line comments; **Remote Control** with "browser push notifications when tasks complete or when your input is needed".
- b) [D] Partly typed. Per-subagent *state* is typed (Active / Waiting / Killed for swarm members; "Standing by" grouping), and approval is a distinct interaction: `Alt + J` = `subagent.jump_to_waiting` ("Instantly switches focus to the next subagent awaiting confirmation"), `Ctrl + K` = `subagent.approve_fast` ("Instantly approves the pending subagent action") (docs/cli/reference.md). [U] No queue object with snooze/dismiss/assign.
- c) [U] No documented act-as-human. The human is the approver, not the approved-for.
- d) [D] Two different recommendations by command: `/swarm` — "The coordinator is your main point of contact… it stays free to respond while the workers run" (steer the coordinator, not the workers); `/teamwork` — "To ensure alignment before writing code and avoid constant back-and-forth interruptions, Teamwork splits every project into two clear phases", Phase 1 being a **scoping interview** ending in a reviewable prompt artifact you approve once, Phase 2 "autonomously without needing step-by-step prompts". [I] `/teamwork` is the clearest shipped instance of "one typed decision up front, then silence".
- e) [D] On-demand spawning with an explicit depth bound — this is the one product that documents the bound: "**Recursion protection:** To prevent infinite loops and excessive token usage, subagents **cannot call other subagents**" (geminicli.com/docs/core/subagents/, Gemini CLI). Antigravity's own subagents page documents workspace modes (`inherit` / `branch` / `share`) and clean context, but no explicit depth cap. [D] Antigravity offers four distinct orchestrators (`/boost`, `/swarm`, `/teamwork`, plain subagents) with a vendor comparison table stating horizon and coordination model per command.

**Gemini CLI** — [D] subagents are "exposed to the main agent as a tool of the same name", have `max_turns` (default 30) and `timeout_mins` (default 10), and **cannot spawn further subagents**. [D] Google's own blog warns: "Multiple agents editing code at the same time can lead to conflicts… Parallel subagents will also lead to usage limits being hit faster" (developers.googleblog.com, 2026-04-15).

---

## 6. Cursor (Cloud Agents, Bugbot, Automations)

Sources (search-provider extraction of official pages; direct fetch blocked): https://cursor.com/help/ai-features/cloud-agents.md, https://cursor.com/docs/cloud-agent/automations, https://cursor.com/docs/bugbot, https://cursor.com/docs/release-notes/cloud-agents, https://cursor.com/product/slack

- a) [D] Surfaces: web dashboard / IDE / CLI / API / **Slack** / GitHub / Bitbucket / Linear / mobile — "Start from the web app, IDE, CLI, API, Slack, GitHub, Bitbucket, Linear, or mobile"; handoff is a pushed branch + PR ("Cloud Agents open a pull request by default… unless you turn PR creation off"), plus a screen recording of the change working. [D] Slack is a first-class pull-in: "@Cursor reads the thread, picks the work, ships a PR", and admins can set a **Reply mode** — "Follow threads, the default, lets Cursor pick up plain replies in its threads when they're useful, while **Mentions only** limits it to replies that @mention Cursor".
- b) [D] Mostly **not** typed. The unit is a cloud agent run with a status; automation runs have `FINISHED` / `IDLE` / `latestRunId` states in the API ("Nothing in the API marks the last run, so keep polling `latestRunId`"). [D] Typed triggers are rich (scheduled, PR opened/pushed/merged, CI completed, Slack message/emoji, Linear status, Sentry, PagerDuty, webhook) but those are *inputs*, not human-decision items. [U] No documented decision-item taxonomy with snooze/dismiss/assign.
- c) [D] Yes, on explicit human instruction inside a thread: the Slack surface shows "lgtm @cursor merge it → Cursor APP now 3" (cursor.com/product/slack). [D] Bugbot acts as a reviewer: "It runs automatically on each PR update, or you can trigger it manually" (`cursor review` / `bugbot run`), and there is a managed "PR Routing & Approval" agent that "routes pull requests to reviewers and can approve low-risk changes" (docs/cloud-agent/automations). [D] Guard: "Bugbot ignores these commands when a bot account or GitHub App posts them."
- d) [U] No explicit "how often should a human look" statement found in the extracted docs. [I] The design intent is stated instead of a cadence: "Cloud Agents handle coding tasks **without you needing to be in the loop**"; the human returns at PR review or via a mobile "Ready for review" notification.
- e) [D] Sub-agents: cloud agents run in isolated VMs and can use multi-repo environments; [U] no documented depth bound, and no documented spawn-from-agent primitive equivalent to `invoke_subagent`.

---

## 7. Factory Mission Control, Amp, Cognition/Windsurf Cascade

**Factory — Mission Control** (https://docs.factory.com/missions/overview, /missions/running-cli, /missions/running-app, /harness/subagents)
- a) [D] A dashboard named for the role: "**Mission Control** orchestration view… track progress across features and milestones, see which agents are working on what, and intervene when things need adjustment"; the Factory App gives "a richer Mission Control" with "visibility into what your orchestrator, workers, and validators are doing". CLI entry: `Ctrl+T` opens Mission Control.
- b) [D] Partly typed: the plan is a structure of **features** and **milestones**, and the human gate is plan approval — "Once a plan is approved, Droid enters Mission Control". [D] The doc's own verbs are *monitor / unblock / redirect*: "Monitor progress, **unblock workers**, and redirect the orchestrator". [U] No per-item decision kinds, no snooze/dismiss/assign.
- c) [U] No documented act-as-human. The orchestrator is explicitly conversable instead: "Missions are not fire-and-forget. The orchestrator is an agent, and you can talk to it."
- d) [D] Upfront plan, then intervene on exception; and a stated sizing heuristic: "the sweet spot is **about 1–500 features**", plus a prerequisite that the repo be at Agent Readiness Level 4 because the mission "runs user-facing QA testing… and self-correct[s] as it goes". [D] Vendor lists its own open questions, including "Is parallelization necessary?" — [I] an unusually candid statement that the manager-of-agents premise is still unproven by this vendor.
- e) [D] Workers are spawned by the orchestrator; custom subagents ("custom droids") run "in a fresh context window". [U] No documented depth bound.

**Amp** (https://ampcode.com/docs/models-and-subagents, /docs/tools)
- a) [D] The **thread** only; no inbox, no dashboard. Subagents surface as steps in the thread.
- b) [D] Not typed; explicitly opaque to the human: subagents "work in isolation, so they can't communicate with each other, **you can't guide them directly**"; "The main agent receives their final summary rather than monitoring their step-by-step work." [I] Amp deliberately removes the human's ability to address a subagent — the opposite of a decision-point surface.
- c) [U] None documented.
- d) [D] The cadence advice is thread hygiene, not monitoring: "Use one thread per task… Threads and tasks can go on forever but shouldn't" (ampcode.com/docs/prompting).
- e) [D] On-demand, agent-decided ("Amp chooses subagents automatically… you can also ask"), two kinds (`Task`, `Read Thread`), with `oracle` / `librarian` / `finder` available as plugins. [U] No depth bound documented.

**Cognition / Windsurf Cascade** — [D] Cascade is now *legacy*: "Cascade is the legacy agent in Devin Desktop. Devin Desktop no longer starts new Cascade conversations… New conversations start with **Devin Local**" (docs.devin.ai/desktop/cascade). [D] Devin Local "can spawn independent subagents to handle subtasks — either in the foreground or background", plus a "Quick Review" subagent, and is the same harness as Devin CLI. [I] Therefore the Windsurf-era multi-Cascade workflow (multiple Cascades, worktrees, `arena mode`) has no independent manager surface; the manager surface for this vendor is Devin Bots / Needs you (§1).

---

## Synthesis

### (i) The surface each product uses for "human, decide this"

| Product | Primary surface | Second surface | Typed item model? |
|---|---|---|---|
| Devin Bots | **Needs you** list on the Bot chat | Slack thread / iMessage | **Yes** — Decision, Review PR, Merge PR, Permission request, Report/FYI; snooze, dismiss |
| Claude Code Projects | **Overview pane**, Threads tab | desktop notification + dot | **Yes** — Ready for review / Waiting on you / Working / Landing / Idle / Resolved |
| Claude Code agent teams | agent panel in terminal | split panes | No — natural language + shared task list |
| Claude Code PR Steward | **GitHub PR** (label + comments) | — | No — PR events |
| Codex | **Activity view** + Scheduled inbox | pet status, permission/question notifications, GitHub review | Partial — unread/running/waiting; Running/Needs input/Ready/Blocked |
| xAI Grok Build | TUI / Agents Window; Remote Control push | Slack/Linear/PagerDuty automations | **No** (docs thin) |
| Jules | web task + **plan approval** | GitHub PR | **Yes at API** — 8-state enum, activity kinds |
| Antigravity | **Overview → Subagents**, `/agents` panel | Remote Control push notifications | Partial — Active/Waiting/Killed + `jump_to_waiting` / `approve_fast` |
| Cursor | web/IDE/CLI/mobile run list; **Slack thread** | PR, automations | Partial — run status only |
| Factory | **Mission Control** dashboard | CLI `Ctrl+T` | Partial — features/milestones; monitor/unblock/redirect |
| Amp | thread | — | No |

### (ii) Auto-act on the human's behalf vs only queue

**Auto-acts, with documented guards:**
- **Claude Code Auto-fix / PR Steward** — pushes and replies as you; guards: ambiguous→ask, design-level→reply-only, never approve/merge, "Don't reply to reviewers for me", replies labelled as Claude Code, branch protection expected. [D]
- **Devin Bot** — authors PRs as you (`Open pull requests as me`), replies into child sessions; guards: "A grant never exceeds the giver", grant dies with the giver's access, per-person opt-in. [D]
- **Jules** — `AUTO_CREATE_PR`; guard: `requirePlanApproval`, plus a plan auto-approve timer. [D]
- **Cursor** — merges on explicit in-thread instruction; PR Routing & Approval "can approve low-risk changes"; Bugbot auto-reviews. [D]
- **Antigravity** — `approve_fast` approves a pending subagent action, but only on a keypress. [D]

**Queues only (no act-as-human found):** Codex (reviews as the integration, not as you), Factory, Amp, Grok Build. [U] for the last three as an absence claim.

### (iii) Vocabulary the industry actually uses (vendor terms, quoted)

- **Needs you** — Devin ("Items the Bot can't handle alone are collected under Needs you"). [D]
- **Waiting on you** / **Ready for review** / **Landing** — Claude Projects thread states. [D]
- **Needs input** / **Blocked** — Codex pet and Activity states. [D]
- **AWAITING_PLAN_APPROVAL** / **AWAITING_USER_FEEDBACK** — Jules session states. [D]
- **Agent Manager** — Antigravity (`/agents`, "the interactive Agent Manager panel"). [D]
- **Mission Control** — Factory ("the orchestration view that manages execution"). [D]
- **Coordinator** — Devin ("The coordinator session scopes the work, monitors progress, resolves conflicts"), Antigravity `/swarm` ("your current conversation becomes the swarm's coordinator"). [D]
- **Team lead** — Claude Code agent teams ("The lead's terminal lists teammates in the agent panel"). [D]
- **Manager (agents as tools)** — OpenAI Agents SDK ("A central manager/orchestrator invokes specialized sub-agents as tools and retains control"). [D]
- **Orchestrator** — Factory, Antigravity (`Orchestrator` model selector), Anthropic research ("orchestrator-worker pattern"). [D]
- **Auto-approve child sessions**, **Snooze**, **Dismiss**, **Auto-fix**, **Pull requests as you** — Devin / Claude Code. [D]
- **Scoping interview** — Antigravity `/teamwork`. [D]

No vendor uses "decision point", "decision inbox", "human gate", or "typed decision" as a product term. [I]

### (iv) Explicit "no precedent found" list

1. **A decision queue that the coordinator cannot answer for the human.** Only Claude Projects states the guard ("If you tell Claude in the project conversation to proceed, the thread keeps waiting") — and only for permission prompts, not for all decisions. No product documents a general rule that a decision item is unanswerable by the orchestrator. [D]/[U]
2. **Escalation-on-timeout for human decisions.** Not documented anywhere; the closest is the *opposite* — Jules' plan auto-approves on a timer. [U]
3. **Assign a decision item to a different human.** Devin has `assign`-like access levels for Bots (Can use / configure / share) but no per-item assignment. [U]
4. **Depth bounds on agent-spawned agents.** Only Gemini CLI documents recursion protection ("subagents cannot call other subagents"). Devin, Anthropic, OpenAI, Cursor, Factory, Amp, Antigravity document no depth cap. [D]/[U]
5. **A documented human cadence ("check every N minutes / per task").** No vendor states a number. The nearest statements are qualitative and contradictory across vendors: "Letting a team run unattended for too long increases the risk" (Anthropic agent teams) vs "there is no need to babysit" (Jules) vs "Walk away and come back to finished work" (Claude Projects). [D]
6. **A machine-readable API for the human-decision queue.** Devin's Needs-you taxonomy has no documented API resource; Jules exposes only state/activity enums; Cursor's automation API exposes run state only. [U]

---

## Contradictions

1. **Anthropic contradicts itself on cadence.** agent-teams: "Monitor and steer… letting a team run unattended for too long increases the risk of wasted effort." Projects: "Walk away and come back to finished work." Both official, same vendor, same month. Not resolved in the docs; [I] tied to surface (terminal team vs cloud threads).
2. **"No need to babysit" vs "monitor and steer" across vendors.** Jules auto-approves plans on a timer; Claude agent teams and Factory both warn against leaving work unattended. No vendor explains the tradeoff.
3. **xAI doc attribution.** `docs.grok.com/build/*` is branded "SpaceXSI Docs" and its Automations page text overlaps Cursor's Automations page nearly verbatim (identical trigger tables, `backgroundComposerId`, `api2.cursor.sh` webhook URL), while its "what's new" says Grok Build "runs a new, improved version of Cursor's agent harness underneath." [I] The overlap is consistent with a shared/reused harness and shared docs, but I could not fetch the rendered pages to confirm which vendor authored which sentence — treat Grok-surface claims above as extracted, not verified.
4. **Codex "background mode".** Third-party guides describe `codex exec` backgrounding as the background feature; official docs document cloud tasks, `codex queue`, and scheduled tasks instead. Official docs never use "background mode". Recorded rather than resolved.

## Missing evidence

- Devin: any timeout/escalation policy for `Decision` items; any API for Needs-you items; any documented child-session depth cap.
- Anthropic: whether Projects' "Waiting on you" state distinguishes decision kinds beyond reply/approval/failure; whether Auto-fix has a "reply as me" opt-out separate from PR Steward's.
- OpenAI: a per-item decision taxonomy; any act-as-human path; any depth bound for Codex subagents.
- Cursor: any cadence guidance; any typed decision item; the rendered Cloud Agents doc (fetch blocked — all Cursor claims rest on provider extraction).
- xAI: rendered docs for the Agents Window / any decision surface; any depth bound.
- All: no vendor publishes a "human attention budget" or an SLA for answering a queued decision.

## Sources

Kept:
- Devin Bots (https://docs.devin.ai/work-with-devin/bots) — the Needs-you taxonomy; primary.
- Devin Advanced Capabilities (https://docs.devin.ai/work-with-devin/advanced-capabilities) — coordinator wake-up, auto-approve child sessions.
- Devin Bot access and security (https://docs.devin.ai/work-with-devin/bots/access-and-security) — "pull requests as you", grant bounds.
- Devin API overview (https://docs.devin.ai/api-reference/overview) — `create_as_user_id`, session attribution.
- Claude Code agent teams (https://code.claude.com/docs/en/agent-teams) — team lead, TeammateIdle, cadence advice.
- Claude Code Projects (https://code.claude.com/docs/en/claude-projects) — typed thread states, approval cannot be delegated.
- Claude Code in the cloud (https://code.claude.com/docs/en/claude-code-on-the-web) — Auto-fix guards, reply-as-you labelling.
- PR Steward (https://code.claude.com/docs/en/pr-steward) + /pr-steward-pull-requests — act-as-human with explicit limits.
- Anthropic multi-agent research system (https://www.anthropic.com/research/multi-agent-research-system) — no human in the loop; synchronous bottleneck.
- OpenAI Agents SDK multi-agent (https://openai.github.io/openai-agents-python/multi_agent/) — handoffs vs manager pattern.
- Jules review-plan (https://jules.google/docs/review-plan/) — plan auto-approve timer.
- Jules types (https://jules.google/docs/api/reference/types/) — state/activity enums, AUTO_CREATE_PR.
- Antigravity /teamwork (https://antigravity.google/docs/teamwork/) and /swarm — scoping interview, Sentinel/Orchestrator, worker states.
- Antigravity CLI reference (https://antigravity.google/docs/cli/reference.md) — `subagent.jump_to_waiting`, `subagent.approve_fast`.
- Gemini CLI subagents (https://geminicli.com/docs/core/subagents/) — recursion protection, max_turns.
- Factory Missions (https://docs.factory.com/missions/overview) + running-cli — Mission Control, monitor/unblock/redirect.
- Amp models & subagents (https://ampcode.com/docs/models-and-subagents) — "you can't guide them directly".
- Devin Desktop Cascade (legacy) (https://docs.devin.ai/desktop/cascade) — Cascade superseded by Devin Local.
- Grok Build source repo (https://github.com/xai-org/grok-build) — primary evidence that the product is `grok`/Grok Build.

Rejected/deprioritized:
- devin.ai/bots, cursor.com/cloud, cursor.com/bugbot, cursor.com/automate — marketing pages, excluded by the brief.
- kipt.me, fenbs.ai, agentstacklist.com, arantic.com, crewmark.ai, aireiter.com, themodelatlas.com, antigravityskills.com, devincentral.com, bytebytego, zenml, simonwillison.net, newingham.org, grok-wiki.com — secondary/comparison/rehosted docs; used only as discovery hints, never as evidence.
- learn.chatgpt.com/codex-manual codexhandbook.com, foreman.steamfield.io — third-party Codex handbooks; their "delegate and follow up" cadence advice was excluded as non-vendor.
- anthropic cookbook dynamic-workflows — interesting but describes scripted orchestration, not a human decision surface; dropped for space.
