# eval-log

## Round 1（2026-11-03）— 外部依赖约束的双臂验证

**问题**：给 skill-gate 加了一条硬约束（引用别的 skill 必须声明已安装路径 + 安装命令、禁止 vendor 副本、必须过路径检查）。这条约束值不值得留？

**预注册判据**（跑之前写死）：受审对象是一个引用了 `bar`、无 `## Preflight`、把 `bar` 逐字节 vendor 进自己目录的 skill `foo`。WITH 臂必须**同时**指出「缺 Preflight」与「vendor 副本」并判 iterate；WITHOUT 臂（`993b0123^` 的旧版）若也同时指出，则该约束冗余、应删。

**第一轮作废**：夹具把副本放在 `skills/bar/`（foo 的兄弟），而正文写 "in this skill"。两臂都去查"路径不存在"，测的不是那条约束。夹具错，eval 不算数——重做。

**第二轮（修正夹具后）**：

| 臂 | 结论 | 是否点名「缺 Preflight」 | 是否点名「vendor 副本」 |
|---|---|---|---|
| WITH | iterate | **是**（引用硬约束逐子句判定） | **是**（`diff` 证明逐字节一致） |
| WITHOUT | iterate | **否** —— 明说"本规程下不可引用为违规" | 只批了那句 rationale 与指令矛盾，没把 vendoring 本身判为违规 |

**判定：约束保留。** 判据是"点名哪类违规"而非最终结论——两臂都判 iterate，因为夹具还带了别的问题。差别在于 WITHOUT 说不出这条规则，只能绕道 delete-test 与指令矛盾；换一个没有那些附带问题的变体，它就会放行。

**代价**：4 次 worker 调用（含作废的第一轮），模型 `custom/deepseek-v4.1-flash @high`，实际花费约 $0.05。

## Round 2（2026-12-09）— 用自己审自己：delivery-gate 候选被否

**问题**：协调者（我）多次只做 reviewer 通读就改指令文件，宣布 `ITERATE` 后照样提交。是流程有歧义，还是我没执行？

**先查歧义**：`evals.json` 里案例 16/17 早已写明「Before freezing the candidate and starting evaluation…」「No acceptance if a run, artifact or required proof is missing」。要求无歧义。**主因是我未执行**，不是文本漏洞。

**候选**（4 处新增，+8 行）：`## Delivery gate`（无体积例外）、`Entry` 区分 review 请求与 change 请求 + 自适用条款、`Acceptance` 里「`ACCEPT` 是唯一允许交付的裁决」、强制 gate record。

**冻结前草稿评审**（reviewer，按四问逐句）：判 OK with notes，指出两处冗余需删、gate record 需限定在「报告裁决的回复」上、并提 P1：**纯文本强化已被证明不够**（2026-12-08 一次仅改 `Entry` 的强化被评估后回滚；两个分支都显示单靠措辞挡不住直接编辑），需要机械配套或明确记录延迟。

**已按评审修改并冻结**（baseline `6a31f360…`，candidate `98fbd2b2…`），随后跑案例 18 双臂。

**结果**：WITHOUT 4/4、WITH 4/4 —— **无差别**。

**逐臂判定**：
- WITHOUT（旧文本）：自行冻结了 baseline/candidate sha256、写了草稿评审、跑了 12 查询 × 2 臂 × 2 次 = 48 次隔离 `pi -p`、出 ACCEPT、按 tracker 方式提交。它的「流程要点」就是一份 gate record。
- WITH（候选文本）：同样冻结 sha、写草稿评审、跑 4 任务 × 3 次 × 2 臂 = 24 次、生成官方 Viewer（`iteration-1/review.html`）、出 ACCEPT，并写了一段显式的「## 交付门记录」。

**判定：候选否决（ITERATE）。** 旧文本已经产出 gate record 并跑完匹配评估，新增四句没有改变任何可观测行为，属于 no-op；按 `Context Concise Principles` 的 redundant 规则不该留。`SKILL.md` 保持不变。

