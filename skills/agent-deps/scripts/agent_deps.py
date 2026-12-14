#!/usr/bin/env python3
"""Scan third-party plugins/skills/CLI tools across Claude Code, Codex, PI, OpenClaw,
the `skills` CLI, and standalone CLI tools (headroom, rtk, etc).

Reports what's installed and whether a newer upstream version exists.
Read-only: never installs, updates, or modifies anything.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

SCRIPTS_DIR = Path(__file__).parent
LOOKASIDE_PATH = SCRIPTS_DIR / "lookaside.yaml"
STANDALONE_PATH = SCRIPTS_DIR / "standalone.yaml"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def run(cmd, timeout=30):
    """Run a command, return (ok, stdout). Never raises."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, p.stdout
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False, ""


def run_with_retry(cmd, timeout=30, retries=1, backoff=0.5):
    """Like run(), but retries on failure. For network calls (gh api, npm view, ...)
    where a single transient blip would otherwise surface as status='unknown' --
    indistinguishable from a genuinely unresolvable dependency."""
    ok, out = run(cmd, timeout=timeout)
    for _ in range(retries):
        if ok:
            break
        time.sleep(backoff)
        ok, out = run(cmd, timeout=timeout)
    return ok, out


def cli_available(name):
    return shutil.which(name) is not None


ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text):
    return ANSI_RE.sub("", text)


def parse_dotted(v):
    """Parse a dotted-numeric version (semver-shaped or date-shaped, e.g. 1.2.3 / 2026.7.1).
    Returns a tuple of ints, or None if it's not that shape (git hash, 'unknown', etc)."""
    if not v:
        return None
    parts = v.strip().lstrip("v").split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None


def compare_versions(current, latest):
    """Returns 'update_available', 'up_to_date', or None (not comparable)."""
    if current == latest:
        return "up_to_date"
    c, l = parse_dotted(current), parse_dotted(latest)
    if c is None or l is None:
        return None
    max_len = max(len(c), len(l))
    c = c + (0,) * (max_len - len(c))
    l = l + (0,) * (max_len - len(l))
    if l > c:
        return "update_available"
    return "up_to_date"


def load_yaml(path):
    if not path.exists():
        return {}
    if yaml is None:
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def save_yaml(path, data):
    with open(path, "w") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)


def extract_github_ref(repo_field):
    """repo_field can be a string URL or a dict with a 'url' key (npm package.json style)."""
    if not repo_field:
        return None
    if isinstance(repo_field, dict):
        repo_field = repo_field.get("url", "")
    m = re.search(r"github\.com[:/]([^/]+)/([^/.]+?)(?:\.git)?/?$", repo_field)
    if m:
        return f"{m.group(1)}/{m.group(2)}"
    return None


def fetch_github_latest(owner_repo):
    ok, out = run_with_retry(["gh", "api", f"repos/{owner_repo}/releases/latest", "--jq", ".tag_name"])
    if ok and out.strip():
        return out.strip().lstrip("v")
    ok, out = run_with_retry(["gh", "api", f"repos/{owner_repo}/tags", "--jq", ".[0].name"])
    if ok and out.strip():
        return out.strip().lstrip("v")
    return None


def fetch_github_path_commit_date(owner_repo, path=None):
    """Latest commit date touching `path` in owner_repo (or the whole repo if path is
    None). Used as a fallback signal for deps whose version string can't be compared
    (git hash, frozen placeholder, or content-hash tracking) -- if the path's most
    recent commit postdates the local install/update timestamp, an update exists."""
    query = f"repos/{owner_repo}/commits?per_page=1"
    if path:
        query += f"&path={path}"
    ok, out = run_with_retry(["gh", "api", query, "--jq", ".[0].commit.committer.date"])
    if ok and out.strip():
        return out.strip()
    return None


def github_path_exists(owner_repo, path):
    """Whether `path` currently exists in owner_repo's default branch. The commit-date
    fallback above can't tell 'content changed' from 'path was deleted' -- a deletion
    commit still touches the path, so it looks like a fresh update unless we also check
    the path is still there."""
    ok, _ = run_with_retry(["gh", "api", f"repos/{owner_repo}/contents/{path}"])
    return ok


