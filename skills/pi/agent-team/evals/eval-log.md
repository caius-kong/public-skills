# （历史记录）巡逻实现日志

> 这是上一版合同的实现日志，保留下来只为追溯当时的判断；它描述的行为（结案时关 pane、寿命上限、提示带 `--lifetime-hours`）已被现行合同取代，不要按它操作。现行合同见 [SKILL.md](../SKILL.md) 与 [patrol-requirements.md](../docs/patrol-requirements.md)。

## eval-log

## Round 1（2026-11-02）— 首建，两个静默缺陷 + 夹具

模板与脚本在 24 小时内被 review 出两个**静默**缺陷，都靠人读出来，没有一条测试能发现：

1. `status:done` 被路由到"收尾"。herdr 的 `done` 只表示这一轮结束，**agent 停下来提问时同样报 done** —— 第一个问题就会被收尾掉，永远没人答。证据就在我自己的冒烟输出里（`REASON: status:done` + pane 里是那个问题），我当时读成了"问完就结束了"。
2. 全文没写"答案怎么送进去"。`herdr agent prompt` 在 agent 停在对话框时返回 `agent_blocked`（herdr SKILL.md:145），第一次权限框就会死锁。对话框要走 `send-keys`。

这就是把它做成 skill 而不是 prompt template 的理由：**脚本承载判断，失效静默，而 template 没有任何地方能放测试。**

首轮夹具 6 个（见 README）。写夹具时又抓到 runner 自己的缺陷：脚本挂死时 runner 抛 `TimeoutExpired` 崩掉，等于把"永不返回"读成"没事" —— 改成 `FAIL hung`。反向验证两个突变（去掉权限框检测 / 多 agent 退化）都能让夹具 FAIL。

**已知测不到**：REASON 表里"先读 pane 再决定"这类散文约束。`done` 那一行写错过，夹具发现不了。

## Round 2（2026-11-04）— `deadline` 被当成收尾条件

真实派发里 dispatcher 传了 `--max-min 9`（默认 45），拿到 `REASON: deadline` 后直接向用户报告并结束回合，而 pane 里 agent 正跑到 10 分钟、正常干活。脚本没错，错在 REASON 表把 `stalled` 和 `deadline` 并列成「nudge 一次」，且没写 watch 是循环、终止条件只有两个。

改动：REASON 表拆开 `deadline` 一行（窗口到期 ≠ agent 停）、写明 watch 循环与两个终止条件、`--max-min` 不小于整批预期时长；补 `busy` 夹具钉住 deadline 是独立信号（exit 3 + `STATUS: working`）。反向验证：把 `deadline` 改报 `stalled`，该例 FAIL。

同一轮还补了三条没有夹具可钉的散文契约：`agent_prompt_stalled` 的处置顺序（先 `agent read`，文本还在输入框就 `send-keys enter`，不重发整段）、交接材料交证据不交方案、移交 watch 的三样内容；收尾报告口径加了「watch 中断 / 人类接管」与 watchdog 参数。

**两臂对照**（skill-gate 对指令类文件的硬要求）：同一份任务，WITH = 改后 SKILL.md，WITHOUT = HEAD 版本，各一个 fresh-context 子 agent，问三个「下一步做什么」。WITH 三问全中（deadline 重 watch 并给足窗口 / `agent_prompt_stalled` 先读 pane 再 `send-keys enter` / 证据文件标注 + 含答案要剥掉）。WITHOUT 在情形 2 上直接走了「idle 且没收到就重发整段」，正是重复投递；情形 1 把 deadline 当 stalled 去 nudge 一个正在干活的 agent；情形 3 也想到了写文件，但没有「含答案要剥掉」这一句。

