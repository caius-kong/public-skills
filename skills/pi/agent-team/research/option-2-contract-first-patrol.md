# 备选 2：contract-first patrol（前置契约，只执行不裁决）

状态：已被 `../docs/patrol-requirements.md` 的接管模型取代（曾实现于 `ec8595f8`，差距见该文档 §9）。保留作为备选记录。证据见同目录 `bot-landscape.md`、`ondemand-subagents-and-economics.md`。

## 由来

产品调研的核心发现：**没有一个产品让 agent 代替人回复 mid-flight 的提问。** 已上线的只有两种形态：

- **typed 队列等人**：Devin 的 Needs you（Decision / Review PR / Merge PR / Permission request / Report，可 snooze、dismiss）、Claude Projects 的 Waiting on you、Codex 的 Activity、Jules 的 8 态枚举、Factory 的 Mission Control、Antigravity 的 Subagents 面板。
- **前置一次决策，然后闭嘴**：Antigravity `/teamwork`——"把每个项目分成两个明确阶段"，阶段一是 scoping interview，产出可审阅的 prompt 工件，批准一次；阶段二"自主执行，不需要逐步提示"。Jules 的 plan approval 同理，且**计划超时会自动批准**（"there is no need to babysit"）。

唯一敢替人动手的三处，都有硬护栏：Claude Code PR Steward（模糊即问、设计级只回复不推代码、永不 approve/merge、回复标注来自 Claude Code）、Devin "Pull requests as you"（"A grant never exceeds the giver"）、Cursor 的 PR Routing & Approval（只批 low-risk）。

## 方案

patrol 不做决定，只执行一份在派发时写死的决策契约。判断力留在契约里（人写的），patrol 只做检索与匹配。

1. **写契约**：派发时（或接管时）在会话目录写 `contract.md`——可自动答的问题类别、每类的默认取值与依据、必须回人的类别、介入预算。
2. **匹配**：问题命中契约 → 按条款答，回复里引用条款编号；未命中 → typed hold，不猜。
3. **补丁**：hold 项累积后反过来成为契约的候选修订。

## 与备选 1 的关系

| | 备选 1（presence-gated patrol） | 备选 2（contract-first patrol） |
|---|---|---|
| patrol 的角色 | L4 approver，做判断 | 执行器，只匹配 |
| 抢答风险 | 靠 presence + fencing 压制 | 结构性消失（不裁决就无从越权） |
| 前置成本 | 低（直接接管） | 高（要写契约） |
| 退化形态 | 越权回复 | hold 过多，退回人工 |
| 可审计性 | 靠台账 | 每条回复可追到契约条款 |

二者可叠加：契约覆盖不到的问题仍需要 presence 门控下的裁决。但**先做 2 再做 1**——契约把需要裁决的面积压到最小。

## 三条来自真实事故的硬约束

1. **去重与闸门必须是代码，不能是 skill 散文。** oh-my-pi #3520：一个 advisor agent 发了 309 条建议、92 条唯一，其中 `Stop.` 出现 114 次。维护者原话："规则是纸，没人执行它。"修复方式是在消息写入边界加守卫（按周期限流、会话内归一化文本去重、内容无关短语过滤）。
2. **审批闸门会放大而不是收敛负载。** openclaw #52850：`ask: always` 下模型立即重试，每次生成新的审批 id，一条 `uname -a` 弹出 5–10 个重复审批。幂等键必须在写入口强制，不能靠调用方自觉。
3. **验收不能接受 agent 自述。** worca-cc #103：planner 自己写 `approved: true` 就通过了 reviewer，同样 3 个 critical 问题跨轮重复出现，浪费约 3 倍 token。

## 经济性约束

- Anthropic 自述：多 agent 约 15× chat token，单 agent 约 4×；token 用量单独解释 80% 的 BrowseComp 方差——"更多 agent"很大程度是"更多 token"的代理。
- Anthropic 自己给的负面条件：编码任务真正可并行的部分少于研究任务，且"LLM agent 目前并不擅长实时协调与委派"。
- Claude Code 的 subagent 深度上限是 3 层；Gemini CLI 直接禁止"subagent 调用 subagent"。patrol 之下不得再挂 patrol，必须是结构性限制。

## 人这一侧的实测数据

- Parnin & Rugaber（1 万条 IDE 会话）：程序员被打断后需 **10–15 分钟**才重新开始编辑；只有 10% 的情况能在 1 分钟内恢复。
- Anthropic 自家遥测：用户接受 **93%** 的权限提示；auto-approve 使用率从新用户 20% 的会话升到 750 会话后的 40% 以上。其结论是"要求人批准每一个动作只会制造摩擦，未必带来安全收益"。
- 但"审批疲劳导致警惕性下降"**至今没有任何公开测量**（Feng et al. 只把它列为开放问题）。

## 未决

1. 契约的粒度：按问题类别（技术选型 / 命名 / 测试策略 / 依赖引入）还是按仓库路径。
2. typed hold 的承载面：台账文件、独立面板，还是复用 herdr 的通知。
3. 是否给契约加"超时自动取默认值"（Jules 的做法）。风险：这正是提前宣布完成的入口。
