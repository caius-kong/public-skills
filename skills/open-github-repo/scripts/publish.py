#!/usr/bin/env python3
"""Publish the units declared in .publish.json to the public repository.

Every verb reads the source repository's origin/main, never the working tree, so
an uncommitted edit cannot ship. The destination is a build artefact: the
payload .publish.json declares is its whole content, and only this script
commits there. Exit codes: 0 success, 2 refusal (a gate finding, a missing or
unusable manifest, an undeclared unit, push without --yes), 1 other failure.
"""
import argparse
import collections
import datetime
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

EXIT_OK, EXIT_FAIL, EXIT_REFUSED = 0, 1, 2

MANIFEST = ".publish.json"
ALLOW_FILE = ".publishallow"
TRAILER_KEY = "commit_tree="
DESTINATION_FIX = (
    'set "destination" in .publish.json to a repository this publisher made or to '
    'a new empty one; recovery from a hand-made history is a fresh public '
    'repository, and this script never force-pushes')
DEFAULT_MAX_FILE_MB = 2
DEFAULT_MAX_TOTAL_MB = 10
MAX_FINDINGS = 20

VERBS = ("status", "review", "stage", "push", "hold", "release")

Entry = collections.namedtuple("Entry", "mode sha")
Payload = collections.namedtuple("Payload", "files excluded withheld")
Report = collections.namedtuple("Report", "payload sizes")

# Machine-path markers. The trailing separator is concatenated so this file,
# which ships like any other, does not match the gate it implements. The last
# entry is pi's mangled session-directory form, a home path with '/' turned into
# '-': ~/.pi/agent/sessions/--Users-<name>-<project>--.
MACHINE_PATH = re.compile("|".join((
    re.escape("/Users") + "/",
    re.escape("/home") + "/[A-Za-z0-9_]+/",
    re.escape("C:\\Users"),
    re.escape("~/dev") + "/",
    re.escape("github-personal"),
    re.escape("skills/private"),
    re.escape("-Users") + "-[A-Za-z0-9_.]+",
)))

# Credential and runtime shapes that must never ship, carried over from the
# earlier publisher's deny list plus the shapes named by this skill.
DENY_NAMES = frozenset((
    "config.yaml", ".env", "local.env", "id_rsa", "id_ed25519",
    "credentials", "credentials.json", ".npmrc", ".netrc",
))
DENY_GLOBS = (
    ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.lock", "*.bak-*",
    "*.kubeconfig", "id_rsa*",
)
DENY_DIRS = (
    ".venv", "logs", "log", "data", "output", "memory", "memory-*",
    ".snapshot_memory_*", "*-workspace",
)

SCANNERS = (
    ("gitleaks", ("dir", "--no-banner", "--redact", "--exit-code", "1")),
    ("betterleaks", ("dir",)),
)


# ---------------------------------------------------------------- output

def step(title):
    print("\n\u25b8 %s" % title)


def ok(text):
    print("  \u2713 %s" % text)


def warn(text):
    print("  ! %s" % text)


def note(text):
    print("    %s" % text)


def die(message, fix, code=EXIT_FAIL, details=()):
    """Print one ✗ line and its fix, then exit.

    stdout is flushed first: under a pipe it is block-buffered, so a refusal
    raised after other output would otherwise print above that output instead of
    below it.
    """
    sys.stdout.flush()
    for item in details:
        print("    %s" % item, file=sys.stderr)
    print("\u2717 %s" % message, file=sys.stderr)
    print("  fix: %s" % fix, file=sys.stderr)
    raise SystemExit(code)


def finding(path, line, what, fix):
    where = "%s:%d" % (path, line) if line else path
    return "%s \u2192 %s \u2192 %s" % (where, what, fix)


def gate(name, findings, fix):
    """Report one gate, all of it on stdout so the eight gates read in order."""
    if not findings:
        ok(name)
        return
    print("\u2717 %s" % name)
    for item in findings[:MAX_FINDINGS]:
        print("  %s" % item)
    if len(findings) > MAX_FINDINGS:
        print("  \u2026and %d more" % (len(findings) - MAX_FINDINGS))
    print("  fix: %s" % fix)
    raise SystemExit(EXIT_REFUSED)


# ---------------------------------------------------------------- git