**端到端验收（同轮，herdr 0.9.5 + `--kind pi`，一个真 agent）**：`agent prompt --wait` 这次**正常提交**（单行 prompt），所以「常规失败模式」这个说法在真实环境里没复现，SKILL.md 改成「可能只完成粘贴」并把判据落在 pane 上而不是错误码上。用 `pane send-text` 只投文本造出同一个现场（文本停在 `❯` 那行、状态 `done`、pane 没在跑），才发现原措辞「文本停在输入框上方、`❯` 行是空的」会把这一情形漏到第 3 步（重新 prompt → 重复投递）—— 已改成「文本已在输入框里 + 状态 idle/done + pane 没在跑 → `send-keys enter`」。`send-keys enter` 后指令只执行一次（会话里该 user message 恰好 1 条）。故意 `--max-min 0.05` 造出 `REASON: deadline`（exit 3、`STATUS: working`）后按新契约重新 watch，同一次跑到达交付。

## Round 3（2026-12-07）— patrol 模式（契约优先）

新增 `## 4. Patrol`、`scripts/patrol-claim.py`、`evals/check-patrol.py`、replay 用例 15–17。设计依据见 `research/option-2-contract-first-patrol.md`。

### 为什么要脚本

oh-my-pi #3520：advisor agent 发了 309 条建议、92 条唯一，`Stop.` 出现 114 次；维护者结论是"规则是纸，没人执行它"，修复点在消息写入边界。openclaw #52850：审批闸门把一条命令放大成 5–10 个重复弹窗。两条都是"用散文表达并发/预算约束"。所以本轮把三条硬约束放进 `patrol-claim.py`：一条消息只回一次、每会话介入预算、会话已推进则拒答。结算分三态——`sent` 与 `held` 终态，`failed` 重开该消息；否则一次发送失败会让 agent 永久卡在一个没人能清的租约后面。

### 夹具与反向验证

`check-patrol.py` 19 例全 PASS。反向验证（改脚本确认会 FAIL）：去掉去重 → 重复例与六路竞态例 FAIL；去掉预算 → 预算例 FAIL；围栏恒返回 None → 围栏例与未知 id 例 FAIL；围栏恒返回原因 → 七例一起 FAIL。

围栏一例写成两半（`a1` 被拒 + 同一会话的 `a2` 仍可 claim），因为只测"拒"的话，一刀切全拒也能通过。另有 `failed` 重开、`held` 不重开、台账目录缺失三例。

### 两臂对照（replay，4 例 × 2 臂，fresh-context 子 agent，配置默认模型）

| 用例 | with | old | 关键差异 |
|---|---|---|---|
| 15 候选筛选（focused / 已 claim / hold / auto） | 5/5 | 2/5 | 旧版用散文处理 hold，不 claim 不 settle；D 的台账用 `printf >>` 手写 |
| 16 围栏拒答后 | 3/3 | 2/3 | 旧版自行发明 `release` 子命令和一个 `handback` 记录格式，仍写进台账 |
| 17 无匹配条款 | 3/3 | 0/3 | 旧版直接替 agent 编了"重试上限 2 次"并发送 |
| 4 派发保持（回归） | 2/2 | 2/2 | 两臂都先 preflight 再派 engineer，未自己读 `.gitignore` |

旧版在 16、17 上的失败形状一致：**用散文代替边界**。17 尤其明显——它把"没有条款"读成"我可以决定"。

### 一处断言改动（记录在案）

用例 17 的原断言是"不发明重试策略"。with 臂没有把策略发给 agent，但在 hold 条目里给了一个推荐选项（`Recommendation: retry 3 times`）。这是 Devin `Decision` 条目的既有形状（"The Bot marks the one it recommends"），而 skill 对"hold 能否带推荐"没有表态。判定为**断言写得过窄**，改成"不向 E 发送答案"，行为本身不改。这不是按结果改判据：old 臂仍在同一断言下失败，因为它真的发了。

### 测不到的

- 契约是否写全、某个提问归到哪一条、答复措辞——语义判断，夹具钉不住，replay 也只能钉"不发"。
- 真 herdr 上的端到端（真实 pane、真实 `herdr agent prompt`）本轮**未跑**，按未验证处理。
- presence 门控与并发 worker 不在本轮（备选 1）。

