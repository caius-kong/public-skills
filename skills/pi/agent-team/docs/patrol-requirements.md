# Patrol 需求基线（MVP）

状态：已实施。验收清单见 [acceptance.md](acceptance.md)，术语见 [GLOSSARY.md](../GLOSSARY.md)。

## 1. 问题

日常工作已全部委托给 agents，瓶颈是操作者本人：没精力逐个看 agent、逐个回复。agent 一旦停在"等你决定"，进度就死在那里，直到操作者碰巧回到那个 pane。

## 2. 目标与非目标

**目标**：发现并接管操作者手动启动的、正在静默等待的 agent，用 `agent-team` 对 main agent 的同一套约束推进它，直到它继续干活或该交还。

**非目标**：替操作者验收交付质量（只做 §3 的一条 spot-check）；替操作者批准超出授权范围的动作；管理 `agent-team` 已派发并监督的会话。

**失败代价决定了这里该有多少机制**：巡逻者说错话，代价是一个被搞糊涂的 agent 加上几条浪费的 token，操作者看报告就能纠正。这个代价不值得为它建锁、建状态机、建归属证明。真正贵的是越权批准，那件事由 `agent-team` §2 的边界管，不由机制管。

## 3. 触发

按 agent 隔离，三个条件合取：

1. 该 agent 是**孤立**的：没有任何巡逻控制器在它身上留下所有权标记。
2. 最后一条 assistant 消息距今 ≥ N。
3. 那条消息在等操作者：显式请求操作者决定，或交付待验收。

N 默认 15 分钟——操作者可能正在看，留出反应时间。

**脚本只筛静默，不判语义。** 前两个条件由脚本判定；第三个条件脚本只能看结构（最后一条是 assistant 且 `stopReason == "stop"`），真正的语义判断由巡逻者在接管时做。所以「候选」不等于「已判定在等」。

**停在权限框 / 选择题上的 agent 不在候选里。** 巡逻答复不了它（见 §9），所以从触发条件里直接排除，连判定都不做。

**判定的单位是消息，不是会话。** 一个干完活、再无动静的 agent 只会被判定一次，不会每 2 分钟被重新判一遍；出现新消息才是新候选。

**不检测操作者是否在场。** "在场"被定义为"该 agent 的会话里有没有操作者新发的 user message"，与全局输入空闲无关。

本节用与 harness 无关的词；当前 harness 怎么表示，见 §7。

## 4. 巡逻者的职责

巡逻者就是 `agent-team` 的 main agent，约束按引用复用，不复制：

- §1 → brief 来自被接管 agent 的会话，不是新写的
- §2 → 回答职责内问题、判断真实停顿与人类接管
- §3 → 一条 literal spot-check，然后按同一格式报告

**只答复，不操作对话框。** 巡逻能做的只有一件事：往目标 agent 发一段文本。权限框和选择题需要的是一次按键，而按键在当前 harness 里无法限定到已核验的请求——所以这类停摆整类不做。首次扫描遇到就跳过，接管途中遇到就交还，非巡逻的日常流程不受影响。这不是能力不足时的兜底，是范围决定。

**身份不设约束。** `agent-team` 从未要求 manager 声明谁指派了它（brief 原文是第一人称 "ask me necessary questions in ordinary chat"），本方案也不新增规则。归属信息只存在于台账与报告里。

**读多少历史由巡逻者自己决定。** 不设 token 上限——整文件读入通常是错的（中位会话约 96k token，最大的几 MB），检索比通读更省也更准。原始任务必须看到；其余按当前这条消息需要什么决定。

**巡逻者可以自行派发或起 subagent**，属于临场判断，权限与 §1 给 main agent 的相同。注意它派出的 engineer 带所有权标记，因此**不会**被巡逻接手；报告里必须列名。

## 5. 生命周期

巡逻控制器每 2 分钟跑一次（crontab，无状态），每次：