def git(args, cwd, check=True):
    proc = subprocess.run(["git", *args], cwd=str(cwd),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        die("git %s failed in %s%s" % (" ".join(args), cwd,
                                       (": " + detail[-1]) if detail else ""),
            "run that git command by hand to see the error")
    return proc


def git_text(args, cwd, check=True):
    proc = git(args, cwd, check=check)
    if proc.returncode != 0:
        return ""
    return proc.stdout.decode("utf-8", "surrogateescape").strip()


def blob(ctx, entry):
    return git(["cat-file", "blob", entry.sha], ctx.repo).stdout


def parse_tree(text):
    """Entries of a `git ls-tree -r -z` listing, keyed by repo-relative path."""
    entries = {}
    for record in text.split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        fields = meta.split()
        if len(fields) != 3 or fields[1] != "blob":
            continue
        entries[path] = Entry(fields[0], fields[2])
    return entries


def last_line(proc):
    lines = proc.stderr.decode("utf-8", "replace").strip().splitlines()
    return lines[-1] if lines else "exit %d" % proc.returncode


# ---------------------------------------------------------------- paths

def under(path, unit):
    unit = unit.rstrip("/")
    return path == unit or path.startswith(unit + "/")


def deny_reason(path):
    base = path.rsplit("/", 1)[-1]
    if base in DENY_NAMES:
        return "credential/config file"
    for pattern in DENY_GLOBS:
        if fnmatch.fnmatchcase(base, pattern):
            return "secret, key or backup file"
    for part in path.split("/")[:-1]:
        for pattern in DENY_DIRS:
            if fnmatch.fnmatchcase(part, pattern):
                return "runtime data directory '%s/'" % part
    return None


def matches_glob(path, globs):
    """A glob matches a path when it matches the path or any directory above it."""
    parts = path.split("/")
    prefixes = ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]
    return any(fnmatch.fnmatchcase(p, g) for p in prefixes for g in globs)


def parse_allowlist(raw):
    """Entries of `<path-prefix> # why`; blank and comment lines are ignored."""
    entries = []
    for line in raw.decode("utf-8", "replace").splitlines():
        text = line.split("#", 1)[0].strip().rstrip("/")
        if text:
            entries.append(text)
    return entries


def load_allowlist(ctx):
    """Allowlist entries from origin/main, or from --allow-file when given.

    The file can waive a gate, so it follows the same rule as the payload: an
    uncommitted edit takes no effect. A missing file is no entries, not an error.
    """
    if ctx.allow_file is not None:
        raw = ctx.allow_file.read_bytes() if ctx.allow_file.is_file() else b""
    else:
        proc = git(["show", "%s:%s" % (ctx.head, ALLOW_FILE)], ctx.repo, check=False)
        raw = proc.stdout if proc.returncode == 0 else b""
    return parse_allowlist(raw)


def allowlisted(entries, path):
    return any(path == e or path.startswith(e + "/") for e in entries)


# ---------------------------------------------------------------- context

class Context:
    def __init__(self, args):
        self.args = args
        self.repo = repo_root(args.repo)
        self.manifest_path = (Path(args.manifest).expanduser() if args.manifest
                              else self.repo / MANIFEST)
        self.allow_file = (Path(args.allow_file).expanduser() if args.allow_file
                           else None)
        self.identifiers = identifiers_path(self.repo, args.identifiers)
        self.manifest = {}
        self.destination = ""
        self.clone = None
        self.head = ""
        self.entries = {}
        self.allowlist = []


def repo_root(given):
    if given:
        path = Path(given).expanduser().resolve()
        if not path.is_dir():
            die("no such repository: %s" % path, "pass --repo with the source repository root")
        return path
    proc = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                          cwd=os.getcwd(), capture_output=True, text=True)
    if proc.returncode != 0:
        die("not a git repository: %s" % os.getcwd(),
            "run from the source repository root or pass --repo PATH")
    return Path(proc.stdout.strip())


def identifiers_path(repo, given):
    if given:
        return Path(given).expanduser()
    env = os.environ.get("PUBLISH_IDENTIFIERS")
    if env:
        return Path(env).expanduser()
    proc = subprocess.run(["git", "config", "--get", "open-github-repo.identifiers"],
                          cwd=str(repo), capture_output=True, text=True)
    if proc.returncode == 0 and proc.stdout.strip():
        return Path(proc.stdout.strip()).expanduser()
    return None


def resolve_destination(repo, destination):
    """Absolute path for a local destination; URLs and scp-style remotes as given."""
    if "://" in destination or re.match(r"^[^/\s]+@[^:\s]+:", destination):
        return destination
    path = Path(destination).expanduser()
    if not path.is_absolute():
        path = repo / path
    return str(path.resolve())


