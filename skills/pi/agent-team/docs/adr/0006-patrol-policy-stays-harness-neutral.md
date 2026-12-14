# 巡逻策略与 harness 操作细节分层

`agent-team` 已经这样做过：正文的 §1 派发、§2 监督与决策、§3 验收与报告不出现任何具体 CLI 或状态字段，全部 harness 操作集中在一节 "How to manage current harness agents?"。理由写在那一节的存在本身——当前 harness 只是当下的选择，换工具时只改那一节。

巡逻遵守同一约定：策略节（触发、职责边界、生命周期、硬约束）用与 harness 无关的词写，当前 harness 的表示集中在映射表与可执行步骤里。边界写清楚：叙述段落可以点名它必须反应的可观察事实（例如「仍在 agent 列表里的巡逻者」），但不能出现调用形状：反引号里的命令（`` `agent start` ``、`` `agent prompt` ``、`` `pane split` ``、`` `send-keys` ``）或 `herdr …` 调用；调用只出现在步骤或映射表。`evals/check-coverage.py` 对策略区做这条检查。

被取代的 `## 4. Patrol`（`ec8595f8`）违反过这条：它把 `herdr agent list`、`herdr agent prompt`、`patrol-claim.py` 直接写进正文，于是"什么时候该接管"和"怎么调用这个工具"混在同一段里，换 harness 等于重写整节。

**Considered Options**: 继续把 harness 命令写在策略里（换工具即重写，且两处规则会各自漂移）；把所有细节抽象到不可执行（"发送一条消息"这种句子无法指导执行）；分层并在映射表里落到具体命令（采用）。