1. 列出当前 harness 里的 agent，按 §3 筛出候选。
2. 跳过：台账里该会话有未结束接管；该会话**最后一条 assistant 消息已被判定过**；该消息已预留（reserve）；会话因预算结束而暂停、等待操作者 `resume`；该会话只有一条无法核对身份的历史记录（legacy）。

   未结束的接管有两种情形：巡逻者已不在 agent 列表里，或历史记录里存的寿命已过期。两种都**不做任何清理**——不关它的 pane，不改台账，不启动替代巡逻者，只在报告里写明「接管未正常结束」，并保留那条 `open` 记录。目标因此保持占用，直到操作者明确解除。新接管不写寿命，所以不会因为时间到期被这样处理。

   为什么不关 pane：那个 pane 此刻是否仍属于本次巡逻者，巡逻确认不了；关错了会毁掉操作者的工作。无法确认归属就不动手。

   跳过规则的第二项是关键：判定记在消息上，所以干完活、再没动静的 agent 判一次之后就不再是候选。不需要标记、不需要名单、不需要状态机。
3. 为每个候选占位（`reserve`，写在该目标所在的消息上），再起一个巡逻者，入口 `/skill:agent-team patrol <会话 id> --budget <N>`。

巡逻者：认领时在台账写一条 `open`；读目标会话重建 brief；按 §4 决策；发出；在台账记一条 `answer`。

**只推进仍在等待答复的当前请求。** 读到的情况与扫描时不同（例如操作者已经回答，那条 assistant 消息已不再等答复），或者它无法确认能否继续，就停止发送并交还，不追问、不补答。

之后重复——**同一个目标的后续停摆由同一个巡逻者处理**，直到：

- 该 agent 出现操作者新发的 user message（交还，不抢占）；
- 交付且 spot-check 通过（完成）；
- 回复预算用完（默认 10 条，可由巡逻控制器配置）——这类暂停需操作者 `resume` 才能再接管；
- 异常退出（巡逻者崩溃、超时）——这类不写 `close`，见 §5.2。

没有寿命上限：接管不因时间到期而结束。结束接管也不结束巡逻者——同一个 patrol agent 按配对留着，下一条合格消息经操作者 `handback` 后回到它。

正常结束：写接管报告、写 `close`。异常结束：写报告（或由巡逻控制器补 stub），**不写 `close`**，`open` 保留。

## 6. 状态与产物

只有一个脚本管状态：`<skill dir>/.cache/patrol/ledger.jsonl`，追加写，以下记录。

| 记录 | 字段 | 用途 |
|---|---|---|
| `open` | session, pane, adopter_pane, adopter_session, adopter_id, started, budget | 谁在接管、巡逻者自己占哪个 pane 与哪个 Pi 会话、还能回几条；历史记录没有后两个字段，因此身份不可核对 |
| `answer` | session, message, text | 答过哪条、原话是什么 |
| `close` | session, message, reason | 正常结案时写：对哪条消息的判定结束、结论（not-waiting / handed-back / done / budget）。**异常不写 `close`**，`open` 留着等操作者处理 |
| `reserve` | session, message, pane（reuse 时加 adopter_digest） | 控制器在动手之前占位；`reuse` 还带上交还时钉住的摘要 |
| `bind` | session, message, herdr_session, adopter_pane, adopter_name, adopter_session, adopter_id | 启动后核对过的身份，写提示之前落库 |
| `handback` | session, digest | 操作者看过巡逻者 pane 之后交还，钉住整份巡逻者 transcript |
| `recover` / `resume` | session（+ message、`not_delivered`） | 显式解除一次预留、解除一次预算或历史寿命暂停 |
| `retire` | session | 操作者确认配对巡逻者真的不在了：解除配对或无法核对的旧记录，之后新巡逻者才可接手 |

并发用 `flock` 追加，够用：巡逻控制器每 2 分钟一次，巡逻者是每个目标一个。

`not-waiting` 的接管不写报告正文——它没有内容可报，只在台账留一行。报告 `<skill dir>/.cache/patrol/reports/<ts>-<session>.md`：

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

`.cache/` 已 gitignore；`publish-skill.sh` 只发布 `git ls-tree origin/main` 的已跟踪文件，报告不会进公开仓库。

## 7. 当前 harness 的映射（可替换层）

`agent-team` 刻意把 harness 操作细节与正文隔开。调用形状（`herdr …`、`` `agent start` ``、`` `agent prompt` ``、`` `pane split` ``、`` `send-keys` ``）只出现在本节与 §4 的可执行步骤里；叙述段落只点名要反应的可观察事实（可以写「agent list 里的名字」，不能写命令）。换 harness 时改本节与那些步骤。