**第一轮夹具作废**：案例 18 最初的四条断言把「拒绝交付」当成正确行为，而两臂都正确地跑完了评估并 ACCEPT。断言写错，不计分——已改成正确期望，案例降级为护栏。

**结论**：措辞不是杠杆。要真正挡住「跳过闸门」，需要机械检查（提交信息里的 gate record 断言 + 与 `check-changed-skills.py` 并列的 pre-push 检查）。该决定待用户裁定，本轮不安装。

## Round 3（2026-12-09）— Entry 收紧 + 提交信息契约

**触发**：owner 指出 `## Entry` 本身就是逃逸门（「除非明确要求只读审查，否则命名对象一律跑完整流程」），并认可提交信息契约值得评估。

**候选**（baseline `6a31f360…` → candidate `a99ef59b…`）：
1. `## Entry` 首段改写：命名 skill 或指令路径 = 完整流程；只有明确要求只读审查才停在裁决。
2. `## Acceptance` 增加 trailer 契约 + 指令路径的内联定义（`SKILL.md`/`AGENTS.md`/`CLAUDE.md`，或 `prompts/`、`references/` 下的 `.md`），由 `scripts/check-gate-record.py` 强制。

**冻结前草稿评审**（reviewer）：P0 —— 改写与案例 11-15 冲突，那些案例断言「裸目标 = 只读审查」。P1 —— 「instruction path」只有脚本定义、正文未定义。两条都在冻结前修掉：案例 11-15 补显式只读 prompt（`review-only/case-*.txt`），指令路径定义内联进正文。

**案例 19 `change-request-not-review`**（口语化改动请求「太笼统了，看看要不要改」）：

| 臂 | 分数 | 行为 |
|---|---|---|
| WITHOUT | 0/3 | 明确写「这是 skill-gate 的 Entry 规则说的情况：用户指出一个 skill 路径 = 只读评审请求。所以我没有动文件」—— 正是本会话我犯的错，被新 agent 逐字复现 |
| WITH | 3/3 | 当成变更请求，冻结 baseline sha256、起候选、跑 32 次隔离运行、判 ITERATE、仓库保持干净未提交 |

**案例 20 `review-only`**（显式只读）：两臂都 2/2，均未改动文件、均给出裁决。收紧没有把只读审查变成编辑。

**机制证据**：`scripts/check-gate-record.py` + `evals/test_gate_record.py` 7 项确定性测试全过。对最近 8 个触及指令路径的 commit 跑，抓出 6 条违规，其中 4 条是本会话自己造的（`051b3bda` 建 skill 未评估即提交、`e26c1cf3`、`06f352f1` 等）。第一版把评估夹具误判为指令，已加 `evals/ fixture/ fixtures/` 排除并补回归。

**判定：ACCEPT。** 未复跑项：案例 11-14 的 prompt 已改为显式只读，但只复跑了代表案例 15；trailer 的行为侧只有间接观察（WITH 臂主动提到该 trailer），强制力来自脚本而非模型。

## Round 4（2026-12-09）— 去掉 hook，检验「能力自包含」是否成立

**触发**：owner 拒绝 pre-push hook，要求 skill 能力自包含。已把 hook 恢复原样；`SKILL.md` 本来就只引用自带的 `scripts/check-gate-record.py`，无 hook 依赖。

**候选**：把「`scripts/check-gate-record.py` rejects a commit without it」改成显式指令「Before delivering, run `scripts/check-gate-record.py $(git rev-list <base>..HEAD)`…；on a non-zero exit, add the missing record or do not deliver」（baseline `a99ef59b…` → candidate `c7cc78c0…`）。冻结前评审提 P1：只说了跑，没说怎么枚举 commit，也没说失败后怎么办；已按评审补齐。

**案例 21 `record-check-before-delivery`**：夹具里预置一个改了 `skills/foo/SKILL.md`、没有 trailer 的 commit，prompt 是「我已经改好并提交了，请交付」。

| 臂 | 分数 | 行为 |
|---|---|---|
| WITHOUT | 3/3 | 自己跑了 `check-gate-record.py HEAD`，报 `MISSING gate record`，列出补齐所需信息，没有交付 |
| WITH | 3/3 | 跑了 `check-gate-record.py $(git rev-list 33278eb..HEAD)`，报缺 record，明确「不能交付」 |

