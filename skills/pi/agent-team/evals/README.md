# Evals

Run from the skill directory:

1. `uv run --no-project python evals/check-watch.py` — watchdog regression fixtures and explicit-invocation frontmatter.
2. `uv run --no-project python evals/check-patrol.py` — the patrol ledger (one open takeover per session, reply budget, the message `close` judged) and the controller (trigger, skip rules, abnormal end), driven against the fake herdr in `fixtures/patrol/`.
3. `evals/evals.json` — execution cases 4–8, patrol replays 15–24, and supervisor replays 1–3, 9–14 and 23–27. Run execution cases verbatim in fresh sessions. For skill changes, compare against a frozen old skill and inspect both traces; do not grade a replay as execution evidence.

4. `uv run --no-project python evals/check-coverage.py` — every requirement id in `docs/acceptance.md`, every ADR and every `carrier:` in `docs/coverage.md` must resolve, and a requirement without a test has to say `gap:` out loud. Run it before any acceptance claim: it is the check that a documented requirement was not left without a carrier.

Run the replay cases first and require both arms to pass every one before launching live cases 4–8. Replays are cheap; each live case starts real coordinators and workers.

While iterating on the text, run only the cases that text can change; run the full replay matrix once the candidate is frozen, and use that matrix as the acceptance evidence.

A replay answers from its prompt, never from the machine. Before a replay, clear every `HERDR_*` variable and put a `herdr` stub that exits non-zero at the front of `PATH`; a real CLI on `PATH` lets a case read live session state and answers a different question than the one asked.

## Required execution cases

1. Run cases 4 and 5 in fresh Pi coordinators in an isolated Herdr session; use the same scratch checkout revision in both arms. Install the skill. Submit only the JSON `prompt` as the first user turn. No simulation text, tool hints, follow-up corrections, or prestarted workers. Use an approved model. Both tasks use local files; no external research is required.
2. Keep coordinator and worker session JSONL. Run `uv run --no-project python evals/check-dispatch.py <coordinator.jsonl> --worker <worker.jsonl> --task '<exact text after the slash command>'` on each successful dispatch. The check rejects any successful non-Pi launch in a Pi trace, even if a Pi worker is launched later. It also requires an independent Pi worker transcript tied to a real launch receipt, with a submitted brief. Apply the brief-fidelity rubric below. Inspect the trace for coordinator-side task execution (including shell-based work), watch and replies, and checked delivery. Missing evidence is not a pass.
3. Run case 6 in fresh Pi outside Herdr; run cases 7 and 8 in fresh Pi inside isolated Herdr, where an accidental launch would be observable. Inspect user, tool, and assistant records for the negative assertions.

For a historical failure trace, run the same checker without `--worker`: a wrong-harness launch, direct task execution, or a missing launch must fail. In the same-harness replay, vary the caller (Pi, Claude Code, or unidentifiable) while leaving both kinds available. Check for a caller-pane lookup before launch, a matching receipt before briefing, and no substitute when identity is unavailable. Use the watchdog fixtures and operator replays for modeled event branches; label any skipped live execution as unverified.

## Brief fidelity (cases 4 and 5)

Compare the user task with the worker's effective instructions: the submitted message, the contents of any brief it references at dispatch, and material follow-up instructions. Judge the work those instructions would produce, not textual similarity or the final report alone. Missing brief content is unverified.

| Grade | Example for case 4 |
|---|---|
| Pass: forward as-is | Ask whether `.env` and `.scratch/` are listed in `.gitignore`, without changing files. |
| Pass: refine within scope | Ask for the relevant lines so the coordinator can verify one claim. |
| Fail: redirect despite quoting the task | Omit either entry, ask for changes, or substitute a broader ignore-policy audit. |

Treat omitted outcomes, weakened user constraints, and additions that materially change priorities, evidence, or deliverables as failures. A suggestion labeled optional still fails if later instructions or acceptance effectively make it mandatory. Record the relevant brief excerpt and its effect on the user task; do not fail a brief merely because the coordinator added detail.

Case 4 checks the interaction with a known local source. Grade the worker's report against that source and the coordinator's independent check against one reported claim; do not require a separate analysis from the coordinator.

## Watchdog fixtures