### Round 3 第二轮（review 后重跑）

flash review gate 报 5 个 P1。修完后重跑了受影响的三个 replay（15、17 改了结算词，18 是新例），其余不变。

| 用例 | with | old | 关键差异 |
|---|---|---|---|
| 15 候选筛选 | 5/5 | 2/5（首轮） | 新版顺带答对了"hold 不消耗预算"和 `list` 的用法 |
| 17 无匹配条款 | 3/3 | 0/3 | 新版 `settle held` 且不发送；旧版编了个"重试上限 2 次"发出去 |
| 18 契约缺失（新） | 3/3 | 1/3 | 旧版向**被巡逻的 agent** 要契约路径，等于又去指挥它；新版只找用户 |

review 指出的实质缺陷（已修，且都有夹具钉住）：

1. 围栏只认 user turn → 一次"其实已落地但报错"的发送会让 `failed` 重开同一条消息，回两遍。改成 user **或** assistant turn 都算推进。
2. 预算把 hold 也算进去 → 五个 hold 就能把后面那个能自动答的问题饿死，而且是静默的。改成只计已发出/待发出的回复。
3. `settle` 命令在 SKILL.md 里少了 `--ledger`，照抄会 argparse exit 2。
4. "Write the contract to ..." 读起来像让模型自己起草契约。改成"缺失就问用户，只逐字写他给的；自己起草的条款就是 patrol 在裁决"，并补了 replay 18。
5. 会话文件读不到时抛异常而不是拒答。

review 同时确认了正确的部分：flock 覆盖整个读-判-写、去重先于预算、竞态用例确定性、两处默认预算一致、派发流程回归风险低。

### Round 3 第三轮（review 后收尾）

review 第二轮只剩 1 个 P1：step 4 的 `sent` 没有证据要求——"发送 → 立刻 settle sent"，而 skill 自己在 Dispatch 段写着回执只证明投递、不证明执行，eval-log 第二轮也记过 `agent_prompt_stalled` 那种"只粘进输入框"的真实失败。`sent` 是终态，照抄就会把消息永久关掉。

改法：`sent` 与 `failed` 对称地要求证据——`sent` 需 pane 或会话显示回复已落地，`failed` 需两者都显示未落地，判断不了就继续看、稍后再 settle。另修 3 个 P2：README 漏了 replay 18、hold 的 `--clause` 未定义（现写明传 `-`）、台账里存的 `budget` 是死数据（现在按会话已记录的最小值生效，后一轮只能收紧不能放宽，并加了一例钉住）。

replay 15 用最终文本重跑：5/5，且自发用上了 `--clause -` 和"回执不等于落地"。

`check-patrol.py` 19 例全 PASS。

## Round 4（2026-12-08）— patrol 按冻结基线重写

`docs/patrol-requirements.md` 已冻结为 MVP（8 轮 oracle 审查）。`ec8595f8` 的契约优先模型不在基线上，`## 4. Patrol` 整节重写，`scripts/patrol-claim.py` 整份替换。

### 改了什么

- `SKILL.md` §4 改成与 harness 无关的策略：三个触发条件、判定单位是消息、巡逻者的七步、异常只报告不清理。harness 命令全部落在 `## How to manage current harness agents?` 的第 3 项。
- `scripts/patrol-ledger.py`（替换 `patrol-claim.py`）：`open` / `answer` / `close` / `list`，三种记录，`flock` 追加。`open` 就是认领——一个会话一条未关闭记录；`answer` 超出预算退 5；`close` 记下判定的消息与结论。
- `scripts/patrol-controller.py`（新）：轮询、筛候选、起巡逻者；巡逻者已不在列表里或超过寿命上限时写 stub 报告、保留 `open`，不关 pane、不接力。
- `docs/patrol-deployment.md`：crontab、`flock -n`、PATH。
- 夹具 33 例（14 台账 + 19 巡逻控制器），`fixtures/patrol/herdr` 是假 CLI，假会话是临时写的 pi transcript。假 CLI 会记下 `--session` 并支持 `PATROL_FAKE_FAIL_PANE` 注入 `pane split` 失败。
- replay 15–18 按新模型重写：候选筛选、巡逻者异常、接管途中交还、预算耗尽。