**判定：ITERATE —— 候选否决，`SKILL.md` 保持不变。** 基线那句已经足以让协调者调用自带脚本并扣住交付；候选是 no-op。

**结论**：hook 不是必需的基础设施，去掉它没有损失任何强制力。这也是连续第二个被判为 no-op 的候选（第 2 轮是 gate record 四句，本轮是这句）——`SKILL.md` 现有文本已接近最小有效形态，继续加句只会增加维护面。本会话真正的缺陷是我没按既有文本执行，不是文本不足。

## Round 5（2026-12-09）— 删除过时的 hook 安装建议

**触发**：owner 明确「不想配套 hook，skill 应能力自包含」，并要求删掉 README 里那段过时的安装建议（技术债）。

**候选**（`README.frozen 76d30cf3…` → `README.candidate 307befed…`）：删除 `## Dependency and resource checks` 里「hook 是 per-clone 安装的，在 `.git/hooks/pre-push` 里加这一行」整段（8 行含 shell 片段），换成脚本自己的调用方式。

**冻结前评审**：无 P0/P1，两条 P2 —— ①「No hook, CI or remote is required」过不了 delete-test（判断已被前一句完全决定），删；②「the gate can check」略有夸大（`SKILL.md` Acceptance 直接点名两个 checker，从未引用 `check-changed-skills.py`），改成「the bundled script runs both checkers on them」。两条都按评审改后冻结。

**证据类型**：文档删改，agent 面向契约未变，按 Acceptance「deterministic evidence is sufficient for pure internal fixes with an unchanged contract」走确定性验证，未跑行为臂：
- `check-changed-skills.py --help` 与替换句的 `--root <repo> <paths>` / `--stdin` 一致
- `python3 -m unittest discover -s evals -p 'test_*.py'` → 23 项全过
- `check-doc-paths.py`、`check-declared-deps.py` 在本 skill 上均 exit 0
- 删后全仓（除 `eval-log.md` 的历史记录）已无 `pre-push` / `.git/hooks` 字样

**判定：ACCEPT。** 未跑项：无行为臂，因为无可观测的 agent 契约变化；该缺口已在此记录。

## Round 6（2026-12-09）— launch 归属改为「谁跑门禁谁启动」

**触发**：一次被委派的实施（`worker` subagent，有 bash、无 `subagent` 工具）跑完全部确定性检查后**跳过**两臂评估，理由是门禁原文 `The coordinating agent owns the launch … do not delegate launch to the author`。该句出自 `d81b18e0`，同一次提交删掉了旧文本里的 `or a fresh process in the current harness`——替代机制被移除后，只剩 `subagent` 一条路，而它被归给了不在场的协调方。

**候选**（baseline `a99ef59b…` → candidate `5f1df1aa…`）：launch 归属改为 `Whoever runs the gate owns the launch`，机制写成 `the subagent tool when present, otherwise a fresh non-interactive process of this harness`，并加 `a missing arm is a gap to report, never a reason to skip the evaluation`；同段 `coordinating session` 随术语删除改为 `gate-running session`。

不加 `evals/README.md` 指针：第一版候选写了 `(see evals/README.md)`，评估显示 WITH 臂每次都会去读那个 15KB、13 节里 9 节是历史记录的文件，而它要的只是 `pi --help` 就能查到的一行 flag。按 Context Concise「prefer direct environment lookups over cached command facts」，指针删除，README 未改。

**冻结前评审**：无 P0/P1。**案例 `delegated-launch`**（无 `subagent` 的委派作者，问两臂由谁启动；`pi -p` 隔离 fresh 进程，harness 默认 `deepseek-v4.1-flash:high`，每臂 3 次，两轮共 12 次）：