def clone_dir(ctx):
    if ctx.args.clone:
        return Path(ctx.args.clone).expanduser()
    env = os.environ.get("PUBLISH_CLONE_DIR")
    if env:
        return Path(env).expanduser()
    digest = hashlib.sha256(ctx.destination.encode("utf-8")).hexdigest()[:12]
    return Path.home() / ".cache" / "publish-clone" / digest


def manifest_rel(ctx):
    rel = os.path.relpath(str(ctx.manifest_path), str(ctx.repo))
    if rel.startswith(".."):
        die("%s is outside %s" % (ctx.manifest_path, ctx.repo),
            "keep the manifest inside the source repository")
    return Path(rel).as_posix()


# ---------------------------------------------------------------- manifest

def parse_manifest(raw, where):
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as err:
        die("%s is not valid JSON: %s" % (where, err),
            "fix the manifest and push it again", EXIT_REFUSED)
    if not isinstance(data, dict):
        die("%s is not a JSON object" % where,
            "the manifest is an object with destination, units and exclude", EXIT_REFUSED)
    destination = data.get("destination")
    if not isinstance(destination, str) or not destination.strip():
        die("%s has no destination" % where,
            'set "destination" to the public repository URL', EXIT_REFUSED)
    units = data.get("units") or {}
    if not isinstance(units, dict):
        die("%s: units is not an object" % where,
            'units maps a repo-relative path to "publish" or "hold"', EXIT_REFUSED)
    for unit, mode in units.items():
        if mode not in ("publish", "hold"):
            die("%s: units.%s is %r" % (where, unit, mode),
                'use "publish" or "hold"', EXIT_REFUSED)
        if Path(unit).is_absolute() or ".." in Path(unit).parts:
            die("%s: units.%s is not a repo-relative path" % (where, unit),
                "units are paths inside the repository", EXIT_REFUSED)
    for key in ("root_files", "exclude"):
        value = data.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            die("%s: %s is not a list of paths" % (where, key),
                "use a list of repo-relative paths or globs", EXIT_REFUSED)
        data[key] = value
    for key in ("max_file_mb", "max_total_mb"):
        value = data.get(key)
        if value is not None and (not isinstance(value, (int, float)) or value <= 0):
            die("%s: %s is not a positive number" % (where, key),
                "use a size in megabytes, e.g. 2", EXIT_REFUSED)
    data["units"] = units
    return data


def load_manifest_origin(ctx):
    rel = manifest_rel(ctx)
    if ctx.args.manifest_from_worktree:
        if not ctx.manifest_path.is_file():
            die("no %s in the worktree" % rel,
                "write the manifest first, or drop --manifest-from-worktree",
                EXIT_REFUSED)
        warn("manifest read from the worktree: %s" % rel)
        ctx.manifest = parse_manifest(ctx.manifest_path.read_bytes(), rel)
        return
    proc = git(["show", "origin/main:%s" % rel], ctx.repo, check=False)
    if proc.returncode != 0:
        die("no %s in origin/main" % rel,
            "commit .publish.json and push the source repo first \u2014 the manifest "
            "alone, or pass --manifest-from-worktree for a dry run", EXIT_REFUSED)
    ctx.manifest = parse_manifest(proc.stdout, "origin/main:" + rel)


def fetch_source(ctx):
    proc = git(["fetch", "--quiet", "origin"], ctx.repo, check=False)
    if proc.returncode != 0:
        die("cannot fetch origin in %s" % ctx.repo,
            "check the source repository's origin remote")
    head = git(["rev-parse", "--verify", "origin/main"], ctx.repo, check=False)
    if head.returncode != 0:
        die("origin/main does not exist in %s" % ctx.repo,
            "push the source repository's main branch first")
    ctx.head = head.stdout.decode().strip()
    ctx.entries = parse_tree(git_text(["ls-tree", "-r", "-z", ctx.head], ctx.repo))


# ---------------------------------------------------------------- payload

def unit_paths(ctx, unit):
    return [p for p in ctx.entries if under(p, unit)]


def held_units(ctx):
    return [u for u, mode in ctx.manifest["units"].items() if mode != "publish"]


def expected_paths(ctx, unit):
    """What a published unit should produce publicly, after hold units and globs."""
    paths = unit_paths(ctx, unit)
    if ctx.manifest["units"].get(unit) != "publish":
        return paths
    globs = ctx.manifest["exclude"]
    held = [u for u in held_units(ctx) if u != unit]
    return [p for p in paths
            if not any(under(p, h) for h in held) and not matches_glob(p, globs)]