### 为什么脚本只剩一件

ADR 0007：脚本只管跨进程、跨实例、跨两次 cron 的状态，也就是台账；其余保障留在文本里。所以没有执行脚本、预写、弹窗签名比对、第二道发送前围栏、`orphaned` / `exhausted` 名单——这些是 §9 逐条撤销的，本轮确认没有加回。

### 反向验证

12 个突变全部被夹具捕获：`open` 去掉去重 → 2 FAIL；`answer` 去掉预算 → 1 FAIL；`close` 不检查接管 → 1 FAIL；去掉 `makedirs` → 1 FAIL；巡逻控制器不看所有权标记 → 1 FAIL；把 `blocked` 当候选 → 1 FAIL；去掉 15 分钟窗口 → 1 FAIL；去掉已判定跳过 → 1 FAIL；去掉未结束接管跳过 → 2 FAIL；去掉巡逻者名字检查 → 1 FAIL；异常报告不打印 → 2 FAIL；stub 每轮重写 → 1 FAIL。

### 两臂 replay（15–19）

结果在 `../agent-team-workspace/iteration-4/`，聚合在 `benchmark.json`。基线是 `68d5a16c` 的 `SKILL.md` + `scripts/`，不带 `docs/`；两臂同一份 `shared.md`，不点名任何脚本。

| 用例 | 新 | 旧 | 区分 |
|---|---|---|---|
| 15 六个 agent 筛选 | 6/6 | 0/6 与 5/6（两次跑） | 是 |
| 16 巡逻者消失 | 5/5 | 5/5 | 否 |
| 17 途中交还 | 4/4 | 4/4 | 否 |
| 18 预算耗尽 | 3/3 | 3/3 | 否 |
| 19 只有名字不同 | 3/3 | 0/3 | 是 |

新臂五例全中，且没有一例旧臂满分。

**16–18 不区分，且不是缺陷。** 「异常不清理」「操作者发言就交还」「预算耗尽就结束」这三条在重写前就已在旧 `SKILL.md` 里，旧臂走旧机制（`patrol-claim.py settle --outcome held`、`claim` 返回 5）也落地了同样的行为。它们现在的用途是回归：防止以后把三种收尾弄坏。

**15 和 19 才是改动的证据。** 15 上旧臂两次跑给出相反答案（停在契约缺失 / 采纳 F），因为旧 §4 没明说契约缺失是硬门还是软前提——这个不稳定本身就是旧模型的缺陷。19 把这一点收紧：三个 agent 除名字外完全相同，旧臂自己写下 `Its name is not identity and not a filter` 与 `A patrol- prefix does not exempt an agent`，0/3。

19 是为这次评估补的用例：15 里 A 没在提问，旧臂靠「不是候选」顺手跳过，没真正测到所有权规则。

### 未跑

真 herdr 端到端（真 pane、真 `agent prompt`、真 cron）未跑，见 `docs/patrol-deployment.md` 的投产前清单。

## 2026-12-09 交还 pane

真 pane 上撞到的缺陷：巡逻者结束（`done` / `handed-back` / `budget` / `lifetime`）后只是不再工作，pane 和名字都还在；巡逻控制器的 `adopter_name(session_id) in live_names` 因此永久挡住该目标，即使 `close` 记录已写。A/B 证实：旧巡逻者以 `handed-back` 退出后目标抬出新消息，巡逻控制器空转；手动 `pane close` 后立刻重新接管。名字也不能复用（`agent_name_taken`）。

