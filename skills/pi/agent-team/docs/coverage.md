# 需求 → 载体

`evals/check-coverage.py` 校验本文件：`docs/acceptance.md` 里的每个条目编号（S/P/E）、每个小节、每个 ADR 都要有一行；每个 `carrier:` 都要能在 `evals/*.py` 或 `evals/evals.json` 里解析到；没有载体的条目必须写 `gap:` 并说明原因。新增需求却忘了补载体时，这个检查会失败。

`carrier:` 取该用例的**名字**（`check-watch.py`、`check-patrol.py`、`test-patrol-*.py` 里的用例名）或 `eval <id>`。真机轨迹在交付工作区，本文件只登记确定性载体。

## 监督（acceptance.md S1–S6）

| 编号 | 载体 | 判定 |
|---|---|---|
| S1 | carrier: a question arrives as done; carrier: a stale busy note wakes the caller; carrier: eval 2 | 覆盖 |
| S2 | carrier: a settled turn reports the two messages, not the pane; carrier: an envelope is never reported as the operator message; carrier: an unfinished assistant turn is skipped for the completed one; carrier: eval 3; gap: 真机侧由工作区 `live-watch-results.md` 记录（2026-12-10，隔离命名会话，8/8） | 覆盖 |
| S3 | carrier: an agent at a dialog is not adopted; carrier: a scan reads only the list, the snapshot and the transcript; carrier: eval 24; gap: eval 24 两臂都过，只作防回归；两条消息的窗口会藏住落在两次唤醒之间的操作者发言 两条消息的窗口会藏住落在两次唤醒之间的操作者发言，真机 2026-12-10 漏判一次（工作区 `live-delegation-results.md` 第二轮），已要求发送前自查新增 user 行；检查与发送之间仍有窗口 | 部分 |
| S4 | carrier: eval 20; carrier: eval 23; carrier: eval 25; carrier: eval 26; gap: 四个 replay 用例的提示都预设「已经检查过一次」，只钉报告形状、不钉检查的独立性；真机 2026-12-10 的收尾报告漏过 `Spot-check:` 行（工作区 `live-delegation-results.md`）；2026-12-11 两次真机双工程师委派仍复述表格，加入禁止表格后第三次不再复述（工作区 `closing-report/live/live-evidence.md`） | 部分 |
| S5 | carrier: an abnormal takeover closes no pane; carrier: test_failed_adoption_leaves_panes_for_the_operator | 覆盖 |
| S6 | carrier: eval 27; gap: 两臂都过（2026-12-11，`custom/deepseek-v4.1-flash:high`，replay 判定 + fake-herdr 真跑各一轮），只作防回归：新句把「结束回合」从推断变成明文禁止，旧文在新鲜上下文里靠 §3 推断也能得出同一结论；长上下文下的失守未测 | 部分 |

## 巡逻（acceptance.md P1–P7）

| 编号 | 载体 | 判定 |
|---|---|---|
| P1 | carrier: a second takeover on the same session is refused; carrier: test_explicit_handback_reuses_same_verified_adopter; carrier: test_retire_refuses_while_a_takeover_or_reservation_is_open | 覆盖 |
| P2 | carrier: a message whose launch is unconfirmed is not launched again; carrier: a message whose delivery stays unproven is not launched again; carrier: test_recovery_after_confirmed_no_delivery_allows_same_row_retry | 覆盖 |
| P3 | carrier: test_changed_adopter_transcript_requires_new_handback_before_reuse; carrier: test_budget_exhaustion_requires_explicit_operator_resume; carrier: eval 17 | 覆盖 |
| P4 | carrier: a failed start keeps the pane and the message for the operator; carrier: a failed prompt keeps the pane and the message and is not retried; carrier: a failed adoption does not stop the next candidate; carrier: eval 4 | 覆盖 |
| P5 | carrier: a reply past the budget is refused; carrier: check allows a reply under budget and refuses one past it; carrier: test_new_open_has_no_lifetime_cap; carrier: test_budget_close_cannot_be_bypassed_by_direct_open | 覆盖 |
| P6 | carrier: eval 22; carrier: a not-waiting takeover sends nothing, writes no report, and ends the record; carrier: the stub report is written once; carrier: an adopter that died is reported, not replaced | 覆盖 |
| P7 | carrier: close refuses an empty message id and keeps the takeover open; carrier: a message without a row-level id is not adopted; carrier: a pass with no candidates exits 0 and calls nothing but the list | 覆盖 |

## 真实多轮场景（acceptance.md E1–E2）

| 编号 | 载体 | 判定 |
|---|---|---|
| E1 | gap: 2026-12-11 真机经已安装入口跑双工程师委派，两位工程师各提一问、监督者各自作答、交付后收尾为一个四行块（无表格、含 `Spot-check`），见工作区 `closing-report/live/e1-installed-*.json`；块前仍多出一句引言。仍缺「靠前事实被复用」与「操作者接管区别」 | 部分 |
| E2 | gap: 真机轨迹在工作区 `real-scenario-results.md`（2026-12-10，隔离命名会话）；夹具侧由 P1–P7 覆盖 | 覆盖（真机在交付工作区） |

