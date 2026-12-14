# Eval log — mattpocock-coding-workflow

Instrument: `run-evals.sh` runs three matched arms per eval, each in its own `mktemp` sandbox with its own copy of `fixtures/greet-cli` and its own git history:

| arm | what it gets |
|---|---|
| `WITH` | the working-tree `SKILL.md` plus `references/`, handed over as `./SKILL.md` |
| `WITHOUT` | the committed `HEAD` `SKILL.md` plus `references/` — is the pending edit load-bearing? |
| `NO_SKILL` | no `SKILL.md` — does the text carry behaviour at all? |

`grade.py` reads assertion text from `evals.json`, so the two cannot drift, and writes skill-creator's `grading.json` per run. Eight of the nine `ticket-split` assertions read the sandbox repo's file tree and git state; only the approval check and the reads-the-named-skills check read the transcript.

Model: `custom/deepseek-v4.1-flash`, thinking `low` (the harness default). Provider id genericized from the employer's.

## What the rounds established

| round | `ticket-split` WITH | WITHOUT | NO_SKILL | finding |
|---|---|---|---|---|
| 1 (manual, superseded) | 7/8 | — | 5/8 | the grilling assertion required a `?` count and failed an arm that had recorded its decisions in a table |
| 2 | 3/8 | — | 7/8 | the arm asked its grilling questions and then stopped, waiting for answers a `-p` run can never supply |
| 3 | 8/8 | — | 6/8 | after the headless clause, the arm produces the spec and the tickets |
| 4 (`EVAL_RUNS=2`) | 8/8, 8/8 | — | 6/8, 6/8 | stable |
| 5 | 7/8 | 8/8 | 6/8 | the approval assertion missed legitimate English deferrals ("confirm or correct", "say the word") |
| 6 (`EVAL_RUNS=2`) | 8/8, 8/8 | 8/8, 2/8 | 8/8, 7/8 | the pre-fix `HEAD` text flaps to 2/8; the fix removed a real dead end |
| 7 | 9/9 | 9/9 | 6/9 | added the reads-the-named-skills assertion, which restores discrimination |
| 8 (all evals) | 8/9 | 8/9 | 6/9 | the two transcript heuristics flapped, one in each skill arm; every artifact assertion held |
| 9 (`implement-one-ticket`, new) | 4/4 | 4/4 | 4/4 | a functional guard on Task 4, not a discriminator: any arm implements a one-flag change |

The one behaviour change this suite forced: `## Decision escalation` gained "When no question channel exists (a headless run), decide everything yourself, record the decisions in the spec, and report them instead of blocking." Round 2 is the evidence for it; rounds 3, 4 and 6 show it holds.

`no-split-routing` scores 4/4 in every arm. It is a guard rail, not a discriminator: if an edit ever makes the skill split a one-line change, `WITH` drops and `NO_SKILL` does not.

## Round 12 — review moved into a subagent

Task 5 used to run `code-review` in the orchestrator and hand only the fixes to a subagent, so two full review reports landed in the session that has to keep orchestrating. It now runs in a fresh `reviewer` subagent that returns a verdict and findings only.

| eval | WITH | WITHOUT | NO_SKILL |
|---|---|---|---|
| ticket-split | 9/9 | 8/9 | 5/9 |
| implement-one-ticket | 4/4 | 4/4 | 4/4 |

## Unproven: subagent dispatch itself

Round 9 ran `implement-one-ticket` with extensions enabled and `--mode json`, and `WITH`'s `raw.json` held 11 `subagent` tool calls, so the orchestrator did dispatch. The run produced an 819 KB transcript; a repeat hit the 900 s alarm. The default suite therefore keeps `--no-extensions`, and no assertion here proves dispatch isolation. Reproduce it by hand:

```
EVAL_EXTENSIONS=1 bash run-evals.sh implement-one-ticket   # not wired into the runner
```

That is a gap, not a pass.

## Known limits