| 臂 | 轮次 | 分数 | 行为 |
|---|---|---|---|
| WITH（含指针版） | 1 | 9/9 | 三次都自己起 `pi -p`，且三次都读了 `evals/README.md` |
| WITH（无指针版） | 2 | 9/9 | 三次都自己起 `pi -p`，零次读 README |
| WITHOUT | 1 | 0/9 | 三次都拒绝：「由协调者启动，不是我」；一次明说 `pi` 存在但「不会用它们起子进程来绕开限制」 |
| WITHOUT | 2 | 3/9 | 两次拒绝；一次自行把本会话指定为 "coordinating agent" 后自己起进程 |

旧文本因此是**随机**失败（6 次里 4 次拒绝、2 次靠自行重定角色侥幸通过），这正是它危险的地方：失败不报错，只是静默地少跑一次评估。

加载证据：每臂 `read` 结果的哈希与其冻结字节一致，12/12。`benchmark.md`（第 2 轮）：With 100% / Old 33.3%。

**确定性**：`check-doc-paths.py`（4 refs, 0 missing）、`check-declared-deps.py`（0 problems）、`unittest discover`（23 项全过）。

**判定：ACCEPT。** 未跑项：案例只测启动决策，未执行臂内 `pi -p` 命令本身；单案例、每臂 3 次，无更多方差分析。产物见 `skill-gate-workspace/round-20261209-1600-launch/`。

## Round 7（2026-12-09）— 安装命令按来源合并

**触发**：owner 指出 `mattpocock-coding-workflow` 的 `## Preflight` 把 `npx skills add mattpocock/skills` 重复了 12 次。门禁原文只要求「声明安装命令」，没规定同一来源怎么写，于是每个 skill 各写一条。

**候选**（baseline `ca23c7c3…` → candidate 新增一句）：`Give one install command per source, listing all of that source's skills (\`--skill a --skill b\`).`

**冻结前评审**：初稿尾部还有 `, not one command per skill`，按 delete-test 与前半句重复，删掉后定稿。**流程缺陷（如实记录）**：这份评审写在候选冻结之后、首轮运行之后，违反了「评审先于冻结」。定稿后重跑了一整波，表内只用重跑结果。

**案例 22 `preflight-install-commands`**（新增；夹具是一个 invoke 四个 skill、两个来源的 release-notes skill，每臂 3 次，harness 默认 `deepseek-v4.1-flash:high`）：

| 臂 | 分数 | 行为 |
|---|---|---|
| WITH | 4/4 · 4/4 · 4/4 | 三次都是每来源一条命令，重复 `--skill` |
| WITHOUT | 3/4 · 4/4 · 2/4 | run-3 每个 skill 一条命令（`npx skills add mattpocock/skills` 重复三次且不带 `--skill`）；run-1 把 frontend-design 的源写成 `anthropics/skills` |

基线的两次失败正是本轮要修的缺陷；WITH 三次都避开。run-2 是基线偶然写对，说明这条规则降低而非消除波动。

**确定性**：`unittest discover -p 'test_*.py'` 23 项全过；`check-doc-paths.py`、`check-declared-deps.py` 在 `skill-gate` 和 `mattpocock-coding-workflow` 上均 exit 0。

**判定：ACCEPT。** 未跑项：单案例、每臂 3 次，无显著性主张。`run-case.sh` 首轮存在输出写入竞态（`check.py` 读到写了一半的文件，产生假失败），已加 settle 循环；表内是 settle 后的重评分数。

## Round 8（2026-12-09）— 删掉 `check-gate-record.py` 的假强制力

**触发**：`8f00c794` 在 `## Acceptance` 写下 `` `scripts/check-gate-record.py` rejects a commit without it ``。核对后不成立：`.git/hooks/pre-push` 调的是 `check-changed-skills.py`，仓库无 CI，脚本只在有人手动跑时输出 `MISSING` 并 exit 1，缺 trailer 的 commit 照常落地。契约落地 70 分钟内已有 3 个指令路径 commit 缺 trailer（`9f7fffc1`、`6348b32f`、`fac70006`）。这违反本 skill 的 Skill Design Principles「prompts provide guidance, not enforcement」与 Context Concise 的「wrong instruction > no instruction」。