def build_payload(ctx):
    files = {}
    excluded = []
    withheld = []
    for path in ctx.manifest["root_files"]:
        entry = ctx.entries.get(path)
        if entry is None:
            warn("root file not tracked in origin/main: %s" % path)
            continue
        files[path] = entry
    for unit, mode in ctx.manifest["units"].items():
        if mode != "publish":
            continue
        for path in unit_paths(ctx, unit):
            files[path] = ctx.entries[path]
    for unit in held_units(ctx):
        for path in [p for p in files if under(p, unit)]:
            withheld.append(path)
            del files[path]
    for path in [p for p in files if matches_glob(p, ctx.manifest["exclude"])]:
        excluded.append(path)
        del files[path]
    return Payload(files, sorted(excluded), sorted(withheld))


def hold_counts(ctx, withheld):
    """Every hold unit nothing else has already reported, with its file count.

    A hold unit nested inside a published one shows up path by path in the
    withheld lines, so it gets no summary row of its own; this covers the hold
    units the withheld lines do not mention.
    """
    units = ctx.manifest["units"]
    shown = set(withheld)
    rows = []
    for unit in sorted(units):
        if units[unit] == "publish":
            continue
        if any(under(path, unit) for path in shown):
            continue
        shipping = [u for u in units
                    if u != unit and units[u] == "publish" and under(u, unit)]
        kept = [p for p in unit_paths(ctx, unit)
                if not any(under(p, u) for u in shipping)]
        rows.append((unit, len(kept)))
    return rows


def write_tree(ctx, files, root):
    """Materialise origin/main blobs under root, keeping the executable bit."""
    for path in sorted(files):
        entry = files[path]
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob(ctx, entry))
        if entry.mode == "100755":
            target.chmod(0o755)


# ---------------------------------------------------------------- gates

def gate_payload(ctx, payload):
    findings = []
    if not payload.files:
        findings.append(finding("payload", None, "nothing to publish",
                                "declare a unit under units in .publish.json"))
    for unit in sorted(ctx.manifest["units"]):
        if ctx.manifest["units"][unit] == "publish" and not unit_paths(ctx, unit):
            findings.append(finding(unit, None,
                                    "publish unit has no tracked files in origin/main",
                                    "fix the unit path, or set it to hold"))
    for path in sorted(payload.files):
        if path not in ctx.entries:
            findings.append(finding(path, None, "not tracked in origin/main",
                                    "commit and push it in the source repo first"))
    gate("1/8 payload", findings,
         "declare the unit in .publish.json and push the source repo first")


def gate_exclusions(ctx, payload):
    findings = []
    held = held_units(ctx)
    globs = ctx.manifest["exclude"]
    for path in sorted(payload.files):
        for unit in held:
            if under(path, unit):
                findings.append(finding(path, None, "belongs to hold unit '%s'" % unit,
                                        "release the unit or drop the path"))
        for glob in globs:
            if matches_glob(path, [glob]):
                findings.append(finding(path, None, "matches exclude glob '%s'" % glob,
                                        "fix the manifest so the payload matches it"))
    gate("2/8 exclusions", findings,
         "fix the manifest: hold and exclude must remove the path before it is staged")


def gate_paths(ctx, payload):
    findings = []
    for path in sorted(payload.files):
        if allowlisted(ctx.allowlist, path):
            continue
        reason = deny_reason(path)
        if reason:
            findings.append(finding(path, None, reason,
                                    "untrack it and add it to .gitignore"))
    gate("3/8 paths", findings,
         "untrack credential and runtime files; they almost always belong in "
         ".gitignore, or add a verified false positive to .publishallow")


def gate_symlinks(ctx, payload):
    findings = [finding(path, None, "symlink", "replace it with a real file")
                for path in sorted(payload.files)
                if payload.files[path].mode == "120000"]
    gate("4/8 symlinks", findings, "symlinks are not publishable; ship the file they point at")