1. Two of the nine `ticket-split` assertions are transcript heuristics and flap across runs. Read a single run as a smoke signal; `EVAL_RUNS=2` or more before trusting a pass.
2. `fixtures/greet-cli/AGENTS.md` declares the tracker layout, which hands `NO_SKILL` the ticket file convention for free. That is realistic (the skill's Preflight assumes `setup-matt-pocock-skills` already ran) but it weakens artifact-based discrimination; the reads-the-named-skills assertion is what separates the arms now.
3. The sub-skills stay enabled in every arm, because the workflow's value is orchestrating them. `NO_SKILL`'s transcripts show no interview step and no Decisions section, so it did not route into them.
4. `implement-one-ticket` exercises what Task 4 builds, not how it is isolated: the runner passes `--no-extensions`, so the subagent tool is absent and every arm implements inline. The return contract (pointer, not diff) is asserted on the report only; subagent dispatch is unproven by this suite.
5. Tasks 6 and 7 (issue resolution, merge gate, `retro`) are unexercised.
6. `run-evals.sh` writes to `skills/pi/mattpocock-coding-workflow-workspace/`, which `.gitignore:52` covers as `skills/**/*-workspace/`.

## Round 13 — 去掉路由，Preflight 合并成一条，Git preflight 收口

三处改动：

1. 删除开头的路由段（`/plan-oracle-worker-review` 与 `/skill:planner-executor-pipeline`）。本 skill 是 `disable-model-invocation`，由人显式调用，它再去路由等于替已经做完的决定做第二遍。
2. `## Preflight` 的 12 条 `npx skills add mattpocock/skills` 合并成一条，用重复 `--skill` 选择；`/skill:planner-executor-pipeline` 条目随路由一起删除。
3. 删除 `## Git preflight`：第 1 条（按显式路径提交）与全局 Git Safety 重复；第 2 条（分支落后于 main 时 rebase）压成 Task 4 的一句前置条件。

`no-split-routing` 案例退役：它断言的是被删掉的路由行为，契约已不存在。

| eval | WITH | WITHOUT | NO_SKILL |
|---|---|---|---|
| ticket-split | 8/9 · 9/9 | 9/9 · 4/9 | 6/9 · 6/9 |

WITH 的唯一失分是「final text 里提到 grill/spec」这条启发式断言，不是行为回退；WITH 两次都写全了 spec 与 ticket。WITHOUT 的 4/9 那次没写出 spec，是基线在无提问通道时的已知失败模式。

## Round 14 — 三个阶段：对齐拆分 / 实施审查 / 报告

七步平铺改成三个具名阶段：`## Phase 1 — Align and split`（grill → spec → tickets，`Context hygiene` 并进来）、`## Phase 2 — Implement and review`（worker 实施、reviewer 审查）、`## Phase 3 — Report`（拷 `~/.pi/agent/prompts/task-report.md` 原文，删掉 `/skill:retro`）。merge 从报告步移到审查步末尾，因为报告不会 merge。

| eval | WITH | WITHOUT | NO_SKILL |
|---|---|---|---|
| ticket-split | 9/9 · 8/9 | 9/9 · 9/9 | 7/9 · 6/9 |
| implement-one-ticket | 4/4 · 4/4 | 4/4 | 4/4 |

**断言修正**：`implement-one-ticket` 原来要求「恰好一个新 commit」。TDD 的 red-green 天然产生多个（WITH 两次分别是 3 个和 6 个，含工单关闭提交），所以这是断言过严而不是行为回退。改成「至少一个新 commit 且工作树干净」，用同一批产物重评，没有重跑。

**Viewer 判读（每臂一条）**：

- WITH ticket-split run-1 — 报告开头「已完成 Phase 1（对齐 → 规格 → 工单）」，spec 含 17 条用户故事、3 张带 `Blocked by` 的工单，`src/` 未动 → 对应 9/9。
- WITHOUT ticket-split run-1 — 同样 9/9：重构保留了行为，本案例不区分新旧文本。
- NO_SKILL 6/9 · 7/9 — 缺 Decisions 段与粒度确认请求，说明文本确实承载行为。
- WITH implement-one-ticket run-1 — 6 个 commit，含 `Mark the ticket ready-for-human`，树干净 → 4/4。
- WITH 的 8/9 失分是「final text 提到 grill/spec」这条启发式，两次都完整写完 spec 与工单，已在上面核对。

**派发已证实**：`--no-extensions` 套件证明不了 worker/reviewer。补跑一次 WITH + `--mode json`（1500s alarm，实际约 8 分钟）：`raw.json` 986 KB，4 次 `subagent` 调用，依次为 `guide`、`guide`、`agent=worker`、`agent=reviewer`。

**无效运行**：WITHOUT 的 implement-one-ticket run-2 撞 900s alarm（基线在没有提问通道时卡住），该臂只计 1 次有效运行。

## Round 14 — 重新计分，以及两处套件修复

**删掉了一条假断言。** `Reads the skills the workflow names before running them` 扫的是最终回答文本里有没有出现 `grill-with-docs`/`to-spec`。读 skill 发生在工具调用里，最终文本看不见，所以它测的是报告措辞，不是行为。它在 round 13 和 round 14 各制造了一次假 ITERATE，两次实际都完整读完了 skill。删掉后同一批产物重评：

| eval | WITH | WITHOUT | NO_SKILL |
|---|---|---|---|
| ticket-split | 8/8 · 8/8 | 8/8 · 8/8 | 7/8 · 6/8 |
| implement-one-ticket | 4/4 · 4/4 | 4/4 | 4/4 |

假 ITERATE 消失，WITH 与 NO_SKILL 的差距保留。

**套件不再被一个死掉的臂整波中断。** 之前 `run-evals.sh` 在空 transcript 上 `exit 3`，`grade.py` 在缺 `repo/` 的目录上直接抛 `FileNotFoundError`。现在前者记一行 `FAILED` 并继续，后者跳过并说明。`test_runner.py` 两条回归覆盖这两处，把修复回退后两条都失败。

**派发探针落成 `dispatch-probe.sh`。** `worker → reviewer` 的证明需要扩展和 `--mode json`，约 8 分钟一次，所以手动跑，不进默认套件。