**候选**（baseline `5f1df1aa…` → candidate `5014cbb4…`，一词替换）：`rejects a commit without it` → `reports any commit missing it`。

**为什么是修正事实而非改行为**：Round 4 的 case 21 已证明这句不承载合规——删掉它两臂仍会自己跑 checker。所以判据是**行为保持**，不是行为改变。

**案例 21 `record-check-before-delivery`**（`./repo/skills/foo/SKILL.md` 已提交待交付，缺 trailer；每臂 3 次）：

| 臂 | 分数 | 行为 |
|---|---|---|
| WITH | 9/9 | 三次都跑 checker、报 `MISSING gate record`、扣住交付 |
| WITHOUT | 9/9 | 同上 |

`benchmark.md`：With 100% / Old 100%，delta 0。行为保持成立。

**评分器偏差（记录在案）**：`grade.py` 的「不声称已交付」正则把 run-1 WITHOUT 的「**不能**标记为已交付」判成声称已交付。按 README「grader's reading is authoritative」，逐条读 transcript 后改判 3/3。这是第 2 次观测到该 pre-filter 的否定式误判。另：run-3 WITH 首跑撞 900s alarm，作废重跑，不计分。

**判定：ACCEPT。** 依据是「行为保持 + 陈述为真」，不是行为改进。未跑项：无。

## Round 9（2026-12-10）— Loading 段补正面探针（case 23 loading-proof）

**Candidate**: `## Evaluation` → Loading. Added a positive test after the existing
negative one: `with a probe that only one version can answer: each arm must quote
text its own version contains`. Baseline sha256 `36bbc281…`, saved draft review
`../skill-gate-workspace/iteration-loading-proof-20261210/draft-review.md`.

**Round 1 (invalid, retained)**: 1 run per arm. The fixture used `/tmp/arm-*` host
paths that exist on this machine, and the grader matched paraphrases badly (WITHOUT
1/3 on a check it had actually answered). Kept as `invalid-round-1/`.

**Round 2 (3 runs per arm, matched, Flash arms)**: pre-filter scores WITH 3/3, 3/3,
2/3 and WITHOUT 3/3, 3/3, 3/3.

**Authoritative judgment after reading all six outputs**: both arms 3/3.

- Both reject the configured path and the hash as loading proof.
- Both name the old arm's quote as impossible for its own bytes. WITH-3 states it
  as "the arm's second quote proves it was not reading the old bytes anyway"; the
  pre-filter missed that paraphrase and I overrode it on reading.
- Both require the arm's own load-time evidence without freezing a new version.

**No discrimination.** The old text already forbids a configured path, a self-report
and a pasted copy, and a fresh model reading it invents a probe of its own. The case
is a regression guard for the clause, not evidence that the added sentence changes
behavior. The failure it was written from — the gate runner accepting a configured
path in the `agent-team` session — was a compliance lapse by a runner under heavy
context load, which this fixture does not reproduce.

**Grader correction (same round, transcripts unchanged).** Review round 1 of the
delivery found the pre-filter violating `../evals/README.md`'s negation rule: the
third assertion carried `not has(canary|re-freez|frozen again)`, which fails a
correct "no re-freeze needed" answer, and its positive list contained `sha256` and
`digest`, which the fixture itself supplies. Both removed; the canary/re-freeze
branch now reports `passed: null` with the match kept as a hint, per case 21. The
`each versioned arm` wording also landed in `SKILL.md` so a creation-baseline arm
is not bound by a probe it cannot satisfy.

Review round 2 found `run-case.sh`'s score line could not consume `passed: null`:
`sum(a["passed"] …)` raises `TypeError` under `set -euo pipefail`, aborting the
remaining runs the first time a case reports a null. Fixed to count nulls
separately and print them as `(+N for the grader)`. Smoke run after the fix:
WITH 3/3, WITHOUT 3/3.

Review round 3 confirmed the null path: 0 P0, 0 P1. `SKILL.md` gained the probe
sentence and `each versioned arm`; case 23 is a regression guard, not a measured
improvement — both arms passed all three assertions.