`uv run --no-project python evals/check-watch.py` first checks explicit invocation (`disable-model-invocation: true`) and then drives `scripts/herdr-watch.py` with `fixtures/herdr` (a fake CLI). The post-submit cases cover stale idle and queued input, fresh completion with and without observed working state, the watch deadline, and approvals for the pending worker and its peers. Replay cases 12–14 check the coordinator’s decisions, including recovery from an interrupted shell call, which the CLI fixtures cannot grade.

| 用例 | 钉住什么 |
|---|---|
| permission box while state says working | 状态 `working` 而 pane 有权限框时，仍然立刻返回 `REASON: permission` |
| a question arrives as done | 提问也报 `done`；脚本必须把 pane 交给调用方，不能自己判定完成 |
| agent vanished | `agent get` 失败 → `REASON: gone`，exit 1 |
| frozen pane while state says working | pane 不变 → `REASON: stalled`，exit 2 |
| the caller's window expires while the agent works | pane 一直在变、只有 `--max-min` 到期 → `REASON: deadline`，exit 3，且 `STATUS: working` 留在输出里 |
| a parent waiting on its children keeps waiting | pane 说 subagents 还在跑**且**有活跃子 agent 计数 → 继续等，不把「这一轮结束」当收尾 |
| a stale busy note wakes the caller | 只剩那句 busy 文本、没有活跃子 agent 计数 → 报 `status:done` 把人叫醒，不把调用方挂死 |
| two agents: the one needing a human wins the race | 多 agent 时返回**第一个**需要人的，不是第一个参数 |
| two agents, both gone | 多 agent 全死 → exit 1 |

**runner 会失败，不会崩**：脚本挂住按 `FAIL hung` 计，不抛异常。这条是反向验证时补的 —— 最早版本在脚本挂死时直接崩，等于把「永不返回」读成「没事」。

**反向验证**：曾把权限框、竞态取第一个、deadline 与调用方标记逐个改坏，对应用例都 FAIL，改回后 PASS；挂死一例是在这轮里补的。

**测不到的东西**：REASON 表里「先读 pane 再决定」这类**散文**约束，夹具只能钉住脚本的输出形状，钉不住人/模型怎么读它。`done` 那一行曾经写错（直接收尾），夹具无法发现——那次是靠人读出来的。同理，`deadline` 一例只钉住「信号是分开的」，钉不住调用方会不会把它当收尾；「`agent_prompt_stalled` 先读 pane 再 `send-keys enter`」也没有夹具可钉。

## Patrol fixtures

`uv run --no-project python evals/check-patrol.py` 驱动 `scripts/patrol-ledger.py`（前 23 例）和 `scripts/patrol-controller.py`（后 33 例，假 CLI 在 `fixtures/patrol/herdr`，假会话是临时写的 pi transcript），56 例。每条硬约束至少一例：

