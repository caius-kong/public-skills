# 备选 1：presence-gated patrol（presence 门控的巡逻者）

状态：备选，未采用。presence 门控被 `../docs/adr/0002-trigger-ignores-human-presence.md` 否决。证据基础见同目录 `patrol-landscape.md`。

## 要解决的问题

日常任务已委托给多个 pi agent，瓶颈是本人：没有精力逐个审查 agent 并回复。需要一层代理，代表本人推进 agent 直到任务完成。

## 职责边界

patrol 的自主等级定为 **L4（approver）**，不是 L5（observer）。

- L4：只在失败、高风险、或需要批准时找人，且"找人的触发条件"可配置（Feng/McDonald/Zhang 2025）。
- L5 被排除：其自身结论是"风险在多数情况下大于收益"，仅在沙箱内成立。
- patrol 的动作叫 **claim（接管）**，不叫 ack。Opsgenie 明确拒绝 auto-acknowledge 并声明这是设计如此：ack 表示"人看见了"，是人的证词，机器代签会污染所有下游指标。

**patrol 的回复是 delegate 回复，永不等价于本人的回复**（GitHub Copilot：你批准 Copilot 的 PR 不计入必需批准数）。据此，patrol 的 spot-check 只作停止条件，不作交付批准。

## 五段架构

1. **Watcher（level-triggered）**：每 20s 读 `herdr agent list` 的当前值，判定最后一条 assistant 消息是提问还是权限框。不依赖状态增量——Kubernetes controller 文档的 "level driven, not edge driven"。
2. **Gate**：三条全过才放行——全系统输入空闲 ≥15 分钟；pane 非 `focused`；台账中无该条消息的 claim。
3. **Dispatcher**：同一 pane 同时只允许一个 worker（Kubernetes workqueue 的 "no two goroutines work on the same item"）；并发上限 3。
4. **Worker（fresh context）**：读台账 + 该会话 jsonl 重建 brief → 决策 → 提交前重读 `state_change_seq`（CAS，变了即放弃）→ `herdr agent prompt <pane_id>` → 写台账。幂等键 `(pane_id, assistant 消息 id)`，重试永不重复投递。
5. **Ledger（append-only）**：记录事件、claim、决策依据、介入次数、fencing 值。这是重启安全的唯一依靠；依据 Anthropic 的结论，compaction 不足以跨会话传递意图，必须靠外部工件。

## 策略表（按动作类别，非单一总开关）

| 动作 | 处置 |
|---|---|
| 技术问题、可逆、有仓库惯例可依 | 自动答 |
| 权限框 | 独立裁决；不越过 deny/ask 规则，越界即 decline（形状参照 Codex Auto-review） |
| 范围 / 验收 / 预算 / 对外动作 | typed hold（参照 Devin "Needs you" 的条目类型，不用聊天消息） |
| 交付 | 一条 literal spot-check，仅作停止条件 |

## 介入预算

沿用 Erlang max restart intensity：每 `(pane, 任务)` 最多 5 次介入，超出转 typed hold 交还本人。嵌套预算会相乘（Erlang 文档明示），故 patrol 之下不再挂 patrol。

## 已知风险

- **提前宣布完成**：长任务里"后来的 agent 看一眼觉得进展不错就宣布干完"是 Anthropic 实测的失败模式。spot-check 必须取独立证据。
- **presence 判定误判**：离开但未锁屏、或长时间读文档时，会被判为离场。
- **无业界先例**：没有任何 coding-agent 产品按人在不在场来开关自动化。presence gate 是本方案自造的部分，只有 macOS `CGEventSource.secondsSinceLastEventType` 这一条实现路径。

## 未决

1. 15 分钟是"离开键盘"阈值还是"单 agent 静默"阈值（本方案取前者）。
2. v1 形态：pi 会话 + subagent worker（4–6 小时，关终端即停）vs pi extension 常驻（再 1–2 天）。
3. 是否在 v1 即引入 typed hold 队列，或先只写进台账。
