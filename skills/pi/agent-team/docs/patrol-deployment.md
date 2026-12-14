# Patrol 部署

> **装上 crontab 之后，巡逻控制器每两分钟在全部 live agent 上筛候选，会真的起巡逻者并往你的会话里发消息。** 默认会话里你自己的 pi 会话通常没有 `name`，会被当成孤儿——装之前先确认这符合预期。真实接管、交还与复用在 2026-12-10 的隔离会话里跑通过一次（见下面「已验过什么」与第 5 条之后列出的未验项），真 cron 与真实会话里的并发竞争仍未验，所以装之前仍按「首次运行」的 5 步在隔离会话里走一遍。

## 当前合同

- **不关窗。** 巡逻控制器与巡逻者都不关任何 pane、session 或 agent；窗口由操作者关。接管结束不等于巡逻者结束。
- **先核对身份再发提示。** 控制器建独占的空 Pi session 文件 → `pane split` → `agent start patrol-<id8> --kind pi --pane <新 pane> -- --no-skills --session <文件> --skill <本 skill 的 SKILL.md>` → `agent get` 核对 name / kind / pane / idle / 绝对 session 路径 → 要求该文件只有一条 header → 写 `bind` → 才 `agent prompt`。任何一步不成立都保留现场，只在输出里写 `launch unconfirmed …`。`--no-skills` 加 `--skill` 是硬要求：`--skill` 只决定加载哪一份，不阻止发现已安装的另一份（2026-12-11 实测：只钉 `--skill` 时真机仍加载了已安装副本）。要确认巡逻者加载的是哪一份，读它 transcript 的 `location=`；控制器不做这项核对。跑着不同指令的巡逻者会做这些指令明令禁止的事（实测过一次：它还关掉了自己的 pane）。身份核对依赖 Herdr 的 Pi integration，装完先 `herdr integration status` 确认它是启用的。`--adopter-arg` 可以再补参数（例如 `--adopter-arg=--model`），默认不需要。
- **按消息去重。** 占位键是 `(目标会话, assistant 消息行 id)`，占位在动手之前写入；台账写不进去就不 split、不 start。并发扫描同一目标的不同消息最多起一个巡逻者。
- **预算，没有寿命。** 每次接管默认 10 条回复，发送前用 `check` 把住；新接管不记寿命。历史记录里写了寿命的照旧生效，过期只报告、不换人。
- **复用要操作者交还。** 接管结束后目标仍与同一巡逻者配对，不会自动换人。操作者看过巡逻者 pane 之后跑 `handback`，把它钉在那份 transcript 的摘要上；之后 `reserve --reuse` 与发送前的 `check-reuse` 都必须在摘要未变时才能过。摘要只能证明字节没变，不能证明是谁打的字，也不能排除检查期间同时敲键——所以复用是显式动作，不是无人值守。

## 已验过什么

- **夹具（假 Herdr CLI）**：`evals/check-patrol.py` 52 例、`evals/test-patrol-*.py` 14 个文件 46 例、`evals/check-watch.py` 24 例。
- **无模型的 Herdr 0.9.5 探针（隔离命名会话，跑完已停）**：Pi 在收到第一条输入前就写好 session header；`agent get` 只有在 Herdr 的 Pi integration 被显式加载时才报告该 session 的绝对路径，并同时给出 name / kind / pane / status。证据在交付工作区的 `prebind-evidence-prebind-*.json`。
- **真机跑过一次完整循环（2026-12-10，隔离命名会话）**：控制器发现真目标 → 预绑启动 → 核对身份 → `bind` → 提示；巡逻者按候选指令作答、写报告、`close --reason done`，**没有关掉自己的 pane**；操作者 `handback` 之后同一巡逻者被复用，第二轮同样作答并写报告。版本证据：巡逻者 transcript 里出现候选独有文字、基线独有文字为 0。细节见工作区的 `real-scenario-results.md`。
- **台账层真进程检查（无 Herdr，工作区 `real_state_check.py`，8/8）**：六个进程同时 `reserve` 同一消息只有一个成功；预算继承、拒改、超预算拒发；`close --reason budget` 暂停到 `resume`，且复用仍要 handback；`recover --not-delivered`；`retire --absent` 的守卫；transcript 一旦变动 `check-reuse` 即失败；台账目录不可写时不留状态。
- **没有验证过的**：真实会话里巡逻者撞上预算的暂停（台账已验，控制器的 `paused` 只由夹具覆盖）、结果不明的真机恢复、操作者在巡逻者会话里插话、跨 Herdr 重启的复用、两个控制器同时面对真 Herdr。旧合同的真机记录（关 pane、寿命到期、提示带 `--lifetime-hours`）已不适用当前实现，不再作为投产依据。

