---
name: agent-deps
description: Cross-agent third-party dependency scanner covering Claude Code plugins, Codex plugins, PI extensions, OpenClaw ClawHub skills, `skills` CLI skills, and standalone CLI tools (headroom, rtk, etc). Reports what's installed, whether a newer upstream version exists, and the exact native update command to run — read-only, never installs or updates anything itself. Use when the user asks to check for updates across their AI agent ecosystem, wants to know if any installed dependency is outdated, or says things like "帮我看看有没有插件/skill 更新", "跨 agent 检查依赖版本", or "anything to update?". Also supports managing standalone CLI tools via --add / --remove / --list-standalone.
disable-model-invocation: true
---

# agent-deps

跨 Claude Code / Codex CLI / PI / OpenClaw / `skills` CLI / standalone CLI 工具，扫描所有 AI agent 生态第三方依赖的版本状态。只读——只报告，不执行任何安装或更新动作。

## 运行方式

```bash
python3 scripts/agent_deps.py            # 扫描全部 6 个来源，默认只输出"待更新"报告
python3 scripts/agent_deps.py --all      # 完整明细表：每条依赖单独一行，不分组不过滤
python3 scripts/agent_deps.py --json     # 机器可读输出（含全部字段，如 skills-cli 的 source_group）
python3 scripts/agent_deps.py --agent standalone   # 只扫描一个来源
```

默认输出直接展示给用户即可，不需要额外加工：一张"待更新"表（只列有更新的依赖，附可直接复制执行的原生更新命令）；skills-cli 部分按来源分组列出待更新的技能名方便阅读，但更新命令统一是一条 `npx skills@latest update -g -y`——这条命令本身会检查所有来源的所有技能、只动真正落后的，不需要也不该按来源拼技能名列表。若有技能在作者仓库里被直接删除（`skills` CLI 在非交互环境下不会自动清理，见下文），另起一段"远端已删除"清单，给出对应的 `npx skills@latest remove <name...> -g -y`。其余"已最新/未知/需重装"只给数量，不逐条铺开。要看完整明细用 `--all`。用户要不要真的执行任何命令，由他自己决定——不要代为运行。

`--json` 输出里 `unavailable_agents` 和"某个来源在 `dependencies` 里一条都没有"是两码事，跟用户说明时别混为一谈：前者是这个来源根本探测不到（CLI 不可用，或 `skills-cli` 的 lockfile 不存在）；后者是探测正常，只是没有符合条件的第三方依赖（比如当前没装任何 codex plugin）——不是"没扫到"。

## Standalone CLI 工具管理

standalone 来源通过 `scripts/standalone.yaml` 声明式维护一份清单，列出要追踪的独立 CLI 工具及其安装方式。每次正常扫描时，脚本根据清单逐一探测当前版本并查上游。

```bash
python3 scripts/agent_deps.py --add rtk         # 自动探测安装方式并加入清单
python3 scripts/agent_deps.py --remove rtk      # 从清单中移除
python3 scripts/agent_deps.py --list-standalone  # 列出当前追踪的工具
```

`--add` 会自动探测工具的安装方式（brew / uv tool / pipx / npm global / pip），尽量少让用户填。探测失败时会有 warning，需要手动补 `standalone.yaml` 里的 `source` 和 `update_cmd`。

## 六个来源分别在查什么

每个来源的"已安装列表"永远来自它自己的原生命令或状态文件，脚本不会、也不应该维护一份写死的插件/skill 清单——列表本来就会随时增减：

