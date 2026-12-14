# 用 harness 的所有权标记判定孤立

一个 agent 上没有任何巡逻控制器留下的**所有权标记**，它就是 **orphan**。当前 harness 把这个标记做成 pane 的 `name`：`herdr agent start <name>` 强制要求命名，操作者手动敲 `pi` 起的不带名字，所以"有名字"恰好等于"已被某个巡逻控制器认领"——零成本、已经在手的所有权信号。调研里唯一被命名过的同类概念是 systemd scope 的 `Controller=` 属性（"the unit names the bus name allowed to veto shutdown"），语义相同：不是对目标的一份声明，而是巡逻控制器已经持有的句柄。

结论用与 harness 无关的词表述（所有权标记），具体字段名只出现在需求基线的 harness 映射里，见 [ADR 0006](0006-patrol-policy-stays-harness-neutral.md)。

**Considered Options**: 扫描全部 agent，靠"静默 + wait reply"自然过滤掉已被 `agent-team` 监督的会话——风险是两个巡逻者同时管一个 agent，正是 `Controller=` 要避免的；在 pane 或目录里放显式标记——需要新约定，且与"动态发现"重复。代价是给 pane 改名就会退出巡逻，这反而是个好用的开关。