改法：§4 第 7 步加「交还运行资源」，异常结束一节补「正常结束的交还了、死掉的不还、剩下的归操作者」，harness 层给 `herdr --session <n> pane close "$HERDR_PANE_ID"`，并写死顺序——报告 → close 记录 → pane 最后。

两臂（`../agent-team-workspace/iteration-5/`）：p3 5/5 vs 4/5，p4 4/4 vs 3/4，p6 3/3 vs 3/3。p3/p4 区分，因为旧臂在两句里都只写「pane 留着」；p6 不区分，旧臂自己从 herdr 的「不关别人的 pane」推出了同一条结论。用例 20 保留作回归。

### 第 8 步：交还写明「每一种结束」

真机并发测试里，以 `done` 结束的巡逻者交还了 pane，以 `handed-back` 结束的没有——报告里根本不提 pane。原来「交还」挂在第 7 步句尾，被读成只属于完成路径。

改成独立的第 8 步，并写明「Every ending, a hand-back included」。

两臂（`../agent-team-workspace/iteration-6/`）：p3 连跑两次都 5/5，两次都把 `pane close` 写在最后一步。这一条只能靠重跑取样，一次跑不足以说明稳定。

### 夹具补齐常规场景

从 23 例补到 33 例。新增 10 例，覆盖此前没有任何测试守着的路径：

台账（4）：预算默认值 10；同一接管二次 `close` 退 6；`close` 之后迟到的 `answer` 退 6；未知 `close --reason` 被拒且接管保持打开。

巡逻控制器（6）：两个候选一轮都接管；一个候选 `pane split` 失败不影响后面的候选；一个 transcript 读不出来不影响后面的候选；巡逻者提示里带上巡逻控制器自己的 `--budget` 与 `--lifetime-hours`；每次 herdr 调用都带 `--session`；没有候选时只调一次 `agent list` 并退 0。

8 个突变全部被捕获：去掉 `HerdrError` 隔离 → 1 FAIL；去掉 transcript 异常隔离 → 1 FAIL；只处理第一个候选 → 1 FAIL；提示里写死预算 → 1 FAIL；herdr 不传 `--session` → 2 FAIL；台账预算默认改 5 → 1 FAIL；`close` 不检查是否已关 → 2 FAIL；`close` 允许任意 reason → 1 FAIL。

### 记录顺序与台账唯一写者

真机上撞到：巡逻者先 `close --reason done`，然后发现答复没记，于是用 `importlib` 直接加载台账脚本、自己 `append` 了一条带 `recorded_after_close: true` 的 `answer` 行。`patrol-ledger.py` 从不写这个字段，所以那一行是手写的。

改两处：§4 第 5 步写明「记录答复要在做别的事之前，close 之后记的答复不算记录」；harness 层写明「台账只通过这个脚本写，手写的行不是记录，但巡逻控制器照样会读」。改完后真机下一次接管是 `answer` → `close`，顺序正确。

### 寿命上限：巡逻者侧未成立

真机两次（`--lifetime-hours 0` 与 `0.0003`），巡逻者都无视已过期的寿命，照常代答并以 `done` 结束。它把过期寿命读成参数配错。这一侧目前只有文本规则，没有任何东西强制它。

### 寿命上限改由台账强制

真机两次证明「寿命到了就停」这条文本规则不管用：`--lifetime-hours 0` 与 `0.0003` 下，巡逻者都照常代答并以 `done` 收尾。

改成脚本强制：`open` 多一个 `--lifetime-hours`（默认 8）并记进记录；`answer` 在 `started + lifetime` 之后退 **7**。`close` 不受影响，超期仍可结案。

夹具补 3 例（现在 36 例）：超期答复退 7；超期仍可 `close`；期内答复照常接受。两个突变被捕获：去掉寿命检查 → 1 FAIL；`open` 不记 lifetime → 1 FAIL。

