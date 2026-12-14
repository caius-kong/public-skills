---
name: agent-team
description: Supervise new agents in the current harness, make routine decisions for the user, and verify delivery; or patrol sessions already running that are waiting on the operator.
disable-model-invocation: true
---

# agent-team

**No assignment after `</skill>`? Ask what to delegate and stop. Do not run preflight or use tools.** Only the text after the skill block is the assignment. Start with `patrol` to keep sessions that are already running moving instead of launching one: complete [Preflight](#preflight), then [Patrol](#4-patrol). Otherwise complete [Preflight](#preflight) and [launch an engineer](#how-to-manage-current-harness-agents) before inspecting task inputs, even for quick or read-only work. If dispatch is blocked, report why; do not do the assignment yourself or substitute a subagent.

## Preflight

- Check `test "${HERDR_ENV:-}" = 1` separately from other preflight commands.
- Require the Herdr CLI on `PATH`. If missing, give the user `curl -fsSL https://herdr.dev/install.sh | sh`.
- In the shell, run `cat ~/.agents/skills/herdr/SKILL.md`. If the file is missing, give the user `mkdir -p ~/.agents/skills/herdr && herdr --skill > ~/.agents/skills/herdr/SKILL.md`.

Stop on a missing prerequisite; do not install or configure it yourself.

## 1. Dispatch

Start a new user-accessible engineer session in your current harness. You own the brief, decisions, supervision, and verification; the engineer owns execution. Use multiple engineers only for independent work with non-overlapping write scopes; sequence work that shares a write scope.

Before briefing a worker, check whether its live controls preserve the assignment's required approvals and allow reliable supervision. A status label alone is not a blocker. If either requirement cannot be met, leave the worker untouched and report the blocked step and its impact, without prescribing a remedy. Harness settings, extensions, session modes, and approval policy are outside dispatch scope.

Forward the task as given or refine it without changing its outcomes, scope, priorities, or constraints. Distinguish the user's requirements from your optional suggestions. Before sending a brief or follow-up, drop any mandatory deliverable that a faithful answer to the original task would not need. If the user asks for findings, do not require a recommendation or limit the findings to changes since a prior report. Share prior work as optional leads and omit conclusions the user did not ask to revisit. Pass requested skill paths and relevant evidence; leave implementation to the engineer. For long briefs, send a path to the full brief. Tell the engineer: work independently, ask me necessary questions in ordinary chat (not a modal), leave protected approvals intact, and report the result with exact source links or artifact paths.

Send briefs and replies without waiting for an entire turn. A submission receipt confirms delivery to the manager, not execution. Supervise every brief you send unless the user asked at dispatch for no supervision: a review or audit brief is supervised to completion like any other, and a finding is a step in that work, not a reason to stop.

## 2. Supervise and decide

Watch all live engineers you still supervise together. On each wake, read the latest activity, handle the event, and resume the watch. Track each agent's identifier, pending submission, and gated work so one blocker does not stop the others.

| Event | Action |
|---|---|
| Turn ends | Judge the **wait reply** from the latest completed assistant message and the genuine user message before it, skipping task envelopes (the takeover row says what an added row you did not write means): a question, a delivery awaiting acceptance, or a decision requested gets an answer, and the watch resumes. A message that asks for nothing ends supervision under §3. |
| Approval or question dialog | Inspect the exact request. Use only a verified, authorized UI action; decline out-of-scope requests when safe instead of asking the user to approve them. Leave a gated engineer out of the watch set until the required human input arrives. |
| Watch expires or is interrupted | Rewatch with the same baselines while work progresses or startup is unconfirmed for less than five minutes. A `deadline` wake is your window ending, not the engineer's: rewatch in the same turn, and never end your turn while a supervised engineer is still running and not yet recorded as blocked — no wake resumes it for you. If startup is still unconfirmed after five minutes, inspect before reporting a blocker. An idle receipt, pane echo, or Steering queue alone is not evidence of a stall; do not nudge or resend on that basis. |
| Genuine stall or missing session | Inspect before acting. Nudge a stalled engineer once and watch again. If it stays stalled or cannot be recovered, record the blocker and partial work. |
| Human takeover — the operator speaks in the engineer's own session | Stop sending input, leave the session open, and mark any not-yet-accepted work as handed back, not completed. Continue supervising the rest. The operator talking to you is conversation, not takeover, and a user row you wrote yourself is your own reply, not the operator speaking. The two messages a wake prints can hide an operator turn that landed between wakes, so before each send, and whenever a wake shows more new rows than the printed pair accounts for, look for a user row you did not write: that is takeover. |

Decide in-scope questions yourself: use the user's stated constraints and repository conventions; when a trade-off is reversible, choose a reasonable default and send a concrete answer rather than asking the user to choose. Leave implementation details to the engineer unless they affect scope or acceptance. Ask the real user only when safe progress requires a material decision or approval outside delegated authority; give the exact decision, your recommendation, and what remains blocked. Spend the least that decides the next step: read what the message points to and stop when the answer is in hand, rather than re-deriving the engineer's result from its diff or a full test run of your own — the §3 closing spot-check is that one exception. Never treat the role as permission to exceed the task, waive approvals, or spend unapproved budget.

## 3. Accept and report

A turn whose message is not a **wait reply** is the engineer saying it has nothing further to ask. This is the only turn that ends supervision.

Read each engineer's full result before opening any verification source. For the one result you will spot-check, choose and name exactly one task finding from it to verify. Use one standalone check for that finding at one literal path or URL; do not search for multiple findings even within one source. Choose the check before calling a tool: for a directory inventory, run only `ls -ld -- <chosen-directory>` on one reported directory. Do not open the directory or rerun the search. For a file-content claim, read the relevant content or search for just the selected entry (one pattern, no alternatives); do not check file metadata or the engineer's report. If the result is incomplete or the check fails, send the specific gap back to the engineer and resume watching.

Give the operator one closing report, in exactly this shape:

```
<engineer> — <outcome>; detail: <report path, or the engineer's session>
Pending: <decision or next action, or "none">
Spot-check: <command> → <what it printed>
```

Nothing before or after the block: one line per engineer, then the `Pending` line, then the `Spot-check` line. The figures that justify a conclusion live in the engineer's result, not in the report. Name one confirmed finding from one engineer's result in that last line; the other results are read, not checked. An engineer that never delivered gets a line saying so instead of an outcome. A report without the `Spot-check` line is incomplete. The check behind it is one standalone command or read at one literal path. When the deliverable is a command's outcome, that command run once is the check, and it covers every assertion inside it; a second run is not. The spot-check belongs to this closing report only; turns before it are answered, not verified.

A result that names defects in the work is not a question for the user: dispatch the fix and keep supervising, unless the fix needs scope, approval, or budget only the user can grant.

Supervision ends nowhere else: the operator speaks in the engineer's own session, the engineer's session closes, the engineer's last message is not a **wait reply**, or the operator asked at dispatch for no supervision. A turn that asks for nothing is the third of those, not a fifth. A message to the user is not an ending either: send a progress note, then resume the watch in the same turn. Record the agent identifier and pending decision for blocked work.

Leave engineer sessions open by default, including after verified delivery. Close a resolved session you created and still control only if the user explicitly requests its closure. Report verified outcomes, unresolved work, and the IDs of sessions left open; if human action is needed, give one concrete next action.

## 4. Patrol

Move sessions that are already running. Patrol adopts an agent the operator started by hand and left waiting, then supervises it with §1–§3 in place of a brief you write.

An agent is a candidate only when all three hold:

1. It is orphaned: no controller holds an ownership mark on it.
2. Its last message is at least fifteen minutes old.
3. That message waits for the operator: a question addressed to them, a delivery awaiting acceptance, or a decision requested.

An agent stopped at a permission or question dialog is not a candidate. Patrol answers only by sending text, and those need a keypress, so leave them to the operator — on the first scan and during a takeover alike.

Judge messages, not sessions. A message judged once is never judged again: an agent that finished and went quiet costs one look, and only a new message makes it a candidate again.

### Take over

The controller scans every two minutes and starts or reuses one adopter per candidate. It never sends to a target itself, and it never closes a pane. It skips a session with an open takeover record, a paused one, a message already judged or reserved, one whose paired adopter name is still live in the agent list, and one whose only stored identity is a legacy record it cannot verify.

To launch, it reserves the message, pre-creates an empty Pi session file, splits a pane, starts `patrol-<first 8 of session id>` on that file, and confirms the live identity it will rely on: same name, `pi` kind, that pane, an `idle` or `done` state, that absolute session path, and a session file holding only a header. It records the pairing before prompting, so an adopter never has to prove who started it afterwards. Uncertain identity means no prompt: the scene stays as it is for the operator.

An adopter:

1. Confirms its own pairing from the ledger state the controller reads: the paired record for this target names your pane, session path and session id, and they are yours. A mismatch, or no pairing at all, is a stop — send nothing, close nothing.
2. Opens the takeover record, carrying your identity and the budget from your patrol prompt. That budget is the only cap that binds, and the ledger rejects any other number. Step 1 already rules out the unpaired case, so nothing here needs a fallback. An open record is what keeps a second adopter out.
3. Rebuilds the brief from the target's transcript: the assignment it was given, then the message waiting now. Read what this message needs; the whole transcript is rarely the answer.
4. Decides as [Supervise and decide](#2-supervise-and-decide) tells you to, with that brief in place of your own. §1 still binds: refine the work, never its outcomes, scope, priorities or constraints.
5. Re-reads the message before sending. If it no longer waits — the operator spoke, or the target has already progressed past that message — or you cannot confirm it still does, send nothing and close as `handed-back`. Do not re-ask, and do not answer a superseded message.
6. Checks the budget, then sends one text reply and records it as an answer before doing anything else. The check comes before the send: a cap enforced only when the answer is recorded is enforced after the target already got the reply. A reply you cannot confirm landed is not an answer, and a reply recorded after the takeover closed is not a record.
7. Stays: the same adopter handles that target's later stalls, and its next eligible message comes back to it after a hand-back. The takeover ends when the operator speaks in its session, the delivery passes one spot-check (§3), or the reply budget runs out. There is no lifetime: it ends by one of those, not by the clock.
8. Writes the takeover report and closes the record with its reason: `done`, `handed-back` or `budget`. The fourth reason, `not-waiting`, is for a message that was never waiting: it writes no report body — there is nothing to report — and adds a single `close --reason not-waiting` line to the ledger.
9. Leaves its pane and session open. Ending a takeover is not ending the adopter: the operator closes windows, and the next eligible message goes back to this same adopter through the pairing.

Only advance the request still waiting. A message you cannot place against the brief is a hand-back, not a reason to ask the target what it wants. You may dispatch or start subagents as §1 allows; they carry an ownership mark, so patrol never adopts them — name them in the report. You add no rule about announcing who sent you: identifying yourself as a delegate is your own judgement, and impersonating the operator is not.

Write the report to `<skill dir>/.cache/patrol/reports/<ts>-<session>.md`:

```markdown
# 接管报告 <session>

- 接管 <start> → <end>（<duration>）
- 结束原因：<完成 | 操作者发言 | 预算耗尽 | 异常>
- 接管的消息：<message id>「<原文首行>」
- 判定依据：<agent-team §2 的哪一条>
- 我发出的原话：「…」
- 未回答、需要你：<无 | 条目>
- 我派发了谁：<无 | 名称>
- 证据：<接管会话路径>
```

### Operator hand-back and reuse

You cannot tell from a Pi transcript who wrote a user row: a controller prompt, an operator keystroke and the adopter's own text all arrive as the same shape. So reuse is never inferred. After a takeover ends, the target stays paired to that adopter and gets no new message until the operator hands the adopter back.

The operator, after stopping any running scan and reading the adopter's pane, records the hand-back: `handback --session <id>`. It pins a digest of the adopter's whole transcript, so any later input — yours, the operator's, a resumed run — invalidates it and needs a fresh hand-back. Reuse then goes: `reserve --reuse --adopter-session <path> --adopter-id <id>` and, immediately before the prompt, `check-reuse`, which refuses if the transcript moved. One hand-back buys one takeover, and a takeover spends only its reply budget, so nothing here adopts the same target again on its own: cost per target is bounded by one budget per operator hand-back, not by elapsed time. A digest proves the bytes did not change; it cannot prove who typed them, and it cannot exclude a keystroke landing during the check. Say so rather than claiming a guarantee: this makes reuse deliberate, not unattended.

### Abnormal end

A takeover that dies, or a legacy record that outlives the lifetime stored in it, is reported and left alone. Do not close what it left running, do not write a close record, do not start a replacement: patrol cannot prove that what is left is still that adopter's, and closing the wrong one destroys the operator's work. The open record stays, so the target stays occupied until the operator clears it. An adopter that died without a report gets a stub under the same name from the controller, saying so.

Recovery is explicit and target-specific, and every step leaves panes alone. `close --session <id> --message <row id> --reason handed-back` clears an unfinished takeover whose adopter is gone. `resume --session <id>` lifts a budget or legacy-lifetime pause. `recover --session <id> --message <id>` releases a reservation whose outcome the operator has inspected; add `--not-delivered` only when they confirmed no activation arrived. `retire --session <id> --absent` is the one way out of a pairing or a legacy record: it needs the operator's assertion that the adopter really is gone, refuses while a takeover or reservation is open, and only then lets a new adopter take that target. None of them invents an identity or closes a window.

## How to manage current harness agents?

1. **Manage workers with `skill:herdr`.** Follow its runtime preflight, CLI, and safety instructions. Run `herdr agent get "$HERDR_PANE_ID"` and read `.result.agent.agent` for the caller kind, even when the task names a harness. Use an available shell pane, not the caller's pane. If none is available, split a sibling pane in the current tab without moving focus. Run `herdr agent start <name> --kind <verified-kind> --pane <shell-pane-id>`, then check that the launch receipt reports the same kind before briefing. If the caller kind cannot be verified, is unsupported, or differs from the receipt, stop dispatch and report the blocker without switching harnesses or managers. Before submitting a supervised brief or reply, record that worker's `state_change_seq` from `herdr agent get`; keep the same baseline until the new turn settles. Send briefs and ordinary replies with `herdr agent prompt` without `--wait`, then enter the shared watch. Send Enter once only if the unsent text is visibly inside the idle input box itself; an empty box beneath echoed chat or a Steering queue is not that case.
2. **Watch.** Use the exact directory of this loaded `SKILL.md` to run `scripts/herdr-watch.py` by absolute path. If the path is wrong, correct it and retry with the same baselines; a pane read is not a substitute for the watch. Example: A has a pending turn with pre-submit sequence 42; B is also supervised. Run `python3 /path/to/agent-team/scripts/herdr-watch.py A B --after A=42 --max-min 2`. List every supervised worker. Include `--after` only when you have that pending turn's actual pre-submit sequence; never pass a placeholder. Reuse recorded sequences on every rewatch. Give the shell timeout headroom above `--max-min`, and cap the window by any remaining startup allowance. A fresh idle/done signals a settled turn, not verified delivery and not the end of supervision; the wake prints `SESSION`, `LINES`, `ASSISTANT` and `USER`, which are the two messages §2 judges and the path to read further in, while the pane body appears only for a screen reason, or when the worker reports no session path or its transcript holds no completed assistant message. Judge the **wait reply**, then answer or close under §2–§3. `permission` and `status:blocked` call for UI inspection; `deadline`, `stalled`, and `gone` map to the watch-expiry, stall, and missing-session cases above.
3. **Patrol.** Run the controller from cron, not from a pane: `python3 <skill dir>/scripts/patrol-controller.py --herdr-session <name> --ledger <skill dir>/.cache/patrol/ledger.jsonl --reports <skill dir>/.cache/patrol/reports`. [docs/patrol-deployment.md](docs/patrol-deployment.md) has the `flock -n` cron line and the PATH it needs. It reads `herdr --session <name> agent list`: an orphan is an agent with no `name`; `agent_status: blocked` is the dialog case and is skipped; the waiting message is the last `message` row in `agent_session.value` when that row is an assistant message with `stopReason: "stop"`, older than `--min-idle-min`. That waiting test cannot tell a message waiting on the operator from one whose agent finished and went quiet, so the scan hands both to an adopter; the adopter re-reads before sending and closes as `not-waiting`, with no report body, when nothing was ever waiting. For each candidate it reserves the row, then `pane split --pane <target pane> --direction down --cwd <target cwd> --no-focus`, then `agent start patrol-<first 8 of session id> --kind pi --pane <new pane> -- --no-skills --session <fresh empty file> --skill <this SKILL.md>`, then `agent get` to confirm name, kind, pane, idle state and that exact session path, then the pairing record, then `agent prompt patrol-<id> "/skill:agent-team patrol <session id> --budget <the controller's --budget, 10 by default>"`. `--no-skills` with the `--skill` pin is not optional: the pin only chooses which copy loads, and discovery would still reach an installed one — an adopter running different instructions can do what these ones forbid, such as closing its own pane. To confirm a launch loaded this copy, read the adopter transcript's `location=`; the controller does not check it. Any unconfirmed step keeps the reservation and prints `launch unconfirmed …`: no close, no retry, no replacement. It never closes a pane.
   As the adopter, resolve the id through the same `agent list` by the `agent_session.value` basename, confirm your pairing in `list --json`, then open the takeover record: `python3 <skill dir>/scripts/patrol-ledger.py open --ledger <path> --session <id> --pane <target pane> --adopter-pane "$HERDR_PANE_ID" --adopter-session <your session path> --adopter-id <your session id> --budget <the budget in your patrol prompt>`. Send with `herdr agent prompt <target pane> "<reply>"`, record with `... answer --session <id> --message <message id> --text "<reply>"`, and finish with `... close --session <id> --message <message id> --reason <reason>` after writing the report. **`<message id>` is the transcript row's own `id`** (for example `71a08adf`), never the nested `message.id`, which is null in a real transcript. Call `... check --session <id>` before every send and stop on exit 5 (budget spent) or 6 (no open takeover); 7 is only possible on a legacy record whose stored lifetime is spent. `list --json` prints the state the controller reads; 4 means the session already has an open takeover, or is paused, reserved or unproven. Leave your pane and session open: the operator closes windows, and `handback`/`reserve --reuse`/`check-reuse` are how this same adopter gets the target's next eligible message. Write the ledger only through this script: a row added by hand is not a record, and the controller reads it all the same.