- **Claude Code**：`claude plugin list --json`，覆盖所有 marketplace 安装的 plugin。当前版本优先取 `installPath` 末尾目录名（如 `.../claude-hud/0.6.0`），因为 `version` 字段在更新后可能滞后。更新命令用完整 ID（`name@marketplace`），因为简名在某些 marketplace 上找不到。仓库地址优先读插件自己的 `.claude-plugin/plugin.json` 的 `repository` 字段；没有就试同目录下其他 agent 的 manifest（`.devin-plugin`/`.codex-plugin` 等——同一插件常给多个 agent 各发一份 manifest，字段完整度不一样）；都没有就查 `~/.claude/plugins/known_marketplaces.json`（Claude Code 自己的 marketplace→仓库注册表），走"查上游版本的优先级"第 4 条兜底。
- **Codex**：`codex plugin list --json --available`，只看 `installed` 里的条目
- **PI**：`pi list`，只看 `npm:` 前缀的扩展（PI 扩展就是走 npm 装的，不是别的机制）
- **OpenClaw**：`openclaw skills list --json --verbose` 只用来取 `workspaceDir`/`managedSkillsDir` 这两个目录路径；真正判断"这是不是 ClawHub 装的"，要去每个 skill 目录下找 `.clawhub/origin.json` 标记文件——它报告的 `source` 字段（`openclaw-workspace`/`openclaw-bundled`/...）并不可靠，同一个真·ClawHub 装的 skill 也可能报成 `openclaw-workspace`，按 `source=="clawhub"` 过滤会把它们全部漏掉。`origin.json` 里的 `slug`/`installedVersion`/`ownerHandle` 就是当前版本和归属。latest 版本靠 `openclaw skills verify <ref> --tag latest` 查（一手 CLI 命令，不是裸 HTTP API；忽略它的进程退出码——遇到未签名等风险提示时退出码非 0，但仍会打印出正确的 version JSON）。这条调用本身常态耗时 ~20s（每次都会先跑一遍状态迁移检查），所以超时设了 35s 并带一次重试，不然会被误判成"未知"。`ref` 取法要和 openclaw 内部的追踪方式对齐：有 `ownerHandle` 用 `@owner/slug`（此时 `update_cmd` 也用这个 ref）；没有则查询用裸 `slug`，但 `update_cmd` 仍 fallback 到 `openclaw skills update --all`（openclaw 的 update 命令本身只接受 `@owner/slug` 形式，不接受裸 slug）。本地 origin.json 与 lockfile 不一致这类情况会标成独立的"需重装"状态，而不是笼统的未知——这是需要 `openclaw skills install` 重装才能解决的具体问题，不是版本滞后；只有真正查询失败（网络问题等）才标未知。另外跳过 `.claude/worktrees/` 下的子目录避免重复扫描。
- **`skills` CLI**（`npx skills@latest`）：读 `~/.agents/.skill-lock.json`。这是个独立于以上 agent 的跨 agent skill 包管理器（装一次，同时 symlink 进 Claude Code/OpenClaw/Codex 等所有 agent 的 skills 目录），常见来源是 `mattpocock/skills`、`vercel-labs/skills` 这类 GitHub 仓库。只跟踪 `sourceType=="github"` 的条目——本地自写的 skill（比如 GSD 落在这个目录下的文件）在 lockfile 里没有这个字段，天然被排除，不用额外判断。版本靠内容 hash 追踪，没有语义化版本号——按 `skillPath` 反推出源仓库里的文件夹路径，走"查上游版本的优先级"第 4 条的 commit-date 兜底判断新旧（仓库的 release tag 是整仓发布粒度，判断不了单个 skill 有没有改，别用）。更新命令统一是 `npx skills@latest update -g -y`（不带技能名，一次查全部来源，自动跳过已最新的）。作者把某个 skill 从仓库删掉时，那次删除本身也是一次 touch 到该路径的 commit，commit-date 兜底光看日期分不出"内容变了"和"没了"——所以兜底命中"有更新"之前会多查一次这条路径在仓库里是否还存在，不存在就标 `deleted_upstream`，更新命令换成 `npx skills@latest remove <name> -g -y`。这类依赖不会被自动清理：`skills` CLI 在非交互环境下无论加不加 `-y` 都会跳过删除确认（`-y` 只跳过范围选择的提示，删除确认没有对应的跳过开关）——已经验证过，不用再花时间"修" CLI 那一层，只能生成 remove 命令交给用户自己跑。`-g/--global` 必须显式带上：这些依赖全部来自 `~/.agents/.skill-lock.json`（home 目录，即 global scope），但 `-y` 只跳过范围选择的确认提示，范围本身仍按"当前目录是否像一个项目"自动判断——不带 `-g` 时如果恰好在某个项目目录里执行，命令会静默作用于项目 scope，对不上任何一个技能名，报"没有匹配"却看不出是范围错了（已实测复现：漏了 `-g`，10 个技能名全部提示 not found）。
- **Standalone CLI 工具**：读 `scripts/standalone.yaml` 清单，逐一调 `--version` 取当前版本，根据声明的 source 查上游（支持 github / npm / pypi / brew）。

