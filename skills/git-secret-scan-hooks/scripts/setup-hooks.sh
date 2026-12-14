#!/usr/bin/env bash
# setup-hooks.sh — 全局密钥扫描 git hooks (core.hooksPath) 安装器
# 用法:
#   bash setup-hooks.sh            # 安装 (含前置预检)
#   bash setup-hooks.sh --check    # 只读预检, 不改动
#   bash setup-hooks.sh --help     # 用法
# 前置: 安装路径说明 — macOS 用 brew 自动装三工具; 非 macOS/无 brew 时
#   脚本停止并给出三工具 repo, 由 AI (或用户) 委派子代理读 README 完成安装后重跑。
#   本脚本与 hooks 文件在同一目录 (或经 symlink 调用)。
set -euo pipefail

# 解析脚本真实位置 (兼容 symlink/alias 调用; BSD readlink 无 -f, 自实现解析)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
# 若经 symlink 调用, 解析到真实源
if [ -L "${BASH_SOURCE[0]:-$0}" ]; then
  _target="$(readlink "${BASH_SOURCE[0]:-$0}")"
  case "$_target" in /*) SCRIPT_DIR="$(cd "$(dirname "$_target")" && pwd)" ;; *) SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_DIR/$_target")" && pwd)" ;; esac
fi

INSTALL_DIR="${HOME}/.git-hooks-global"
HOOKS=(pre-commit pre-merge-commit commit-msg prepare-commit-msg pre-push)

usage() {
  echo "用法: bash setup-hooks.sh [--check [路径...]] [--help]"
  echo "  (无参数)     安装: 装工具(macOS brew) + 拷贝 hooks 到 $INSTALL_DIR + 设置全局 core.hooksPath"
  echo "  --check [路径...]  只读预检(默认当前目录): 报告全局状态 + 扫描给定路径下的仓库"
  echo "                  (仓库本地 hooks 会被链式调用, 与全局扫描并存; 真正绕过全局的是仓库本地 core.hooksPath 覆盖)"
  echo "  非 macOS/无 brew 平台: 脚本不猜安装方式, 会列出三工具 repo 并停下,"
  echo "    由 AI 委派并发子代理读各 repo README 安装, 装完重跑本脚本即可。"
}

# ---------- 预检: 只读, 报告全局状态 + 扫描目标路径下的仓库 ----------
# 注意 git 语义: 全局 core.hooksPath 会让 git 忽略仓库本地 .git/hooks——
# 但本 skill 的全局 hook 会手动链式调用本地 hook: 先跑全局扫描, 再跑本地 hook,
# 任一失败则阻断。所以本地 hooks 不会被架空; 真正绕过全局的只有仓库本地
# core.hooksPath 覆盖。
check_local_hooks() {
  echo "==> 预检: 全局状态 + 目标仓库扫描 (只读)"
  local found=0

  # 全局状态
  echo "  全局 core.hooksPath: $(git config --global --get core.hooksPath || echo '(未设置)') (指向 $INSTALL_DIR 即受保护)"
  local has=1
  command -v gitleaks    >/dev/null 2>&1 || { echo "    ⚠️  gitleaks 未安装"; has=0; }
  command -v betterleaks >/dev/null 2>&1 || { echo "    ⚠️  betterleaks 未安装"; has=0; }
  command -v git-secrets >/dev/null 2>&1 || { echo "    ⚠️  git-secrets 未安装"; has=0; }
  [ "$has" -eq 1 ] && echo "  扫描工具: git-secrets / gitleaks / betterleaks 均在"

  # 目标仓库根: 默认当前目录; 可显式传路径 (替换硬编码目录列表, 通用技能不假设目录布局)
  local repo_count=0
  if [ "$#" -eq 0 ]; then
    if [ -d .git ] || git rev-parse --git-dir >/dev/null 2>&1; then
      repo_count=1
      scan_repo "$PWD"
    else
      echo "  (未传路径且当前目录非仓库, 仅报告全局状态; 可用 --check <dir>... 指定)"
    fi
  else
    for r in "$@"; do
      [ -d "$r" ] || { echo "  ⚠️  路径不存在: $r"; found=1; continue; }
      while IFS= read -r g; do
        [ -n "$g" ] || continue
        scan_repo "${g%/.git}"
      done < <(find "$r" -maxdepth 3 -name ".git" \( -type d -o -type f \) 2>/dev/null)
    done
  fi
  [ "$found" -eq 0 ] && echo "  ✅ 未发现本地 core.hooksPath 覆盖"
  return "$found"
}

# 单个仓库的只读检查
scan_repo() {
  local repo="$1"
  # 本地 hooksPath 覆盖 (真绕过全局)
  local_hp=$(git -C "$repo" config --local --get core.hooksPath 2>/dev/null || true)
  [ -n "$local_hp" ] && { echo "  ⚠️  本地 hooksPath 覆盖: $repo -> $local_hp (绕过全局, 建议 unset)"; found=1; }
  # 仓库本地非 sample hooks — 同名的那几个会被链式调用, 不是绕过
  gd=$(git -C "$repo" rev-parse --absolute-git-dir 2>/dev/null || echo "$repo/.git")
  # Only files git would actually run: a real file or symlink, executable by
  # someone, and named like a hook. Every git hook name is dot-free and does not
  # end in ~, so that one test drops .sample, .bak, .orig and editor backups.
  # `find` on a missing hooks directory must not abort the scan under pipefail.
  hooks=$(find -H "$gd/hooks" -maxdepth 1 \( -type f -o -type l \) \
            \( -perm -100 -o -perm -010 -o -perm -001 \) \
            ! -name '*.*' ! -name '*~' -exec basename {} \; 2>/dev/null || true)
  if [ -n "$hooks" ]; then
    echo "  ℹ️  $repo 有本地 hooks(${hooks//$'\n'/ }): 与全局 hook 同名的会被链式调用 (全局扫描 + 本地 hook 都执行, 任一失败则阻断); 没有同名全局 hook 的自建 hook (post-commit 等) 在 core.hooksPath 下不会执行"
  fi
}

# ---------- 安装: 拷贝到稳定路径 + hooksPath 指向稳定路径 + cmp 校验 ----------
install() {
  echo "==> [1/4] 安装扫描工具 (已装则跳过)"
  if command -v gitleaks >/dev/null 2>&1 && command -v betterleaks >/dev/null 2>&1 && command -v git-secrets >/dev/null 2>&1; then
    echo "      三工具均已安装, 跳过"
  elif command -v brew >/dev/null 2>&1; then
    echo "      macOS + brew: 自动安装缺失工具"
    command -v gitleaks    >/dev/null 2>&1 || brew install gitleaks
    command -v betterleaks >/dev/null 2>&1 || brew install betterleaks
    command -v git-secrets >/dev/null 2>&1 || brew install git-secrets
    if ! command -v gitleaks >/dev/null 2>&1 || ! command -v betterleaks >/dev/null 2>&1 || ! command -v git-secrets >/dev/null 2>&1; then
      echo "  ⚠️ brew 安装后仍缺工具, 请手动补装后重跑" >&2
      exit 1
    fi
  else
    # 非 macOS / 无 brew: 脚本不猜安装方式 —— 由 AI 委派并发子代理读各 repo README 安装。
    # 这是刻意设计: brew 是 macOS 的确定路径; 其他平台 (apt/dnf/源码/二进制) 各异,
    # 硬编码会脆弱失效, 让 LLM 读官方 README 自适应安装更稳。
    echo ""
    echo "  ⚠️ 当前平台无 brew 且三工具未齐。本脚本不猜测安装方式 (各发行版差异大)。"
    echo "  ➜ 请委派并发子代理分别阅读以下 repo 的 README 并完成安装:"
    echo "      - gitleaks     https://github.com/gitleaks/gitleaks"
    echo "      - betterleaks  https://github.com/betterleaks/betterleaks"
    echo "      - git-secrets  https://github.com/awslabs/git-secrets"
    echo "  ➜ 装完后重跑本脚本 (bash setup-hooks.sh) 即可继续。"
    echo ""
    exit 0   # 非失败: 等工具就位后重跑; hooks 暂不装 (避免无保护期)
  fi

  # git-secrets 无 patterns 时扫描恒通过——必须注册 AWS patterns。
  # 注意: register-aws 内容幂等, 但 exit 码不幂等(已注册全量时最后 add_config 返 1)
  # 故加 || true, 避免 set -e 下重跑中断。
  echo "==> [1b] 注册 git-secrets AWS patterns (幂等, 工具在场才执行)"
  if command -v git-secrets >/dev/null 2>&1; then
    git secrets --register-aws --global 2>/dev/null || true
  else
    echo "      git-secrets 不在场, 跳过 (装好后重跑注册)"
  fi

  echo "==> [2/4] 拷贝 hooks 到稳定路径 $INSTALL_DIR"
  mkdir -p "$INSTALL_DIR"
  for h in "${HOOKS[@]}"; do
    [ -f "$SCRIPT_DIR/$h" ] || { echo "  缺 $h, 请确保在脚本同目录 ($SCRIPT_DIR)"; exit 1; }
    # 已是同一路径/内容相同则跳过 (BSD cp 对同文件报 identical 错误)
    if [ -f "$INSTALL_DIR/$h" ] && cmp -s "$SCRIPT_DIR/$h" "$INSTALL_DIR/$h"; then
      continue
    fi
    if [ -f "$INSTALL_DIR/$h" ]; then
      echo "  覆盖已存在的 $INSTALL_DIR/$h (与源不同, 以源为准)"
    fi
    cp "$SCRIPT_DIR/$h" "$INSTALL_DIR/$h"
    chmod +x "$INSTALL_DIR/$h"
  done

  # Keep the installed copy of this script in step with the source; otherwise a
  # stale copy in the hooks directory silently keeps the old behaviour.
  if [ "$SCRIPT_DIR" != "$INSTALL_DIR" ] && ! cmp -s "$SCRIPT_DIR/setup-hooks.sh" "$INSTALL_DIR/setup-hooks.sh"; then
    cp "$SCRIPT_DIR/setup-hooks.sh" "$INSTALL_DIR/setup-hooks.sh"
    chmod +x "$INSTALL_DIR/setup-hooks.sh"
  fi

  echo "==> [3/4] 校验一致后才写入全局 config (避免半成品状态)"
  local ok=0
  for h in "${HOOKS[@]}"; do
    if cmp -s "$SCRIPT_DIR/$h" "$INSTALL_DIR/$h"; then ok=$((ok+1)); else echo "  ⚠️ 校验失败: $h"; fi
  done
  [ "$ok" -eq "${#HOOKS[@]}" ] || { echo "  安装中止: $ok/${#HOOKS[@]} 一致, 未改动全局 config"; exit 1; }
  git config --global core.hooksPath "$INSTALL_DIR"

  echo "==> [4/4] 清除历史残留 init.templatedir"
  git config --global --unset init.templatedir 2>/dev/null || true
  echo "  hooksPath = $(git config --global --get core.hooksPath) (${ok}/${#HOOKS[@]} hooks 校验一致)"

  # 自动收尾: 安装后必跑一次 --check (SKILL.md 强制项, 机制保证不依赖 agent 记得)
  echo ""
  echo "==> [5/5] 自动收尾预检 (安装后必跑)"
  check_local_hooks || true   # 只读, 结果仅报告; 已安装好的残余项不阻塞

  echo ""
  echo "✅ 完成。下一步验证:"
  echo "  1) 在任意仓库提交含高熵假 token 的文件确认被拦截 (见 README.md)"
}

# 参数解析: --check [路径...] / (无参数) 安装 / 裸路径=安装前预检这些路径
check_mode=0
check_paths=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --help|-h) usage; exit 0 ;;
    --check) check_mode=1; shift ;;
    -*)
      echo "未知参数: $1" >&2; usage; exit 2 ;;
    *)
      check_paths+=( "$1" ); shift ;;
  esac
done

if [ "$check_mode" -eq 1 ] && [ "${#check_paths[@]}" -gt 0 ]; then
  # 只读预检指定路径
  check_local_hooks "${check_paths[@]}"
elif [ "$check_mode" -eq 1 ]; then
  # 只读预检当前目录
  check_local_hooks
elif [ "${#check_paths[@]}" -gt 0 ]; then
  # 裸路径: 预检后安装
  check_local_hooks "${check_paths[@]}" || echo "  (本地 hooksPath 覆盖已记录, 继续安装)"; echo; install
else
  check_local_hooks || echo "  (本地 hooksPath 覆盖已记录, 继续安装)"; echo; install
fi