**手动跑巡逻控制器同样会立刻起巡逻者**，没有 dry-run。只想看候选，用 `--min-idle-min 1e8` 让它一个都不合格。

要在**独立的命名 herdr 会话**里试：`herdr session attach patrol-e2e`（在真 Terminal 里），然后 `--herdr-session patrol-e2e`。

巡逻本身没有常驻进程：crontab 每两分钟起一次控制器，控制器只看台账和 `herdr agent list`，不保存自己的状态。

## crontab

```cron
*/2 * * * * PATH=$HOME/.local/bin:/opt/homebrew/bin:/usr/bin:/bin flock -n /tmp/agent-team-patrol.lock python3 <skill dir>/scripts/patrol-controller.py --herdr-session <name> --ledger <skill dir>/.cache/patrol/ledger.jsonl --reports <skill dir>/.cache/patrol/reports >> <skill dir>/.cache/patrol/controller.log 2>&1
```

- `<name>`：目标 agent 所在的 herdr 命名会话。默认会话就叫 `default`；其他名字要先用 `herdr session attach <name>` 起过。控制器用 `herdr --session <name>` 访问它，不依赖 `HERDR_ENV`，也不看焦点。
- `PATH`：`herdr` 目录、`python3` 目录、`flock` 与基础命令目录。**`flock` 不在 `PATH` 里时 cron 每两分钟退 127，除了 `controller.log` 没有任何提示。** 换机器先用 `command -v flock` 填这一项。
- `flock -n`：上一轮没跑完就跳过，不排队。
- 日志写进 `.cache/patrol/controller.log`，只记接管了谁、哪条接管异常结束。`.cache/` 已 gitignore。

## 参数

| 参数 | 默认 | 含义 |
|---|---|---|
| `--min-idle-min` | 15 | 最后一条消息静默多久才算候选 |
| `--budget` | 10 | 一个巡逻者最多回几条；随启动提示传给台账 |

## 看和清

- `python3 <skill dir>/scripts/patrol-ledger.py list --ledger <path>` 看每次占位、配对、交还、答复、结案；`list --json` 是控制器读的那份状态，不要手改台账文件。
- 台账目录下的 `adopter-sessions/` 是控制器为每个巡逻者预建的 Pi 会话文件。`handback` 与 `check-reuse` 的摘要读的就是它，**不要删**：删了配对就再也核不过，只能 `retire`。它只增不减，需要时由你自己清理旧文件。
- 报告在 `<skill dir>/.cache/patrol/reports/<ts>-<session>.md`；stub 用**这条接管开始的时间**做 `<ts>`，一条接管只有一份 stub。
- 接管未正常结束的记录会一直开着，这是故意的：目标保持占用，不会被第二个巡逻者接手。处理顺序：停掉正在跑的扫描 → 看巡逻者 pane 与台账 → 再决定：

```bash
# 巡逻者已经不在：直接结掉这条记录
python3 <skill dir>/scripts/patrol-ledger.py close --ledger <path> --session <id> --message <最后一条消息 id> --reason handed-back

# 保留这个巡逻者，让它接同目标的下一条合格消息
python3 <skill dir>/scripts/patrol-ledger.py handback --ledger <path> --session <id>

# 释放一次结果不明的占位（确认没送达才加 --not-delivered）
python3 <skill dir>/scripts/patrol-ledger.py recover --ledger <path> --session <id> --message <消息 id>

# 解除预算或历史寿命造成的暂停
python3 <skill dir>/scripts/patrol-ledger.py resume --ledger <path> --session <id>

# 确认巡逻者真的不在了，解除配对或无法核对的旧记录，让新巡逻者可以接手
# （若这个目标此前是因预算结束而暂停，还要再 resume 一次）
python3 <skill dir>/scripts/patrol-ledger.py retire --ledger <path> --session <id> --absent
```

## 首次运行

1. 建目录：`mkdir -p <skill dir>/.cache/patrol/reports`。
2. 只读地看候选：加 `--min-idle-min 1e8` 跑一次，确认它什么都不做。
3. 在**一个你愿意让它真的接管**的隔离 pane 上跑一次真实接管，确认：起了巡逻者、`bind` 有记录、提示只带 `--budget`、没有任何 pane 被关。
4. 再验一次 `handback` → `reserve --reuse` → `check-reuse` 的复用路径。
5. 前 4 步都过，再装进 crontab。
