# git-secret-scan-hooks

基于 `core.hooksPath` 的机器级 Git 密钥扫描。`SKILL.md` 是 agent 执行的操作
workflow；本文件是给人类看的设计背景（也是想改设计时不至于改坏它的参考）。

## 它是什么

一个全局防护：在**每个**仓库的 commit/push 时运行 `git-secrets` → `gitleaks`
→ `betterleaks`，让泄露的 API key 或 token 无法在不触发扫描的情况下进入仓库。
每台机器安装一次，覆盖存量 + 未来所有仓库，零逐个仓库配置。

## 设计理念：链式调用，不是替换

- 仓库**自己**有 `.git/hooks/<同名 hook>` 时，全局 hook **链式调用**它：
  先跑全局扫描，再跑本地 hook，**两边都执行**，任一边非零退出都阻断本次
  commit/push。
- 所以「仓库有自己的 hooks」不是绕过：全局扫描在那些阶段照样生效，本地业务
  hooks 也照样跑。只有与全局同名的那 5 个阶段会这样；没有同名全局 hook 的
  自建 hook（`post-commit`、`pre-rebase` 等）在 `core.hooksPath` 下不会执行。
- 本地 hook 与全局 hook 逐字节相同时跳过（历史残留的自拷贝，否则会无限递归）。
- `pre-push` 的 ref 行 stdin 只能读一次：全局 hook 先缓冲到临时文件，再喂给
  扫描和本地 hook。
- 可选跳过本地 hooks（只跑全局）：`git config --global secret-scan-hooks.override true`。
- 预检诚实汇报：本地 `core.hooksPath` 覆盖是真绕过（⚠️）；仓库自带 hooks 是
  ℹ️（链式执行，两边都跑）。

## 架构

```
core.hooksPath → ~/.git-hooks-global/
├── pre-commit            三工具（暂存 diff）/ pre-commit 框架 → 本地 hook
├── pre-merge-commit      三工具（暂存 diff） → 本地 hook
├── commit-msg            git-secrets → 本地 hook
├── prepare-commit-msg    git-secrets → 本地 hook
└── pre-push              betterleaks/gitleaks（推送范围） → 本地 hook
```

每行都是「全局在前，本地在后」：全局扫描不会被本地 hook 跳过，本地 hook 也
不会被全局顶掉；任一非零即阻断。

- `core.hooksPath`（git 2.9+）优于 `init.templateDir`：后者只对新 clone 生效；
  前者对**存量 + 新建**仓库立即生效。
- `~/.git-hooks-global` 是**运行时副本**；本 skill 的 `scripts/` 是**源**。
  `setup-hooks.sh` 安装到稳定路径并用 `cmp` 校验；重跑即重新同步（单一事实源）。
- git 一旦设置 `core.hooksPath` 就会忽略仓库的 `.git/hooks`——全局 hook 会
  重新调用仓库本地 hook，所以本地 hooks 仍然运行。
- `scripts/test-hook-chaining.sh` 是链式契约的确定性回归测试（假 `$HOME`、假
  扫描器、临时仓库，无网络）：改任何 hook 后先跑它。

## 为什么不用 `pre-commit` 框架？

`pre-commit` 是**仓库级**的（提交 `.pre-commit-config.yaml` + 每人 `pre-commit
install`）——适合团队，但不适合"个人机器级防护覆盖无配置仓库"。两者共存：
用框架的仓库会通过全局 `pre-commit` hook 委托给它。

## 为什么三层扫描器？

| 工具 | 捕获 | 安装 |
|---|---|---|
| `git-secrets` | AWS 模式（`AKIA...`）、自定义正则 | brew · apt · source |
| `gitleaks` | 150+ provider + 熵检测 | brew · docker · `go install` · 二进制 |
| `betterleaks` | gitleaks 官方继任（Zach Rice）：token 校验、更快 | brew · dnf · docker · `go install` |

每行 hook 都有 `command -v` 守卫——缺工具时优雅降级，而不是阻塞提交。

## 平台

macOS 用 brew（确定性路径）。非 macOS / 无 brew：`setup-hooks.sh` 不猜安装
方式；它列出三个仓库并停下，由 AI 委派子代理按各仓库官方文档安装。非 brew
安装通常落在 `~/.local/bin` 或 Go 的 `GOPATH/bin`——hooks 的 `PATH` 已包含两者。

## 机器状态备忘

- 历史清理备份在 `/tmp/git-hooks-backup-*`（确认后可删）；旧 git-secrets
  模板在 `~/.git-templates*`。
- 仓库本地 `core.hooksPath` 覆盖是**唯一的绕过路径**——`--check` 会扫出这些，
  它们需要用户判断（lefthook/自定义 hooks）。仓库自带 hooks 不再是绕过：
  全局 hook 链式调用它们。