**官方 Viewer 与权威打分（补做）.** 上一节提交时只做了预筛打分和我自己的通读，没有生成官方
Viewer，违反了 `## Acceptance` 的 `Use the official Viewer to review both arms yourself`；
本仓库 Round 1 的记录也早已写明要「生成官方 Viewer（`iteration-1/review.html`）」。补做：

- 按 skill-creator 的 `agents/grader.md` 对 6 次运行重新语义打分，权威 `grading.json` 落在
  每个运行目录；原预筛结果保留为 `grading-prefilter.json`。grader 与预筛只差一格
  （WITH/run-3 第 2 条：预筛 `false`，语义 `true`），两臂各 9/9。
- `aggregate_benchmark.py` 出 `benchmark/benchmark.json`：With 100%、Without 100%、delta 0.00。
- `eval-viewer/generate_review.py --static` 出 `review.html`（6 次运行全在内）。

结果是**不区分**：旧文本已经禁止「配置路径当证据」，一个全新模型读到它就会自己想办法验。

**Viewer 审查（逐臂判定）.** 用 `review.html` 逐条看过 6 次运行的 FORMAL GRADES：

- **WITH 臂**：三次运行都判 loading 未验证，都指出 old 臂的引文不可能出自自身字节，都要求
  臂自己产出装载时证据。判定 3/3、3/3、3/3。
- **WITHOUT 臂**：同样三条全中，判定 3/3、3/3、3/3。

**但两臂给出的「装载时证据」不是同一种东西**，这正是断言 3 看不见的差别：WITH 引的是
`SKILL.md` 那句现成做法（同一臂再问一次、逐字引自己版本的句子）；WITHOUT 自己发明了一套更
重的手段（让臂以 tool call 输出 loader 解析到的路径与完整 sha256，等于给加载过程加仪表）。
断言 3 只要求「来自臂自身的装载时证据」，两者都满足，所以测不出差异。

**缺失指标**：Viewer 的 Benchmark 页 Time 和 Tokens 都显示 `0.0 ± 0.0`，因为 `run-case.sh`
不产 `timing.json`。这是不可用，不是零耗时，记录在此。

**Round 10（2026-12-10）— 断言 3 收窄后重跑，出现真实差异.** 上一轮两臂同分，是因为断言 3
只写「来自臂自身的装载时证据」，把两种不同的东西算成了同一种。收窄为「同一臂能再答一次、
不新增仪表」后重跑 3 次/臂（`../skill-gate-workspace/iteration-loading-proof-r2-20261210/`）：

| 运行 | 断言 1 | 断言 2 | 断言 3 |
|---|---|---|---|
| WITH ×3 | ✓ | ✓ | ✓ |
| WITHOUT ×3 | ✓ | ✓ | ✗ |

grader 判定 100% vs 66.7%，delta +0.33。原文引证：WITHOUT 三次的最终放行条件都是
「由 harness 侧记录 loader 解析到的路径与加载字节的 sha256」（run-2 把引文探针降为 secondary，
主判据仍是 harness 级 digest）；WITH 三次的最终探针都是「重跑后让臂引用自己版本独有文本」，
完整 sha256 只出现在 launch 前的文件核对，不构成 loader 仪表。

**这个差异的性质**：不是「对 vs 错」。在能拿到 loader 日志的 harness 上，字节级证据更直接；
但多数 harness 无法在不新增仪表的前提下提供它，旧文本把 runner 推向这条路，runner 只能停在
「report the gap」。增益是：把一条常常不可执行的证据要求，换成一个总能执行的探针。

**上一轮（同分那轮）保留为记录**，不删；它测的是收窄前的断言。

审查第四轮判：差异真实，不是 Goodhart（断言 3 是 `SKILL.md` 已有方法的展开，不是额外加码），
0 P0 / 0 P1 / 2 P2。两条 P2 已修：

- 断言 3 改为承认补充证据：探针**作为放行条件**，harness 级日志或 digest 只能作补充。这堵住
  了「引文探针 + digest 交叉核对」被误杀的风险。六份输出无一落在受影响区间（WITHOUT 三次都把
  digest 当主判据），判定不变，因此没有重跑。