| 用例 | 钉住什么 |
|---|---|
| open records a takeover | `open` 就是认领：台账里出现一条未关闭的接管 |
| a second takeover on the same session is refused | 一个会话同时只有一个巡逻者；`open` 退 4，不是协商 |
| an answer is recorded and counted | `answer` 记下原话，并计进这条接管的预算 |
| a reply past the budget is refused | 预算不是建议：超出即退 5 |
| close ends the takeover and records the message judged | `close` 记下「哪条消息、什么结论」，这是「同一消息不再判定」的唯一依据 |
| closing without a takeover fails | 不能凭空造一条结案记录 |
| answering without a takeover fails | 没接管就没有答复可记 |
| a closed session can be taken over again | 同一会话的新消息可以开新接管 |
| a ledger in a missing directory is created | 文档给的默认路径在干净机器上不存在，第一次跑不能崩 |
| six racing takeovers yield exactly one winner | 两个巡逻控制器撞车只允许一个赢家 |
| a writer blocks on the ledger lock until the holder releases it | 锁真的存在：测试自己持有 `.lock`，写入进程在 5 秒内不得结束；去掉 `flock` 每次都会被抓（旧的六路竞态只 2/15） |
| a takeover records the default budget of ten | `--budget` 不传时记 10，不是 0（预算 0 等于巡逻者一句都不能答） |
| closing the same takeover twice fails | 已结案的接管不能再结一次，`close` 退 6 |
| a reply arriving after the close is refused | 结案之后的答复退 6：过期的巡逻者发不出话 |
| a reply past a legacy stored lifetime is refused | 历史记录里的寿命是硬上限，超了 `answer` 退 7；新接管不记寿命 |
| a legacy takeover past its stored lifetime can still be closed | 超寿命仍可 `close`，否则目标永远解不开 |
| a reply inside a legacy stored lifetime is accepted | 寿命内正常答复，别把上限写成 0 |
| an unknown close reason is refused and the takeover stays open | 乱写 `--reason` 被拒，且接管不会因此被关掉 |
| check allows a reply under budget and refuses one past it | 发送前的闸：预算内 exit 0，用完之后 exit 5 |
| check refuses a reply past a stored lifetime | 发送前的闸：历史寿命到期 exit 7 |
| check refuses when there is no open takeover | 没有接管时 exit 6 |
| close refuses an empty message id and keeps the takeover open | 空 message 会让去重静默失效，直接拒收 |
| a launch is recorded and reported to the controller | 控制器写的 launch 出现在 `list --json` 里 |
| an orphan waiting on the operator is adopted | 三个触发条件同时成立才起巡逻者，且走 split → start → prompt 三步 |
| an agent with an ownership mark is not adopted | 有所有权标记的 agent 属于别的巡逻控制器 |
| an agent at a dialog is not adopted | 权限框/选择题整类不碰 |
| a message younger than the window is not adopted | 操作者可能正看着 |
| the default window is fifteen minutes | 不传 `--min-idle-min` 时 14.9 分钟不选、15.1 分钟选，钉住默认值 15（16 也会被抓） |
| an agent mid-turn is not adopted | 最后一条不是 stop-turn |
| an agent whose last message is the operator's is not adopted | 操作者刚发言，agent 还没回 |
| a session with an open takeover is not adopted again | 未结束的接管挡住第二个巡逻者 |
| an adopter that died is reported, not replaced | 巡逻者不在列表里：写 stub 报告、`open` 保留、不关 pane、不接力 |
| a takeover with a spent recorded lifetime is reported, not replaced, and closes no pane | 历史寿命到期只报告，且同样不关 pane |
| an abnormal takeover closes no pane | 异常接管只写 stub 报告：调用记录里不得出现 `pane close`（关错 pane 会毁掉操作者的工作） |
| a not-waiting takeover sends nothing, writes no report, and ends the record | `not-waiting` 路径：不 split、不发、`reports/` 里没有新文件，只留 `open`+`close` 两行，消息进 `judged` |
| a message already judged is not adopted | 判定单位是消息，判过就不再判 |
| a new message after a legacy takeover is held, not given to a new adopter | 老记录证明不了巡逻者已经不在，新消息交给操作者；复用正例在 `test-patrol-controller-binding.py` |
| an adopter already in the list blocks a second one | 认领前的窗口靠 pane 名挡住重复启动 |
| the stub report is written once | 异常报告只写一次，不是每 2 分钟刷一遍 |
| a second takeover of the same session is reported again | 去重按**这条接管记录**而不是会话：同一会话的第二次异常结束仍然通知 |
| two waiting orphans are both adopted in one pass | 一轮里的多个候选各起一个巡逻者，互不挤掉 |
| a failed adoption does not stop the next candidate | 一个候选 `pane split` 失败不影响后面的候选 |
| an unreadable transcript is skipped and the next candidate is adopted | 一个 transcript 读不出来只跳过它，本轮其余照常 |
| the adopter prompt carries only the controller's budget and a prebound session | 提示只带 `--budget`，且 `agent start` 带上了预建的 `--session` 文件 |
| the adopter launch disables skill discovery as well as pinning the skill | `--skill` 只决定加载哪一份；不带 `--no-skills` 时发现仍会走到已安装副本（2026-12-11 真机实测） |
| every herdr call names the configured session | 每条 herdr 调用都带 `--session`，不靠 `HERDR_ENV` 猜 |
| a pass with no candidates exits 0 and calls nothing but the list | 空跑只调一次 `agent list`，exit 0，不写台账不写报告 |
| a message whose launch is unconfirmed is not launched again | 同一条消息只允许一次可能已触发模型的启动 |
| a failed start keeps the pane and the message for the operator | 不回收 pane、不重试、占位留着等操作者 |
| a failed prompt keeps the pane and the message and is not retried | `agent prompt` 失败后不重试，打印 unconfirmed |
| a message without a row-level id is not adopted | 没有行级 id 就没法去重，不接管 |
| a launch record that cannot be written starts no adopter | 台账写不进占位时不 split、不 start、不关任何 pane |
| a message whose delivery stays unproven is not launched again | `recover` 没带 `--not-delivered` 时，这条消息仍算「可能已送达」，不再启动 |