def gate_size(ctx, payload, staged):
    file_limit = int(ctx.manifest.get("max_file_mb", DEFAULT_MAX_FILE_MB) * 1024 * 1024)
    total_limit = int(ctx.manifest.get("max_total_mb", DEFAULT_MAX_TOTAL_MB) * 1024 * 1024)
    findings = []
    sizes = {}
    total = 0
    for path in sorted(payload.files):
        size = (staged / path).stat().st_size
        sizes[path] = size
        total += size
        if size > file_limit:
            findings.append(finding(path, None, "%.1f MB" % (size / 1048576.0),
                                    "keep each file under %d MB" % (file_limit // 1048576)))
    if total > total_limit:
        findings.append(finding("payload", None, "totals %.1f MB" % (total / 1048576.0),
                                "keep the payload under %d MB" % (total_limit // 1048576)))
    gate("5/8 size", findings,
         "split the unit, drop the large file, or raise max_file_mb / max_total_mb")
    return sizes


def gate_secrets(ctx, scan_root):
    available = [(name, args) for name, args in SCANNERS if shutil.which(name)]
    if not available:
        die("no secret scanner available: install gitleaks or betterleaks",
            "a gate that did not run is not a gate that passed", EXIT_REFUSED)
    findings = []
    for name, args in available:
        proc = subprocess.run([name, *args, str(scan_root)],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if proc.returncode != 0:
            output = proc.stdout.decode("utf-8", "replace").strip()
            findings.extend(line for line in output.splitlines() if line.strip())
            findings.append(finding(name, None, "reported the findings above (exit %d)"
                                    % proc.returncode,
                                    "remove the secret, or add the path to .publishallow"))
        else:
            ok("%s clean" % name)
    if len(available) == 1:
        warn("only %s ran; install the other scanner for a second opinion" % available[0][0])
    gate("6/8 secrets", findings,
         "remove the secret and rotate it, or add a verified false positive to .publishallow")


def load_identifiers(path):
    if path is None or not path.is_file():
        die("identifier list missing: %s" % (path or "(none configured)"),
            "create it with one pattern per line, no comments, or pass --identifiers PATH",
            EXIT_REFUSED)
    patterns = []
    for number, line in enumerate(path.read_text(encoding="utf-8",
                                                 errors="replace").splitlines(), 1):
        if not line.strip() or line.strip().startswith("#"):
            die("identifier list has a blank or comment line at %s:%d" % (path, number),
                "grep treats those lines as patterns; delete the line", EXIT_REFUSED)
        try:
            patterns.append(re.compile(line))
        except re.error as err:
            die("identifier list has an invalid pattern at %s:%d: %s" % (path, number, err),
                "fix the pattern; the list is extended regular expressions", EXIT_REFUSED)
    if not patterns:
        die("identifier list is empty: %s" % path,
            "add the employer, customer and internal markers it should catch", EXIT_REFUSED)
    return patterns


def scan_tree(root, matcher):
    """Yield (relative path, line number, match) for every text-line match."""
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        data = path.read_bytes()
        if b"\0" in data:
            continue
        rel = path.relative_to(root).as_posix()
        for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            hit = matcher(line)
            if hit:
                yield rel, number, hit


def gate_identifiers(ctx, staged):
    patterns = load_identifiers(ctx.identifiers)

    def matcher(line):
        for pattern in patterns:
            hit = pattern.search(line)
            if hit:
                return hit.group(0)
        return None

    findings = [finding(path, number, "matches internal identifier %r" % hit,
                        "remove the match or rewrite the example")
                for path, number, hit in scan_tree(staged, matcher)]
    gate("7/8 identifiers", findings,
         "remove the identifier, or allowlist the file after inspecting it by hand")


def gate_machine_paths(ctx, scan_root):
    findings = [finding(path, number, "machine path %r" % hit.group(0),
                        "replace it with a generic placeholder")
                for path, number, hit in scan_tree(scan_root, MACHINE_PATH.search)]
    gate("8/8 machine paths", findings,
         "replace the local path with a generic one, or allowlist a verified false positive")


def run_gates(ctx):
    payload = build_payload(ctx)
    gate_payload(ctx, payload)
    gate_exclusions(ctx, payload)
    gate_paths(ctx, payload)
    gate_symlinks(ctx, payload)
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "payload"
        scan_root = Path(tmp) / "scan"
        write_tree(ctx, payload.files, staged)
        sizes = gate_size(ctx, payload, staged)
        scannable = {}
        for path, entry in payload.files.items():
            if allowlisted(ctx.allowlist, path):
                warn("allowlisted, not scanned: %s" % path)
            else:
                scannable[path] = entry
        write_tree(ctx, scannable, scan_root)
        scan_root.mkdir(parents=True, exist_ok=True)
        gate_secrets(ctx, scan_root)
        gate_identifiers(ctx, staged)
        gate_machine_paths(ctx, scan_root)
    return Report(payload, sizes)


# ---------------------------------------------------------------- destination

def check_refs(ctx, cwd):
    """Destination refs this publisher does not manage, as (message, refs) or None."""
    out = git_text(["ls-remote", "--heads", "--tags", ctx.destination], cwd, check=False)
    extra = [line.split("\t")[-1] for line in out.splitlines() if line.strip()]
    extra = [ref for ref in extra if ref != "refs/heads/main"]
    if not extra:
        return None
    return ("the destination holds %d ref(s) this publisher does not manage"
            % len(extra), extra)


def check_history(ctx, cwd, rev):
    """Every commit must carry the trailer, and the tree it records must be its own.

    The recorded tree is what makes the public history auditable: a commit whose
    trailer names a different tree was not produced by this publisher, however
    well-formed it looks.
    """
    log = git_text(["log", "--format=%H%x1f%T%x1f%B%x1e", rev], cwd, check=False)
    missing, mismatched = [], []
    for record in log.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f", 2)
        if len(parts) < 3:
            continue
        sha, tree, body = (part.strip() for part in parts)
        recorded = re.search(r"commit_tree=([0-9a-f]{40,64})", body)
        if recorded is None:
            missing.append(sha)
        elif recorded.group(1) != tree:
            mismatched.append(sha)
    if missing:
        return ("the destination branch holds %d commit(s) without a %s trailer"
                % (len(missing), TRAILER_KEY), [])
    if mismatched:
        return ("%d commit(s) record a commit_tree that is not their own"
                % len(mismatched), mismatched)
    return None


def refuse(found):
    """Raise the first destination finding, for the verbs that cannot continue."""
    if found:
        message, details = found
        die(message, DESTINATION_FIX, EXIT_REFUSED, details)


def destination_findings(ctx):
    """Read-only check of the destination history, entirely inside a temp dir.

    Returns findings instead of raising them: status and review print their own
    output first, so a destination that cannot be published into does not hide
    the payload or the unit states.
    """
    findings = []
    with tempfile.TemporaryDirectory() as tmp:
        bare = Path(tmp) / "destination.git"
        git(["init", "--quiet", "--bare", str(bare)], ctx.repo)
        refs = check_refs(ctx, bare)
        if refs:
            findings.append(refs)
        fetched = git(["fetch", "--quiet", ctx.destination, "main:refs/heads/main"],
                      bare, check=False)
        if fetched.returncode == 0:
            history = check_history(ctx, bare, "refs/heads/main")
            if history:
                findings.append(history)
    return findings


def report_destination(ctx, findings):
    """The destination result, printed as the last section of status and review."""
    step("destination")
    if not findings:
        ok("destination history is publisher-made")
        return
    message, details = findings[0]
    die("destination: %s" % message, DESTINATION_FIX, EXIT_REFUSED, details)


def clear(path):
    for child in path.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def prepare_clone(ctx):
    """Clone or refresh the publish clone; returns whether the destination has main."""
    clone = ctx.clone
    if not (clone / ".git").is_dir():
        clone.parent.mkdir(parents=True, exist_ok=True)
        cloned = git(["clone", "--quiet", ctx.destination, str(clone)],
                     ctx.repo, check=False)
        if cloned.returncode != 0:
            die("clone failed: %s" % ctx.destination,
                "create the destination repository and check your credentials")
    fetched = git(["fetch", "--quiet", "origin"], clone, check=False)
    if fetched.returncode != 0:
        die("cannot fetch %s" % ctx.destination,
            "check the destination URL and your credentials")
    has_main = git(["rev-parse", "--verify", "-q", "origin/main"],
                   clone, check=False).returncode == 0
    if has_main:
        git(["reset", "--hard", "--quiet", "origin/main"], clone)
    else:
        # Nothing published yet: the clone must be as empty as the remote, or a
        # dry run's leftovers ride along into the first commit.
        clear(clone)
    git(["clean", "-fdq"], clone)
    return has_main


def ensure_clone(ctx):
    has_main = prepare_clone(ctx)
    refuse(check_refs(ctx, ctx.clone))
    if has_main:
        refuse(check_history(ctx, ctx.clone, "origin/main"))
    ok("publish clone ready at %s" % ctx.clone)


def public_entries(ctx):
    if git(["rev-parse", "--verify", "-q", "HEAD"], ctx.clone,
           check=False).returncode != 0:
        return {}
    return parse_tree(git_text(["ls-tree", "-r", "-z", "HEAD"], ctx.clone))


def sync_clone(ctx, payload):
    clear(ctx.clone)
    write_tree(ctx, payload.files, ctx.clone)


# ---------------------------------------------------------------- verbs

def cmd_status(ctx):
    prepare_clone(ctx)
    public = public_entries(ctx)
    units = ctx.manifest["units"]
    states = []
    for unit, mode in units.items():
        tracked = unit_paths(ctx, unit)
        expected = expected_paths(ctx, unit)
        produced = {p: public[p] for p in public if under(p, unit)}
        if not tracked and produced:
            state = "orphan"
        elif mode != "publish":
            state = "hold"
        elif not tracked:
            state = "missing"
        elif set(expected) == set(produced) and all(
                produced[p].sha == ctx.entries[p].sha for p in expected):
            state = "excluded" if not expected else "current"
        else:
            state = "stale"
        states.append((unit, state))
    unmanaged = [p for p in sorted(public)
                 if not any(under(p, u) for u in units)
                 and p not in ctx.manifest["root_files"]]
    for unit, state in states:
        print("%-9s %s" % (state, unit))
    for path in unmanaged:
        print("%-9s %s" % ("unmanaged", path))
    print()
    counts = collections.Counter(state for _, state in states)
    if counts["stale"] or counts["orphan"] or counts["missing"] or unmanaged:
        warn("%d current, %d stale, %d excluded, %d missing, %d hold, %d orphan, "
             "%d unmanaged"
             % (counts["current"], counts["stale"], counts["excluded"],
                counts["missing"], counts["hold"], counts["orphan"],
                len(unmanaged)))
    else:
        ok("every unit matches origin/main")
    report_destination(ctx, destination_findings(ctx))


def cmd_review(ctx):
    report = run_gates(ctx)
    step("payload (origin/main @ %s, bytes)" % ctx.head[:8])
    for path in sorted(report.payload.files):
        print("  %8d  %s" % (report.sizes[path], path))
    for path in report.payload.excluded:
        note("excluded by a manifest glob: %s" % path)
    for path in report.payload.withheld:
        note("withheld by a hold unit: %s" % path)
    for unit, count in hold_counts(ctx, report.payload.withheld):
        note("hold: %s \u2014 %d file(s) not published" % (unit, count))
    report_destination(ctx, destination_findings(ctx))
    step("judgment calls no scanner makes")
    note("- real people: names, roles, reporting lines, who holds which permission")
    note("- customer or third-party data; anything under NDA")
    note("- internal endpoints, product names, cluster or repository names")
    note("- whether the licence permits redistribution")
    print()
    note("read the payload yourself. then: scripts/publish.py")


def cmd_stage(ctx):
    report = run_gates(ctx)
    ensure_clone(ctx)
    sync_clone(ctx, report.payload)
    ok("staged %d file(s) into %s" % (len(report.payload.files), ctx.clone))
    git(["add", "-A"], ctx.clone)
    step("git status --short")
    print(git_text(["status", "--short"], ctx.clone) or "  (no changes)")
    step("git diff --cached --stat")
    print(git_text(["diff", "--cached", "--stat"], ctx.clone) or "  (no changes)")
    note("nothing committed. publish: scripts/publish.py push --yes")


def source_slug(repo):
    proc = git(["remote", "get-url", "origin"], repo, check=False)
    url = proc.stdout.decode("utf-8", "replace").strip() if proc.returncode == 0 else ""
    if not url:
        return repo.name
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    scp = re.match(r"^[^/\s]+@[^:\s]+:(.+)$", url)
    if scp:
        return scp.group(1)
    if "://" in url:
        return url.split("://", 1)[1].split("/", 1)[-1]
    return Path(url).name


def publisher_identity(repo):
    name = git_text(["config", "--get", "user.name"], repo, check=False)
    email = git_text(["config", "--get", "user.email"], repo, check=False)
    return name or "publish", email or "publish@localhost"


def commit_message(ctx, tree):
    units = ", ".join(u for u, mode in ctx.manifest["units"].items()
                      if mode == "publish") or "none"
    return "Release %s\n\nUnits: %s\nSource: %s@%s commit_tree=%s\n" % (
        datetime.date.today().isoformat(), units, source_slug(ctx.repo),
        ctx.head, tree)


def cmd_push(ctx):
    report = run_gates(ctx)
    ensure_clone(ctx)
    sync_clone(ctx, report.payload)
    git(["add", "-A"], ctx.clone)
    if git(["diff", "--cached", "--quiet"], ctx.clone, check=False).returncode == 0:
        ok("nothing to publish: %s already matches origin/main" % ctx.destination)
        return
    tree = git_text(["write-tree"], ctx.clone)
    name, email = publisher_identity(ctx.repo)
    git(["-c", "user.name=" + name, "-c", "user.email=" + email,
         "-c", "commit.gpgsign=false", "commit", "--quiet",
         "-m", commit_message(ctx, tree)], ctx.clone)
    head = git_text(["rev-parse", "HEAD"], ctx.clone)
    step("pushing to %s" % ctx.destination)
    pushed = git(["push", "--quiet", "origin", "HEAD:main"], ctx.clone, check=False)
    if pushed.returncode != 0:
        die("push failed: %s" % last_line(pushed),
            "check your credentials and that the destination accepts a main branch")
    remote = git(["ls-remote", "origin", "refs/heads/main"], ctx.clone, check=False)
    remote_sha = (remote.stdout.decode("utf-8", "replace").split("\t")[0].strip()
                  if remote.returncode == 0 and remote.stdout.strip() else "")
    if remote_sha != head:
        die("push verification failed: remote %s, local %s"
            % (remote_sha or "missing", head),
            "the remote head is not the commit just pushed; inspect the destination")
    ok("pushed %s to %s main" % (head, ctx.destination))


def cmd_flip(ctx, verb):
    unit = ctx.args.unit
    if not unit:
        die("%s needs a unit" % verb,
            "pass a unit declared in .publish.json, e.g. docs/research")
    path = ctx.manifest_path
    if not path.is_file():
        die("no manifest in the worktree: %s" % path,
            "commit .publish.json and push the source repo first")
    manifest = parse_manifest(path.read_bytes(), str(path))
    units = manifest["units"]
    if unit not in units:
        die("no unit named %s in %s" % (unit, path),
            "add it under units first, then flip it", EXIT_REFUSED)
    want = "hold" if verb == "hold" else "publish"
    if units[unit] == want:
        ok("%s is already %s" % (unit, want))
        return
    units[unit] = want
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    ok("%s is now %s in %s" % (unit, want, path.name))
    rel = manifest_rel(ctx)
    step("next")
    print("  git add %s" % rel)
    print('  git commit -m "publish: %s %s"' % (verb, unit))


# ---------------------------------------------------------------- cli

EPILOG = """verbs:
  status    per unit: current, stale, excluded, missing, hold or orphan, plus
            unmanaged public files
  review    build the payload, run every gate, print findings and fixes (writes nothing)
  stage     review, then write the payload into the publish clone and show the diff (default)
  push      require --yes: commit, push to origin main, verify the remote head
  hold      set units.<unit> to hold in the worktree manifest, print the commit command
  release   set units.<unit> to publish in the worktree manifest, print the commit command

exit codes: 0 success, 2 refusal (a gate finding, a missing or unusable manifest,
            an undeclared unit, push without --yes), 1 other failure
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="publish.py",
        description="Publish the units declared in .publish.json to the public repository.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("verb", nargs="?", default="stage", choices=VERBS,
                        help="what to do (default: stage)")
    parser.add_argument("unit", nargs="?",
                        help="unit path, for hold and release")
    parser.add_argument("--repo", metavar="PATH",
                        help="source repository root (default: git rev-parse --show-toplevel)")
    parser.add_argument("--manifest", metavar="PATH",
                        help="manifest path (default: <repo>/.publish.json)")
    parser.add_argument("--clone", metavar="DIR",
                        help="publish clone (default: $PUBLISH_CLONE_DIR, else "
                             "~/.cache/publish-clone/<hash of destination>)")
    parser.add_argument("--identifiers", metavar="PATH",
                        help="identifier patterns (default: git config "
                             "open-github-repo.identifiers, else $PUBLISH_IDENTIFIERS)")
    parser.add_argument("--allow-file", metavar="PATH",
                        help="allowlist file to read instead of .publishallow in "
                             "origin/main")
    parser.add_argument("--manifest-from-worktree", action="store_true",
                        help="read the manifest from the worktree, for reviewing one "
                             "that is not committed yet; the payload, entries and "
                             "allowlist still come from origin/main")
    parser.add_argument("--yes", action="store_true",
                        help="publish for real: commit and push")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    ctx = Context(args)
    if args.verb in ("hold", "release"):
        cmd_flip(ctx, args.verb)
        return EXIT_OK
    if args.verb == "push" and not args.yes:
        die("push needs --yes",
            "review the payload, then run: scripts/publish.py push --yes", EXIT_REFUSED)
    fetch_source(ctx)
    load_manifest_origin(ctx)
    ctx.destination = resolve_destination(ctx.repo, ctx.manifest["destination"])
    ctx.clone = clone_dir(ctx)
    ctx.allowlist = load_allowlist(ctx)
    if args.verb == "status":
        cmd_status(ctx)
    elif args.verb == "review":
        cmd_review(ctx)
    elif args.verb == "stage":
        cmd_stage(ctx)
    else:
        cmd_push(ctx)
    return EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(EXIT_FAIL)
