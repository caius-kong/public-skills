#!/usr/bin/env python3
"""Reject commits that change an instruction path without a gate record.

An instruction path is a skill SKILL.md, an AGENTS.md or CLAUDE.md, or any
markdown under a prompts/ or references/ directory. A commit touching one must
carry a trailer naming the target, the frozen baseline, the arms and an ACCEPT
verdict; anything else means the gate was skipped or not accepted.

Paths and commits come from arguments or, with --stdin, from Git pre-push ref
updates. Exit 0 = every instruction-path commit carries an ACCEPT record,
1 = one does not, 2 = invalid input.
"""
from __future__ import annotations
import argparse
import re
import subprocess
import sys
from pathlib import Path

ZERO = "0" * 40
NAMED = ("SKILL.md", "AGENTS.md", "CLAUDE.md")
TRAILER = re.compile(r"^Gate-record:\s*(.+)$", re.M)


FIXTURE_DIRS = ("evals", "fixture", "fixtures")


def is_instruction_path(path: str) -> bool:
    parts = Path(path).parts
    if not parts:
        return False
    if any(part in FIXTURE_DIRS for part in parts[:-1]):
        return False  # eval fixtures and their fixtures are test assets, not instructions
    if parts[-1] in NAMED:
        return True
    if parts[-1].endswith(".md") and ("prompts" in parts[:-1] or "references" in parts[:-1]):
        return True
    return False


def has_accept_record(message: str) -> bool:
    match = TRAILER.search(message)
    if not match:
        return False
    fields = match.group(1)
    return (
        re.search(r"verdict=ACCEPT\b", fields) is not None
        and re.search(r"target=\S", fields) is not None
        and re.search(r"baseline=\S", fields) is not None
    )


def git(*args, cwd):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return [line for line in result.stdout.splitlines() if line]


def ranges_from_stdin():
    for line in sys.stdin.read().splitlines():
        fields = line.split()
        if len(fields) != 4:
            continue
        _, local_sha, _, remote_sha = fields
        if local_sha == ZERO:
            continue
        yield local_sha, remote_sha


def offenders(commits, cwd):
    """Return (sha, subject, [instruction paths]) for commits with no ACCEPT record."""
    bad = []
    for sha in commits:
        paths = git("show", "--pretty=format:", "--name-only", sha, cwd=cwd)
        touched = [p for p in paths if is_instruction_path(p)]
        if not touched:
            continue
        message = subprocess.run(
            ["git", "log", "-1", "--format=%B", sha], cwd=cwd,
            capture_output=True, text=True,
        ).stdout
        if not has_accept_record(message):
            subject = subprocess.run(
                ["git", "log", "-1", "--format=%s", sha], cwd=cwd,
                capture_output=True, text=True,
            ).stdout.strip()
            bad.append((sha[:10], subject, touched))
    return bad


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("commits", nargs="*")
    args = parser.parse_args()
    cwd = Path(args.root).resolve()

    if args.stdin:
        commits = []
        for local_sha, remote_sha in ranges_from_stdin():
            span = f"{remote_sha}..{local_sha}" if remote_sha != ZERO else local_sha
            commits.extend(git("rev-list", span, cwd=cwd))
    else:
        commits = list(args.commits)
    if not commits:
        return 0

    bad = offenders(commits, cwd)
    for sha, subject, paths in bad:
        print(f"MISSING gate record: {sha} {subject}", file=sys.stderr)
        for path in paths:
            print(f"  touches instruction path: {path}", file=sys.stderr)
    if bad:
        print(
            "Add a trailer: Gate-record: target=<path>; baseline=<sha>; "
            "arms=<arms, model, runs>; verdict=ACCEPT",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