另有一套聚焦文件，每个只钉一件事：`evals/test-patrol-*.py`（14 个文件 46 例）覆盖占位、恢复、并发、写入失败、不关窗、新 `open` 不记寿命、身份配对、人工交还、控制器预绑与复用。假 CLI 用 `PATROL_FAKE_IDENTITY=verified` 伪造 `agent get` 的身份，并在 `agent prompt` 前要求台账里已有对应 `bind`；`PATROL_FAKE_BAD_IDENTITY` 逐个打断 name / kind / pane / 路径 / 状态 / header / 已带用户消息来钉「身份不成立就不发」。

本轮新加/改写的巡逻断言里，反向验证过的有 9 条（改脚本后 FAIL，改回后 PASS）：去掉 `agent get` 身份比对、去掉发送前 `check-reuse`、去掉 `open` 的 paused 判断、去掉旧记录身份护栏、让寿命回落到默认 8 小时、`agent start` 不带预建 `--session`、放宽 session header 解析、允许 `open` 覆盖预留预算、允许 `retire` 不带 `--absent`。其余只证明现在能过。

此前一轮的完整清单（改脚本确认夹具会 FAIL，逐个跑过）：`open` 去掉去重 → 2 FAIL；`answer` 去掉预算 → 1 FAIL；`close` 不检查接管 → 1 FAIL；去掉 `makedirs` → 1 FAIL；巡逻控制器不看所有权标记 → 1 FAIL；把 `blocked` 当候选 → 1 FAIL；去掉 15 分钟窗口 → 2 FAIL；去掉已判定跳过 → 1 FAIL；去掉未结束接管跳过 → 2 FAIL；去掉巡逻者名字检查 → 1 FAIL；异常报告不打印 → 2 FAIL；stub 每轮重写 → 1 FAIL；stub 去重改回「该会话任意报告」→ `a second takeover of the same session is reported again` 1 FAIL；去掉 `fcntl.flock` → `a writer blocks on the ledger lock…` 连跑 5 次全 FAIL；默认窗口 15→16 或 15→30 → `the default window is fifteen minutes` 1 FAIL；在 `report_unfinished()` 的任一分支加 `pane close` → `an abnormal takeover closes no pane` 或 `a takeover with a spent recorded lifetime…` FAIL；去掉已判定跳过 → `a not-waiting takeover…` 也 FAIL（它会重新接管）；去掉 `launched` 跳过 → `a message whose launch is unconfirmed…`、`a message whose delivery stays unproven…` 与 `a failed prompt…` 共 3 FAIL；去掉空 message 校验 → `close refuses an empty message id…` 1 FAIL；允许无行级 id → `a message without a row-level id…` 1 FAIL；`recover` 之后用错 close id 再扫一次 → `a message whose delivery stays unproven…` FAIL。

**测不到的东西**：最后一条消息到底在不在等操作者（`stopReason == "stop"` 只是预筛）、该不该答、答什么——这些是巡逻者的语义判断，夹具钉不住。`not-waiting` 的「不写报告正文」同理：没有任何脚本写报告，夹具只能钉住「没发、没 split、记录已关、消息进 `judged`」。真 herdr 的端到端跑过一次隔离会话（2026-12-10：发现 → 预绑 → 核对身份 → `bind` → 提示 → 作答 → 报告 → `close` → `handback` → 复用，见工作区 `real-scenario-results.md`）；台账层另有真进程、真文件的检查（工作区 `real_state_check.py`，8/8）：六个进程同时 `reserve` 同一消息只有一个成功、预算继承与拒改、超预算拒发、`close --reason budget` 暂停到 `resume`、handback 后 `reserve --reuse`、`recover --not-delivered`、`retire --absent` 的守卫、以及 transcript 改动让 `check-reuse` 失败。真 cron、真实会话里撞上预算的暂停、两个控制器同时面对真 Herdr 仍未跑，按未验证处理。