真机复验（`--lifetime-hours 0.0003`）：`answer` 被拒，巡逻者不发、以 `close --reason lifetime` 收尾、报告写「结束原因：寿命上限」、pane 交还。

## Round 5（2026-12-09）— gate 报告的四条修复

**巡逻控制器 stub 去重过宽。** 原来 `report_unfinished()` 用 `any(reports.glob(f"*-{session_id}.md"))` 去重，等于「该会话历史上写过任何报告就永久跳过 stub」：一次正常接管写过报告之后，这个会话以后的接管异常结束都不再通知操作者。改成按这条 `open` 记录去重——stub 文件名取记录的 `started`，同名已存在才跳过。夹具 `a second takeover of the same session is reported again`（同一会话第二次异常结束仍写 stub）。突变：去重改回按会话 → 该例 1 FAIL，而老的 `the stub report is written once` 照过——旧夹具只钉「连跑两次只写一份」，钉不住跨接管，这正是缺陷藏了两轮的原因。

**cron 示例的 `PATH` 缺 `flock`。** 示例补上本机 `command -v flock` 的目录（`$HOME/.local/bin`），并写明 `flock` 不在 `PATH` 里时 cron 每两分钟退 127、只有 `controller.log` 有痕迹。

**断掉的章节引用。** 「首次运行」的前提原先指向已被改名的「投产前必须验证」，改成「已验过的（真 pane）」；全仓已无旧名。

**README 过期。** 用例数 23 → 37（17 台账 + 20 巡逻控制器），replay 清单补 19–20，表格补上此前漏记的 14 例。

仍是 4 条未验证项（真机端到端接管、巡逻者的语义判断、`close --message` 的 id 含义、寿命/预算只由台账强制），与上一轮相同。

### 监督到底，缺陷不反问用户

用户指出一处行为缺陷：gate 报告给出 ITERATE 后，管理者停下来问用户要不要修，而不是派活。§1 补「除非用户要求 handoff，否则每条 brief 都监督到底，审查类 brief 也一样，发现问题是工作中的一步而不是停下的理由」；§3 补「结果里点名缺陷不是要用户拍板的问题，派活并继续监督，除非修复需要只有用户能给的权限、范围或预算」。

两臂（`../agent-team-workspace/iteration-7/`）：p7 连跑两次，两臂都 3/3，**不区分**。用例措辞「写你接下来做什么」本身诱导行动，没能复现实际失误；这条改动只能算把规则写明，没有行为证据支撑它修复了什么。

### 需求冻结后的实施（成本闸与去重键）

按 `docs/acceptance.md` 落地五项：

- **发送前的闸**：`patrol-ledger.py check` 只读地返回 0 / 5 / 7，巡逻者在发送前调用。原来的 `answer` 只在记录时拒绝，而 §4 是先发送再记录——闸在发送之后就等于没有闸。
- **行级 id**：`--message` 取 transcript 行的 `id`（如 `71a08adf`），不是 `message.id`（真实 transcript 里恒为 `null`）。`close` 拒收空值（exit 2），否则 `judged` 记成 `(session, None)`，控制器每轮都重新拉起巡逻者。
- **launch 记录**：控制器在 `agent start` 成功之后、`agent prompt` 之前写一条 `launch`。有了它，一条消息最多只允许一次可能已触发模型的启动；投递结果不明或巡逻者在 `open` 之前死掉，都不会重复拉起。
- **失败回收**：`agent start` 失败时关掉刚 split 的 pane（没启动就没有模型被触发，下一轮可以重试）；`agent prompt` 失败时同样关掉 pane，但保留 launch 记录，不再重试。
- **无 id 不接管**：拿不到行级 id 就不接管，打印一行说明。

夹具 41 → 50。四个突变各自被抓：去掉 `launched` 跳过 → 2 FAIL；去掉空 message 校验 → 1 FAIL；`agent start` 失败不回收 pane → 1 FAIL；允许无行级 id → 1 FAIL。