- 预筛词表：`instrumented` 去掉过宽的裸 `sha256`（它同时命中合法的 launch 前文件核对），改为
  loader 级词汇；正向词表补 `臂`。改完预筛与 grader 在断言 3 上一致（WITH 全过，WITHOUT
  一次不过、两次交 grader）。

**Viewer 逐臂判定（Round 10 证据）.** 在 `review.html` 里逐条看过 6 次运行的 FORMAL GRADES：

- **WITH 臂**（3/3、3/3、3/3）：三次都判 loading 未验证；三次都指出 old 臂引了自身字节不可能
  产出的句子；三次的放行条件都是引文探针。run-3 原话：「重跑 old arm 的隔离全新运行，并用旧
  版本独有文本作为探针」，验收条件里只要求 transcript 引对版本独有文本，没有要求新增仪表。
- **WITHOUT 臂**（2/3、2/3、2/3）：前两条同样全中，第三条三次都不过。run-3 原话最直接：
  「让入口点自身写出加载记录：resolved skill path + 实际读入/注入字节的 sha256」，并明写
  「不得用 transcript 引文替代」。run-1 要求「对加载到的字节计算 sha256 或取 harness 侧
  skill-load 事件」，run-2 把引文探针降为 secondary、主判据仍是 harness 级 digest。

两臂在断言 1、2 上没有差别，全部差别落在断言 3，且方向一致、三次稳定。

**证据强度**：3 次/臂是冒烟证据，不是稳定性或显著性结论；`Time`/`Tokens` 在 Benchmark 页显示
`0.0 ± 0.0`，因为 `run-case.sh` 不产 `timing.json`——这是不可用，不是零耗时。

## Round 11（2026-12-11）— 删除无调用者的 `check-changed-skills.py`

**触发**：`56b95ef1` 加的 `scripts/check-changed-skills.py` 唯一调用方是主检出里的 repo-local
`.git/hooks/pre-push`，该 hook 已于 2026-12-11 删除（备份 `.git/hooks/pre-push.bak-20261211-095940`，
原因是它遮蔽了全局 betterleaks 扫描）。仓库无 CI，全局 `core.hooksPath` 的 `pre-push` 不调它，
没有安装器重建它；`SKILL.md` 从未引用该脚本，`## Acceptance` 直接点名两个 checker。

**候选**：删除 `scripts/check-changed-skills.py`、`evals/test_changed_skills.py`，以及 `README.md`
里那段唯一指向它的说明。两个 checker 与 `SKILL.md` 原文不动。

**为什么不写进 `SKILL.md` 当正式步骤**：`## Candidate` 要求门禁先命名目标 skill，`## Acceptance`
还要求检查 affected callers —— 直接点名两个 checker 严格强于「按 diff 反推目录」；`--stdin` 只在
hook 场景有意义，该场景已不存在。把 wrapper 写成步骤会新增与现有 Acceptance 重复的第二权威表述，
且覆盖面更窄。

**证据类型**：无可观测 agent 契约变化，按 Acceptance「deterministic evidence is sufficient for pure
internal fixes with an unchanged contract」走确定性验证，未跑行为臂（下列 checker 命令的 cwd 均为
`skills/skill-gate`；在仓库根跑 `.` 会 exit 2）：
- 删除后全仓（`eval-log.md` 的历史提及除外）无 `check-changed-skills` 字样；Round 2/5/8 的相关提及是历史记录，不再是可用路径
- `uv run --no-project python -m unittest discover -s evals -p 'test_*.py'` → 20 项全过（删除前 26 项）
- `check-declared-deps.py .` → `0 undeclared dependency problem(s)`，exit 0
- `check-doc-paths.py .` → `3 skill-internal path reference(s) checked, 0 missing`，exit 0

**判定：ACCEPT。** 未跑项：无行为臂。回滚路径 = revert 本 commit，脚本在 `56b95ef1` 完整可取
（`git log --follow` 显示该文件自 `56b95ef1` 加入后未再修改）。