OpenClaw 剩下的 `openclaw-bundled`（随 OpenClaw 核心一起发布，没有独立版本/更新入口）和真正的个人 workspace skill（没有 `.clawhub` 标记、用户自己写的），都不是"第三方、可独立追踪版本"的依赖，脚本已经过滤掉了。

同理，像 GSD（`get-shit-done` / `gsd-core`）这种跨 agent 自安装、自带更新入口（`/gsd-update`）的工具，也不归任何一个来源管，不在扫描范围内。

## 查上游版本的优先级

1. **本地 manifest 自描述优先**：Claude/Codex 的 plugin.json 里的 `repository` 字段就是这个插件实际的分发来源（marketplace 本来就是从那个仓库拉的），直接用。Standalone 工具从 standalone.yaml 的 `source` 字段读。
2. **PI 例外**：PI 扩展是从 npm 装的，永远用 npm 包名查 npm registry，**不要**去看 package.json 里的 `repository` 字段——那只是"源码放在哪"，GitHub 的 tag/release 经常滞后于实际发布到 npm 的版本，会给出错误的"最新版本"。
3. **两者都没有时才查 `scripts/lookaside.yaml`**：这张表只描述"去哪查"，不描述"装了什么"。
4. **仍然没有可比较版本时，查 commit-date 兜底**：查依赖来源路径在 GitHub 仓库里最后一次 commit 的时间，和本地安装/更新时间戳比较，晚于本地就是有更新——但先确认这条路径现在还存在（`gh api repos/{repo}/contents/{path}`）：删除本身也是一次 touch 到该路径的 commit，光看日期分不出"改了"和"没了"，路径已经不在了就标 `deleted_upstream`，不算"有更新"。只在前三步都拿不到可比较版本时触发（git hash、`unknown` 字面量、或从不变的占位符版本如 `1.0.0`）。**不要**用本地目录名 hash 去和仓库里的 git tree hash 比对——试过是错的：本地目录名其实是 marketplace 仓库在某次同步时的 commit hash（同一批同步的多个插件会共享同一个值），不是这个插件目录内容的 tree hash——commit hash 编码的是 parent/author/message/tree 指针，tree hash 编码的是目录当前内容，两种不同的哈希对象，字符串直接比较即使内容一致也不会相等，只是都恰好 12 位十六进制字符，长得像但比不了。以上 1-4 都拿不到结果才真的标"未知"，需要你自己去 `lookaside.yaml` 补一行（格式和例子见文件内注释）。对应到 `--json` 的 `source_origin` 字段：manifest / lookaside / commit-date。

所有查上游的网络/CLI 调用（`gh api`、`npm view`、`pip index versions`、`brew info`、`openclaw skills verify`）都带一次重试（0.5s 退避）——单次抖动不该被误判成查不到，那样会跟真正无源可查的依赖混在一起，看起来是同一种"未知"。

## 版本比较规则

当前版本和最新版本字符串完全相等时直接判"已最新"（覆盖非纯数字点分的版本号，如 `3.1.0-open`）。否则只有形如 `1.2.3` / `2026.7.1` 这种纯数字点分版本才能直接比较大小；git commit hash、字面量 `unknown`、或从不变的占位符版本这类不可比较的情况，不再直接判"未知"——走"查上游版本的优先级"第 4 条的 commit-date 兜底。上游查询彻底查不到（网络问题、仓库没有 release/tag、commit-date 也查不到、lookaside 里也没有）才真的标"未知"，不报错。