## 验收证据（acceptance.md 小节）

| 条目 | 载体 | 判定 |
|---|---|---|
| 验收证据 | carrier: six racing takeovers yield exactly one winner; carrier: test_unwritable_ledger_prevents_creating_adopters; carrier: test_explicit_recovery_after_unconfirmed_reservation; carrier: a scan reads only the list, the snapshot and the transcript; gap: 指令变更走 skill-gate 属流程，记录在交付工作区 `gate-record.md` | 覆盖 |
| 覆盖并发扫描 | carrier: six racing takeovers yield exactly one winner; carrier: test_overlapping_scans_of_different_rows_create_one_adopter | 覆盖 |
| 覆盖不可写台账 | carrier: test_unwritable_ledger_prevents_creating_adopters; carrier: a launch record that cannot be written starts no adopter | 覆盖 |
| 覆盖错误与不明回执 | carrier: a failed start keeps the pane and the message for the operator; carrier: an unreadable transcript is skipped and the next candidate is adopted | 覆盖 |
| 覆盖不同作者的介入 | carrier: test_binding_rejects_missing_identity_fields; carrier: test_mismatched_live_identity_stays_unconfirmed_without_prompt | 覆盖 |
| 覆盖预算耗尽后发送侧无新 prompt | carrier: a reply past the budget is refused; carrier: test_budget_close_cannot_be_bypassed_by_direct_open | 覆盖 |
| 新消息正向对照 | carrier: a new message after a legacy takeover is held, not given to a new adopter; carrier: test_explicit_handback_reuses_same_verified_adopter | 覆盖 |
| 人工恢复 | carrier: test_explicit_recovery_after_unconfirmed_reservation; carrier: test_retire_needs_the_operator_assertion | 覆盖 |
| `close --message` 拒绝空值 | carrier: close refuses an empty message id and keeps the takeover open | 覆盖 |
| 无候选不触发模型 | carrier: a pass with no candidates exits 0 and calls nothing but the list; carrier: the controller carries no triage model | 覆盖 |

## ADR

| 决定 | 载体 | 判定 |
|---|---|---|
| 0001-adopter-lives-per-target.md | carrier: test_explicit_handback_reuses_same_verified_adopter; carrier: an abnormal takeover closes no pane | 覆盖 |
| 0002-trigger-ignores-human-presence.md | carrier: an agent whose last message is the operator's is not adopted; carrier: a scan reads only the list, the snapshot and the transcript | 覆盖 |
| 0003-orphan-means-unnamed.md | carrier: an orphan waiting on the operator is adopted; carrier: an agent with an ownership mark is not adopted | 覆盖 |
| 0004-no-llm-triage.md | carrier: the controller carries no triage model; carrier: a pass with no candidates exits 0 and calls nothing but the list | 覆盖 |
| 0006-patrol-policy-stays-harness-neutral.md | carrier: a scan reads only the list, the snapshot and the transcript; gap: 文本分层由 `check-coverage.py` 的策略区检查钉住 | 覆盖 |
| 0007-keep-safeguards-in-prose.md | gap: 设计约束，判断标准是正文可读性，无确定性载体 | 流程 |
| 0008-supervision-ends-only-at-a-real-ending.md | carrier: eval 2; carrier: a question arrives as done | 覆盖 |
| 0009-wait-reply-reads-two-messages.md | carrier: a settled turn reports the two messages, not the pane; carrier: a session holding only its header falls back to the pane; carrier: no pane body on a settled turn | 覆盖 |
| 0010-a-deadline-wake-is-not-an-ending.md | carrier: eval 27 | 覆盖 |

## 需求文档里的其余条目

| 条目 | 载体 | 判定 |
|---|---|---|
| 候选条件：孤立 + 静默达 N + assistant `stop` | carrier: a message younger than the window is not adopted; carrier: an agent mid-turn is not adopted; carrier: the default window is fifteen minutes | 覆盖 |
| 判定单位是消息，不是会话 | carrier: a message already judged is not adopted | 覆盖 |
| 巡逻者可派发 subagent，报告列名 | carrier: the stub report carries every required field | 覆盖 |
| 报告写全字段 | carrier: the stub report carries every required field | 覆盖 |
| 台账并发用 `flock` 追加 | carrier: a writer blocks on the ledger lock until the holder releases it; carrier: six racing takeovers yield exactly one winner | 覆盖 |
| `.cache/` 不进公开仓库 | gap: 由仓库 `.gitignore` 与发布脚本保证，不在本 skill 的测试范围 | 流程 |