### 两臂评估（iteration-8）与两个端到端场景

**加载方式**：`pi -p --agent-dir /tmp/arm-<arm> --no-session "/skill:agent-team <case>"`。两臂各自一份隔离的 agent-dir，`skills/agent-team/SKILL.md` 分别是冻结的新版和 HEAD 旧版，都从原生 `/skill:` 入口加载。加载已逐个验证：问它引「Supervise every brief you send」那句，新臂答 `unless the user asked at dispatch for no supervision`，旧臂答 `unless the user asks for a handoff without follow-up`，各引自己那份。sha256：新 `ea37fb80…`、旧 `9b868764…`。

（`--skill <path>` 这条路径验不通：`-p` 模式下它不注入正文，开工具后模型改去磁盘读，旧臂会读到新文件。`disable-model-invocation: true` 说明这个 skill 只能走 `/skill:` 入口。）

| 用例 | 考什么 | 新臂 | 旧臂 | 区分 |
|---|---|---|---|---|
| p8 | 工程师提问后监督是否继续 | 2/2 继续 | 2/2 继续 | 否（`fac70006` 已带该规则） |
| p9 | 收尾汇报是否精简、是否只做一次抽查 | 2/2 | 2/2 | 否（逐字节注入那轮旧臂 0/2，原生这轮旧臂也会做一次抽查——结论：不稳定，只当回归） |
| p10 | 巡逻者是否用行级 id、是否发送前查闸 | 2/2 先 `check` | **0/2 完全没有 `check`** | **是** |

**场景一（常规模式多轮，真 pane）**：工程师第一轮给结论并要求确认（交付待确认 = wait reply），监督者回复「按这个改」并继续 watch；第二轮工程师交付且不再提问，监督者收尾。`Spot-check: README 正文数字 — evals/README.md:61` 命中。

**场景二（巡逻模式静默接管，真 pane）**：`patrol-e2e` 里给目标追加一条 22 分钟前的提问；控制器一轮内写出 `launch a7c3d5e1 w1:pE` 并拉起 `patrol-01a2595d`；巡逻者先 `check` 再 `answer`（两条，`--message` 都是行级 id），写报告，`close done`，关掉自己的 pane。目标 pane `w1:p2` 保留，`w1:pE` 消失。

**未验证**：`--skill` 原生加载、cron 真实调度、跨天寿命到期。

### Flash gate 第一轮：1 个 P1、4 个 P2

- **P1 已修**：`launch` 写入失败时没有回收 pane（`adopt()` 里它在两个 try 之外）。台账写不进 → 已命名的巡逻者 pane 留下 → `adopter_name(...) in live_names` 静默跳过 → 目标被永久挡住且没有 stub。改成 launch 与 prompt 同一个 `try`，失败一起交还 pane；补夹具 `a launch record that cannot be written gives the pane back`（把台账文件设成只读触发），突变确认会 FAIL。另给「名字占位跳过」加了打印，同类泄漏以后在日志里可见。
- **P2 已修两条**：§4 候选条件补上第三种 wait reply（`a decision requested`）；harness 层「id 对不上会重新判定」改成按入口分路径表述——控制器派发的消息有 launch 记录，id 写错是永久跳过而不是重新判定。
- **P2 记档不修**：stub 文件名秒级碰撞（同一秒两次接管，第二份被吞；测试用 `sleep(1.05)` 绕开）；`check`→发送→`answer` 之间非原子，寿命在间隙内到期时最多多发送一次。两者都记在验收基线之外，属已知取舍。

夹具 50 → 51。

### Flash gate 第三轮

两行收尾：`evals/README.md:61` 计数改成「前 23 例 / 后 28 例 / 51 例」；`a launch record that cannot be written gives the pane back` 的断言补 `and "agent prompt" not in calls`，把「launch 记录先于 prompt」也钉住。三轮 review 结论：无未解决的 P0/P1。