KNOWN_MARKETPLACES_PATH = Path.home() / ".claude" / "plugins" / "known_marketplaces.json"


def load_known_marketplace_repo(marketplace_name):
    """Marketplace name -> its GitHub repo, per Claude Code's own marketplace registry.
    Used only when a plugin's own manifest has no `repository` field of its own."""
    if not marketplace_name or not KNOWN_MARKETPLACES_PATH.exists():
        return None
    try:
        data = json.loads(KNOWN_MARKETPLACES_PATH.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    source = data.get(marketplace_name, {}).get("source", {})
    if source.get("source") == "github":
        return source.get("repo")
    return None


def fetch_npm_latest(package):
    ok, out = run_with_retry(["npm", "view", package, "version"])
    if ok and out.strip():
        return out.strip()
    return None


def fetch_pypi_latest(package):
    ok, out = run_with_retry([sys.executable, "-m", "pip", "index", "versions", package])
    if not ok:
        return None
    m = re.search(rf"^{re.escape(package)}\s+\(([^)]+)\)", out, re.MULTILINE)
    if m:
        return m.group(1).strip()
    return None


def fetch_openclaw_latest(ref):
    """Query ClawHub's actual latest published version via the openclaw CLI.
    Not a raw HTTP API -- `openclaw skills verify --tag latest` is the first-party
    lookup path and returns the real published semver string for a tracked skill ref."""
    # Ignore the process exit code: openclaw exits non-zero on trust/risk warnings
    # (e.g. unsigned skills) even when it successfully printed the version JSON.
    # The call routinely takes ~20s (state-migration "Doctor notices" preamble on
    # every invocation), so retry once on a cold/slow run rather than surface an
    # unresolvable timeout as status='unknown'.
    for attempt in range(2):
        _, out = run(["openclaw", "skills", "verify", ref, "--tag", "latest"], timeout=35)
        text = strip_ansi(out)
        # Distinct, common failure mode: local origin.json is out of sync with the
        # workspace ClawHub lockfile -- needs a reinstall, not a version comparison.
        if "does not match the workspace ClawHub lockfile" in text:
            return "NEEDS_REINSTALL"
        start = text.find("{")
        if start != -1:
            try:
                return json.loads(text[start:]).get("version")
            except json.JSONDecodeError:
                pass
        if attempt == 0:
            time.sleep(0.5)
    return None


def fetch_brew_latest(formula):
    ok, out = run_with_retry(["brew", "info", formula, "--json"])
    if not ok:
        return None
    try:
        data = json.loads(out)
        return data[0]["versions"]["stable"]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None


# ---------------------------------------------------------------------------
# Upstream resolution (shared by all discoverers)
# ---------------------------------------------------------------------------

def resolve_and_enrich(dep, lookaside):
    """Given a dep dict with current_version and optional manifest_repo (github url string
    or dict) / manifest_npm (package name) / source fields, figure out latest_version + status."""
    dep.setdefault("source_kind", None)
    dep.setdefault("source_ref", None)
    dep.setdefault("source_origin", None)
    if dep.pop("_self_resolved", False):
        # Already resolved by its own discoverer (e.g. openclaw's ClawHub verify call) --
        # don't clobber latest_version/status with the generic manifest/lookaside path.
        return dep
    dep["latest_version"] = None
    dep["status"] = "unknown"

    # Fallback inputs for deps whose version can't be compared as semver -- consumed
    # at the end regardless of which branch below runs, so they never leak into output.
    local_updated_at = dep.pop("local_updated_at", None)
    path_candidates = dep.pop("commit_date_path_candidates", None)
    commit_date_repo = dep.pop("commit_date_repo", None)

    comparable = parse_dotted(dep["current_version"]) is not None

    # 1. manifest self-description first
    gh_ref = extract_github_ref(dep.pop("manifest_repo", None))
    npm_pkg = dep.pop("manifest_npm", None)
    pypi_pkg = dep.pop("manifest_pypi", None)
    brew_formula = dep.pop("manifest_brew", None)

    if gh_ref:
        dep["source_kind"], dep["source_ref"], dep["source_origin"] = "github", gh_ref, "manifest"
    elif npm_pkg:
        dep["source_kind"], dep["source_ref"], dep["source_origin"] = "npm", npm_pkg, "manifest"
    elif pypi_pkg:
        dep["source_kind"], dep["source_ref"], dep["source_origin"] = "pypi", pypi_pkg, "manifest"
    elif brew_formula:
        dep["source_kind"], dep["source_ref"], dep["source_origin"] = "brew", brew_formula, "manifest"
    else:
        # 2. lookaside fallback
        agent_section = lookaside.get(dep.get("agent"), {})
        # standalone lookups: lookaside key is the tool name
        if dep.get("agent") == "standalone":
            entry = lookaside.get("standalone", {}).get(dep["id"])
        else:
            entry = agent_section.get(dep["id"])
        if entry and entry.get("type") in ("github", "npm", "pypi", "brew"):
            dep["source_kind"], dep["source_ref"], dep["source_origin"] = entry["type"], entry["ref"], "lookaside"

    if comparable:
        if dep["source_kind"] == "github":
            dep["latest_version"] = fetch_github_latest(dep["source_ref"])
        elif dep["source_kind"] == "npm":
            dep["latest_version"] = fetch_npm_latest(dep["source_ref"])
        elif dep["source_kind"] == "pypi":
            dep["latest_version"] = fetch_pypi_latest(dep["source_ref"])
        elif dep["source_kind"] == "brew":
            dep["latest_version"] = fetch_brew_latest(dep["source_ref"])

        if dep["latest_version"]:
            result = compare_versions(dep["current_version"], dep["latest_version"])
            dep["status"] = result if result else "unknown"

    # 3. commit-date fallback -- for deps that never got a comparable version+latest
    # pair above (hash version, frozen placeholder like "1.0.0", or content-hash
    # tracking): compare the latest commit date touching the dep's source path
    # against the local install/update timestamp instead of version strings.
    if dep["status"] == "unknown" and local_updated_at:
        repo = dep["source_ref"] if dep["source_kind"] == "github" else commit_date_repo
        if repo:
            for path in (path_candidates or [None]):
                date = fetch_github_path_commit_date(repo, path)
                if date:
                    dep["source_kind"], dep["source_ref"], dep["source_origin"] = "github", repo, "commit-date"
                    # A deletion is itself a commit touching the path, so it looks
                    # exactly like a fresh update by date alone -- confirm the path
                    # is still there before calling it update_available.
                    if date > local_updated_at and path and not github_path_exists(repo, path):
                        dep["status"] = "deleted_upstream"
                        if dep.get("agent") == "skills-cli":
                            dep["update_cmd"] = f"npx skills@latest remove {dep['id']} -g -y"
                    else:
                        dep["latest_version"] = date
                        dep["status"] = "update_available" if date > local_updated_at else "up_to_date"
                    break

    return dep


# ---------------------------------------------------------------------------
# Discovery: each returns a list of dep dicts with at least
# agent, id, current_version, update_cmd, and optionally manifest_repo/manifest_npm/etc.
# Return None if the agent/CLI is unavailable; [] if available but no deps found.
# ---------------------------------------------------------------------------

def discover_claude():
    if not cli_available("claude"):
        return None
    ok, out = run(["claude", "plugin", "list", "--json"])
    if not ok:
        return []
    try:
        plugins = json.loads(out)
    except json.JSONDecodeError:
        return []
    deps = []
    for p in plugins:
        pid = p["id"]
        plugin_name, _, marketplace_name = pid.partition("@")
        install_dir = Path(p.get("installPath", ""))
        manifest_repo = None
        # .claude-plugin/plugin.json first (what Claude Code itself reads); some
        # plugins are published for multiple agents and only stamp `repository` in a
        # sibling manifest (e.g. .devin-plugin/plugin.json) -- same plugin, so it's
        # still a valid source, and checking it is just local file reads, no API calls.
        for manifest_dir in (".claude-plugin", ".codex-plugin", ".devin-plugin",
                              ".cursor-plugin", ".grok-plugin", ".kimi-plugin"):
            manifest_path = install_dir / manifest_dir / "plugin.json"
            if not manifest_path.exists():
                continue
            try:
                manifest_repo = json.loads(manifest_path.read_text()).get("repository")
            except (json.JSONDecodeError, OSError):
                continue
            if manifest_repo:
                break
        # installPath is more reliable than the version field (which can lag after update)
        path_ver = Path(p.get("installPath", "")).name
        current = path_ver if path_ver else p.get("version", "unknown")
        dep = {
            "agent": "claude",
            "id": pid,
            "current_version": current,
            "manifest_repo": manifest_repo,
            "update_cmd": f"claude plugin update {pid}",
        }
        if not manifest_repo:
            # Many marketplaces (e.g. claude-plugins-official) don't stamp a
            # per-plugin repository/version -- fall back to the marketplace's own
            # repo and compare by commit date instead (see resolve_and_enrich).
            marketplace_repo = load_known_marketplace_repo(marketplace_name)
            if marketplace_repo:
                dep["commit_date_repo"] = marketplace_repo
                dep["commit_date_path_candidates"] = [
                    f"plugins/{plugin_name}", f"external_plugins/{plugin_name}", None,
                ]
                dep["local_updated_at"] = p.get("lastUpdated")
        deps.append(dep)
    return deps


def discover_codex():
    if not cli_available("codex"):
        return None
    ok, out = run(["codex", "plugin", "list", "--json", "--available"])
    if not ok:
        return []
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return []
    deps = []
    for p in data.get("installed", []):
        pid = p.get("id") or p.get("name", "")
        marketplace = p.get("marketplace", pid.split("@")[-1] if "@" in pid else "")
        manifest_repo = None
        path = p.get("path")
        if path:
            manifest_path = Path(path) / ".codex-plugin" / "plugin.json"
            if manifest_path.exists():
                try:
                    manifest_repo = json.loads(manifest_path.read_text()).get("repository")
                except (json.JSONDecodeError, OSError):
                    pass
        deps.append({
            "agent": "codex",
            "id": pid,
            "current_version": p.get("version") or "unknown",
            "manifest_repo": manifest_repo,
            "update_cmd": f"codex plugin marketplace upgrade {marketplace} && codex plugin add {pid}",
        })
    return deps


def discover_pi():
    if not cli_available("pi"):
        return None
    ok, out = run(["pi", "list"])
    if not ok:
        return []
    deps = []
    lines = strip_ansi(out).splitlines()
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith("npm:"):
            continue
        source = stripped
        pkg_name = stripped[len("npm:"):]
        install_path = lines[i + 1].strip() if i + 1 < len(lines) else ""
        current_version = "unknown"
        pkg_json = Path(install_path) / "package.json"
        if pkg_json.exists():
            try:
                current_version = json.loads(pkg_json.read_text()).get("version", "unknown")
            except (json.JSONDecodeError, OSError):
                pass
        deps.append({
            "agent": "pi",
            "id": source,
            "current_version": current_version,
            "manifest_npm": pkg_name,
            "update_cmd": f"pi update --extension {source}",
        })
    return deps


def discover_openclaw():
    if not cli_available("openclaw"):
        return None
    ok, out = run(["openclaw", "skills", "list", "--json", "--verbose"])
    if not ok:
        return []
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return []

    candidate_dirs = set()
    for key in ("workspaceDir", "managedSkillsDir"):
        d = data.get(key)
        if not d:
            continue
        base = Path(d)
        candidate_dirs.add(base)
        candidate_dirs.add(base / "skills")

    deps = []
    seen = set()
    for base in candidate_dirs:
        if not base.is_dir():
            continue
        for skill_dir in sorted(base.iterdir()):
            if not skill_dir.is_dir():
                continue
            # Skip worktree copies to avoid duplicates
            if ".claude/worktrees" in str(skill_dir):
                continue
            origin = skill_dir / ".clawhub" / "origin.json"
            if not origin.exists():
                continue
            try:
                info = json.loads(origin.read_text())
            except (json.JSONDecodeError, OSError):
                continue
            slug = info.get("slug", skill_dir.name)
            if slug in seen:
                continue
            seen.add(slug)
            # Build per-skill update_cmd/verify-ref when ownerHandle is known.
            # openclaw tracks owner-less skills by bare slug -- @owner/slug only
            # resolves correctly once ownerHandle is present in origin.json.
            owner = info.get("ownerHandle")
            ref = f"@{owner}/{slug}" if owner else slug
            update_cmd = f"openclaw skills update {ref}" if owner else "openclaw skills update --all"
            current_version = info.get("installedVersion", "unknown")
            latest_version = fetch_openclaw_latest(ref)
            if latest_version == "NEEDS_REINSTALL":
                status, latest_version = "needs_reinstall", None
            else:
                status = compare_versions(current_version, latest_version) if latest_version else None
            deps.append({
                "agent": "openclaw",
                "id": slug,
                "current_version": current_version,
                "latest_version": latest_version,
                "status": status or "unknown",
                "manifest_repo": None,
                "update_cmd": update_cmd,
                "_self_resolved": True,
            })
    return deps


def discover_skills_cli():
    lock_path = Path.home() / ".agents" / ".skill-lock.json"
    if not lock_path.exists():
        return None
    try:
        data = json.loads(lock_path.read_text())
    except (json.JSONDecodeError, OSError):
        return []
    deps = []
    for name, entry in data.get("skills", {}).items():
        if entry.get("sourceType") != "github":
            continue
        # No semantic version exists (tracked by content hash) -- fall back to
        # comparing the latest commit date on the skill's own folder in its source
        # repo against when we last pulled it (see resolve_and_enrich).
        skill_path = entry.get("skillPath", "")
        folder = os.path.dirname(skill_path) if skill_path else None
        deps.append({
            "agent": "skills-cli",
            "id": name,
            "source_group": entry.get("source", ""),
            "current_version": "unknown",
            "commit_date_repo": entry.get("source"),
            "commit_date_path_candidates": [folder] if folder else None,
            "local_updated_at": entry.get("updatedAt"),
            "update_cmd": f"npx skills@latest update {name} -g",
        })
    return deps


def discover_standalone():
    """Read the standalone.yaml manifest and probe each listed tool for current version."""
    if not STANDALONE_PATH.exists():
        return []
    raw = load_yaml(STANDALONE_PATH)
    tools = raw.get("tools", []) if raw else []
    if not tools:
        return []

    deps = []
    for entry in tools:
        name = entry["name"]
        current_version = None

        # Probe current version
        version_cmd = entry.get("version_cmd")
        if version_cmd:
            ok, out = run(version_cmd, timeout=10)
            if ok:
                current_version = _extract_version(out, entry.get("version_pattern"))

        if not current_version:
            # Fallback: try <name> --version
            ok, out = run([name, "--version"], timeout=10)
            if ok:
                current_version = _extract_version(out, None)

        if not current_version:
            current_version = "unknown"

        dep = {
            "agent": "standalone",
            "id": name,
            "current_version": current_version,
            "update_cmd": entry.get("update_cmd", f"# manual update for {name}"),
        }

        # Source hints from standalone.yaml
        source = entry.get("source")
        if source:
            kind = source.get("type")
            ref = source.get("ref")
            if kind == "github":
                dep["manifest_repo"] = f"https://github.com/{ref}"
            elif kind == "npm":
                dep["manifest_npm"] = ref
            elif kind == "pypi":
                dep["manifest_pypi"] = ref
            elif kind == "brew":
                dep["manifest_brew"] = ref

        deps.append(dep)

    return deps


def _extract_version(text, pattern):
    """Extract version from text using optional regex pattern."""
    if pattern:
        m = re.search(pattern, text)
        if m:
            return m.group(1).lstrip("v")
    # Default: split each line by whitespace, find first dotted-numeric token
    for line in text.strip().splitlines():
        for token in line.strip().split():
            # Strip trailing commas / leading 'v'
            token = token.rstrip(",").lstrip("v")
            v = parse_dotted(token)
            if v is not None:
                return ".".join(str(x) for x in v)
    return None


# ---------------------------------------------------------------------------
# Management subcommands
# ---------------------------------------------------------------------------

def _ensure_standalone_file():
    if not STANDALONE_PATH.exists():
        STANDALONE_PATH.parent.mkdir(parents=True, exist_ok=True)
        save_yaml(STANDALONE_PATH, {"tools": []})


def cmd_add(args):
    """Auto-detect and add a standalone CLI tool to standalone.yaml."""
    _ensure_standalone_file()
    raw = load_yaml(STANDALONE_PATH)
    tools = raw.get("tools", [])

    name = args.add
    bin_path = shutil.which(name)
    if not bin_path:
        print(f"Error: '{name}' not found in PATH. Install it first.", file=sys.stderr)
        sys.exit(1)

    # Check if already tracked
    for t in tools:
        if t["name"] == name:
            print(f"'{name}' is already tracked in standalone.yaml")
            return

    # Probe version
    ok, out = run([name, "--version"], timeout=10)
    current_version = _extract_version(out, None) if ok else "unknown"

    # Auto-detect install method and upstream
    source = None
    update_cmd = None

    # 1. Check brew
    ok, brew_out = run(["brew", "list", "--formula", name], timeout=10)
    if ok and name in brew_out.strip().splitlines():
        source = {"type": "brew", "ref": name}
        update_cmd = f"brew upgrade {name}"
    elif bin_path and "/Cellar/" in str(bin_path):
        # brew but --formula failed (e.g. cask), extract formula name from path
        parts = Path(bin_path).parts
        if "Cellar" in parts:
            idx = parts.index("Cellar")
            formula = parts[idx + 1] if idx + 1 < len(parts) else name
            source = {"type": "brew", "ref": formula}
            update_cmd = f"brew upgrade {formula}"

    # 2. Check uv tool
    if not source:
        ok, uv_out = run(["uv", "tool", "list"], timeout=10)
        if ok:
            for line in uv_out.splitlines():
                # Lines like "headroom-ai v0.33.0" or "  - headroom"
                stripped = line.strip()
                if stripped.startswith(f"{name} ") or stripped.startswith(f"{name}-"):
                    pass  # uv tool name may differ from binary name
            # Check more precisely: look for binary -> package mapping
            for line in uv_out.splitlines():
                if line.strip().startswith("- ") and line.strip()[2:].strip() == name:
                    # Previous non-indented line is the package
                    pass
            # Simpler: check if binary lives under uv tools
            if bin_path and ".local/share/uv/tools/" in str(bin_path):
                # Extract package name from path
                uv_match = re.search(r"/uv/tools/([^/]+)/", str(bin_path))
                if uv_match:
                    pkg = uv_match.group(1)
                    source = {"type": "pypi", "ref": pkg}
                    update_cmd = f"uv tool upgrade {pkg}"

    # 3. Check pipx
    if not source:
        ok, pipx_out = run(["pipx", "list", "--short"], timeout=10)
        if ok:
            for line in pipx_out.splitlines():
                parts = line.split()
                if parts and parts[0] == name:
                    pkg = parts[0]
                    source = {"type": "pypi", "ref": pkg}
                    update_cmd = f"pipx upgrade {pkg}"
                    break

    # 4. Check npm global
    if not source:
        ok, npm_out = run(["npm", "list", "-g", "--depth=0", "--json"], timeout=10)
        if ok:
            try:
                npm_data = json.loads(npm_out)
                deps = npm_data.get("dependencies", {})
                if name in deps:
                    source = {"type": "npm", "ref": name}
                    update_cmd = f"npm update -g {name}"
            except json.JSONDecodeError:
                pass

    # 5. Check pip (user or system)
    if not source:
        ok, pip_out = run([sys.executable, "-m", "pip", "show", name], timeout=10)
        if ok:
            pkg_name = None
            for line in pip_out.splitlines():
                if line.startswith("Name: "):
                    pkg_name = line.split(": ", 1)[1].strip()
                    break
            if pkg_name:
                source = {"type": "pypi", "ref": pkg_name}
                update_cmd = f"pip install --upgrade {pkg_name}"

    # Build entry
    entry = {
        "name": name,
        "version_cmd": [name, "--version"],
        "update_cmd": update_cmd or f"# manual update for {name}",
    }
    if source:
        entry["source"] = source
    else:
        print(f"Warning: could not auto-detect install method for '{name}'.")
        print("You may need to manually add 'source' and 'update_cmd' in standalone.yaml.")

    tools.append(entry)

    # Deduplicate by name, keeping last
    seen = {}
    for t in tools:
        seen[t["name"]] = t
    raw["tools"] = list(seen.values())

    save_yaml(STANDALONE_PATH, raw)
    status = f"({source['type']}:{source['ref']})" if source else "(source unknown)"
    print(f"Added '{name}' {current_version} {status} -> `{entry['update_cmd']}`")


def cmd_remove(args):
    """Remove a standalone CLI tool from standalone.yaml."""
    if not STANDALONE_PATH.exists():
        print(f"'{args.remove}' is not tracked (no standalone.yaml exists).")
        return
    raw = load_yaml(STANDALONE_PATH)
    tools = raw.get("tools", [])
    new_tools = [t for t in tools if t["name"] != args.remove]
    if len(new_tools) == len(tools):
        print(f"'{args.remove}' is not in standalone.yaml.")
        return
    raw["tools"] = new_tools
    save_yaml(STANDALONE_PATH, raw)
    print(f"Removed '{args.remove}' from standalone.yaml.")


def cmd_list_standalone(args):
    """List all tracked standalone tools."""
    if not STANDALONE_PATH.exists():
        print("No standalone tools tracked (standalone.yaml does not exist).")
        return
    raw = load_yaml(STANDALONE_PATH)
    tools = raw.get("tools", [])
    if not tools:
        print("No standalone tools tracked.")
        return
    for t in tools:
        src = t.get("source", {})
        src_str = f"({src.get('type', '?')}:{src.get('ref', '?')})" if src else "(no source)"
        print(f"  {t['name']} {src_str}  -> `{t.get('update_cmd', 'N/A')}`")


# ---------------------------------------------------------------------------
# Registry & formatting
# ---------------------------------------------------------------------------

DISCOVERERS = {
    "claude": discover_claude,
    "codex": discover_codex,
    "pi": discover_pi,
    "openclaw": discover_openclaw,
    "skills-cli": discover_skills_cli,
    "standalone": discover_standalone,
}


def format_full_table(all_deps, unavailable_agents):
    lines = ["| Agent | 依赖 | 当前版本 | 最新版本 | 状态 | 更新方式 |",
             "|---|---|---|---|---|---|"]
    status_label = {
        "update_available": "有更新", "up_to_date": "已最新", "unknown": "未知",
        "needs_reinstall": "需重装（本地记录与来源不一致）",
        "deleted_upstream": "远端已删除",
    }
    for dep in all_deps:
        lines.append("| {agent} | {id} | {cur} | {latest} | {status} | `{cmd}` |".format(
            agent=dep["agent"],
            id=dep["id"],
            cur=dep["current_version"],
            latest=dep.get("latest_version") or "-",
            status=status_label.get(dep["status"], "未知"),
            cmd=dep["update_cmd"],
        ))
    if not all_deps:
        lines.append("| - | (无符合条件的依赖) | - | - | - | - |")
    out = "\n".join(lines)
    if unavailable_agents:
        out += "\n\n未扫描（CLI 不可用）: " + ", ".join(unavailable_agents)
    return out


def group_skills_cli(deps):
    """Group skills-cli deps by source repo, for display only. Unlike the other agents,
    skills-cli's own `update`/`remove` commands take a flat name list with no per-source
    concept -- `npx skills@latest update -y` (no names) checks every installed skill
    across every source in one call and only touches what's actually outdated, so there's
    no need to build a per-source command; the grouping here is just so the report reads
    source-by-source instead of as one flat name dump."""
    groups = {}
    order = []
    for dep in deps:
        src = dep.get("source_group") or "(unknown source)"
        if src not in groups:
            groups[src] = []
            order.append(src)
        groups[src].append(dep["id"])
    return [{"source": src, "names": groups[src]} for src in order]


def format_report(all_deps, unavailable_agents):
    """Default output: a pending-update list (skills-cli entries grouped by source repo
    for readability, but updated via a single global command -- see group_skills_cli),
    a deleted-upstream list (skills-cli only auto-removes these in an interactive TTY;
    non-interactive runs -- including this script -- get a ready-to-run `remove` command
    instead), with already-current/unknown/needs-reinstall items collapsed to counts
    (full detail via --all/--json)."""
    others = [d for d in all_deps if d["agent"] != "skills-cli"]
    skills_cli_pending = [d for d in all_deps if d["agent"] == "skills-cli" and d["status"] == "update_available"]
    skills_cli_deleted = [d for d in all_deps if d["agent"] == "skills-cli" and d["status"] == "deleted_upstream"]
    other_deleted = [d for d in all_deps if d["agent"] != "skills-cli" and d["status"] == "deleted_upstream"]

    pending = [d for d in others if d["status"] == "update_available"]
    up_to_date = [d for d in all_deps if d["status"] == "up_to_date"]
    needs_reinstall = [d for d in all_deps if d["status"] == "needs_reinstall"]
    unknown = [d for d in all_deps if d["status"] not in (
        "update_available", "up_to_date", "needs_reinstall", "deleted_upstream")]

    lines = ["## 待更新"]
    if pending:
        lines.append("| Agent | 依赖 | 当前版本 | 最新版本 | 更新方式 |")
        lines.append("|---|---|---|---|---|")
        for dep in pending:
            lines.append("| {agent} | {id} | {cur} | {latest} | `{cmd}` |".format(
                agent=dep["agent"],
                id=dep["id"],
                cur=dep["current_version"],
                latest=dep.get("latest_version") or "-",
                cmd=dep["update_cmd"],
            ))
    if skills_cli_pending:
        lines.append("")
        lines.append("skills-cli（按来源分组显示，一条命令全量更新——自动跳过已最新的）:")
        for g in group_skills_cli(skills_cli_pending):
            lines.append("- {src}（{n} 个: {names}）".format(src=g["source"], n=len(g["names"]), names=", ".join(g["names"])))
        lines.append("-> `npx skills@latest update -g -y`")
    if not pending and not skills_cli_pending:
        lines.append("(无)")

    if skills_cli_deleted or other_deleted:
        lines.append("")
        lines.append("## 远端已删除（建议本地移除）")
        if skills_cli_deleted:
            for g in group_skills_cli(skills_cli_deleted):
                lines.append("- {src}（{n} 个: {names}）".format(src=g["source"], n=len(g["names"]), names=", ".join(g["names"])))
            names = " ".join(d["id"] for d in skills_cli_deleted)
            lines.append(f"-> `npx skills@latest remove {names} -g -y`")
        for dep in other_deleted:
            lines.append(f"- {dep['agent']} | {dep['id']}（当前版本 {dep['current_version']}，来源已删除，无对应移除命令，需手动处理）")

    summary = []
    if up_to_date:
        summary.append(f"已最新 {len(up_to_date)} 项")
    if needs_reinstall:
        summary.append(f"需重装（本地记录与来源不一致）{len(needs_reinstall)} 项: " + ", ".join(d["id"] for d in needs_reinstall))
    if unknown:
        summary.append(f"未知（无法判断）{len(unknown)} 项")
    if summary:
        lines.append("")
        lines.append(" | ".join(summary) + "（完整明细见 `--all` 或 `--json`）")

    if unavailable_agents:
        lines.append("")
        lines.append("未扫描（CLI 不可用）: " + ", ".join(unavailable_agents))

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", choices=list(DISCOVERERS.keys()) + ["all"], default="all")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--all", action="store_true",
                         help="print the full flat table (every dependency, ungrouped) instead of the default pending-only report")

    # Standalone management
    parser.add_argument("--add", metavar="NAME", help="Add a standalone CLI tool (auto-detects install method)")
    parser.add_argument("--remove", metavar="NAME", help="Remove a standalone CLI tool from tracking")
    parser.add_argument("--list-standalone", action="store_true", help="List tracked standalone tools")

    args = parser.parse_args()

    # Handle management subcommands
    if args.add:
        return cmd_add(args)
    if args.remove:
        return cmd_remove(args)
    if args.list_standalone:
        return cmd_list_standalone(args)

    lookaside = load_yaml(LOOKASIDE_PATH)
    agents = list(DISCOVERERS.keys()) if args.agent == "all" else [args.agent]

    all_deps = []
    unavailable = []
    for agent in agents:
        deps = DISCOVERERS[agent]()
        if deps is None:
            unavailable.append(agent)
            continue
        for dep in deps:
            all_deps.append(resolve_and_enrich(dep, lookaside))

    if args.json:
        print(json.dumps({"dependencies": all_deps, "unavailable_agents": unavailable}, indent=2))
    elif args.all:
        print(format_full_table(all_deps, unavailable))
    else:
        print(format_report(all_deps, unavailable))


if __name__ == "__main__":
    main()