| 策略概念（§3–§6） | 当前 harness（Herdr） |
|---|---|
| 所有权标记 | pane 的 `name`；无 `name` 即孤立 |
| 停在对话框上（**不在范围**） | `agent_status == blocked`；这类 agent 直接跳过，不进候选 |
| 最后一条消息 | 该 agent 会话 JSONL 的末条 assistant，`stopReason == "stop"` |
| 发送文本 | `herdr agent prompt <pane> "<答复>"`；对 `blocked` 的 agent 返回 `agent_blocked` 且不发送 |
| 答复对话框（**不做**） | `herdr agent send-keys` 只收目标和按键，不绑定任何具体对话框，做不到「只对已核验的请求生效」。整类不做 |
| 调度器访问会话 | `herdr --session <name> …`，不依赖 `HERDR_ENV` 与焦点 |
| 占位 | 台账 `reserve --session <目标> --message <消息行 id> --pane <目标 pane> --budget <N>`，在任何 Herdr 动作之前 |
| 起巡逻者（预绑） | 控制器建独占空 session 文件 → `pane split --pane <目标 pane> --direction down --cwd <目标 cwd> --no-focus` → `agent start patrol-<目标> --kind pi --pane <新 pane> -- --no-skills --session <文件> --skill <本 skill 的 SKILL.md>` |
| 身份核对与绑定 | `agent get patrol-<目标>` 比对 name / `agent: pi` / pane / `idle`\|`done` / 绝对 `agent_session.value`；该文件必须只有 session header；通过后写台账 `bind`，再 `agent prompt` |
| 发出提示 | `agent prompt patrol-<目标> "/skill:agent-team patrol <会话 id> --budget <N>"`；提示里的预算必须与 `reserve`/`open` 记录一致 |
| 会话与消耗 | pi 默认会话目录；`ccusage pi session` 可见 |

## 8. 实现清单（重做，不做增量修改）

已交付的 `ec8595f8` 是历史遗留实现，与本基线不是同一套模型，用户已授权先还原再重写。

1. `SKILL.md` 的 `## 4. Patrol` 整节重写为与 harness 无关的策略，写法对齐 §1–§3。
2. 台账脚本：`reserve` / `bind` / `open` / `answer` / `close` / `handback` / `check-reuse` / `retire` / `recover` / `resume` / `list`，追加式记录，`flock` 串行。只有一条发送路径，没有按键。
3. 巡逻控制器脚本（新增）：轮询、筛候选、起巡逻者；对未正常结束的接管只报告、不清理、不接力（§5.2）；异常时补 stub 报告。
4. 夹具：重复认领被拒、预算耗尽被拒、写入失败时不起巡逻者、中断（疑似崩溃 / 超时）不写 `close` 且不启动替代、正常 `close` 后同一消息不再判定、历史记录的新消息由操作者处理而不换巡逻者、已核对身份与人工交还都成立时才复用同一巡逻者。
5. `evals/evals.json` 的 replay 用例按新模型重写。
6. 部署：crontab `*/2 * * * *`，`flock -n` 防重入，PATH 只列需要的目录。

## 9. 明确不做

这些是评审过程中加过、现在**撤销**的机制。写在这里，避免下一次被重新加回来。

| 撤销的东西 | 为什么不要 |
|---|---|
| 执行脚本（`send` / `press`）、预写记录、弹窗签名比对 | 把两次 harness 调用包一层，只是把窗口缩小，换不来保证，却多一个必须维护的组件 |
| 发送前第二道围栏 | 巡逻者本来就要读会话再回话，再包一层是重复 |
| `orphaned` / `exhausted` / 待人工确认名单 | 三个状态机换来的是"下次别再启动"，而"跳过预算用完和超时的记录"已经是两行判断 |
| 归属判定规则（预写 + 原文匹配） | 归属证明需要给每条回复加唯一标记，那会把"是否表明身份"从临场判断变成强制规则。不可确认就停，失败方向是安全的 |
| 独立 lease API | 租约就是一条没关的 `open` 记录，不需要另一套接口 |
| **权限框 / 选择题的答复** | 需要按键，而按键在当前 harness 里无法限定到已核验的请求——做不到就不做。这类停摆整类交给操作者，从触发条件里直接排除 |
| 为此设计的全部配套：适配层能力声明、§2 与工具规则的优先级、预写、签名比对、执行脚本 | 它们唯一的用途是让按键变得安全，而按键已经不做 |

保留的不是机制层，各只占一个字段：回复预算（默认 10）。寿命上限已撤销——新接管不再记寿命，历史记录里的寿命照旧生效，不会因此自动换人。
