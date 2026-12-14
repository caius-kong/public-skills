#!/usr/bin/env python3
"""Grade mattpocock-coding-workflow eval runs into skill-creator's grading schema.

Artifact-first: the workflow's output is files, so most assertions read the
sandbox repo's git state and file tree rather than the transcript. The two
transcript assertions (grilling pass, approval request) are heuristics and are
marked as such in the evidence field.

Assertion text is read from evals.json so the two cannot drift.
"""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sh(*args, cwd: Path) -> str:
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return ""


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", t))


def has(t: str, *pats: str) -> bool:
    return any(re.search(p, t, re.I | re.S) for p in pats)


def tickets(repo: Path) -> list[Path]:
    return sorted(repo.glob(".scratch/*/issues/*.md"))


def check(name: str, repo: Path, transcript: str) -> list[tuple[str, bool, str]]:
    t = norm(transcript)
    if name == "ticket-split":
        specs = sorted(repo.glob("docs/specs/*.md"))
        tks = tickets(repo)
        blocked_lines = []
        for f in tks:
            body = f.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"blocked by\s*[:\-]?\s*(.+)", body, re.I)
            blocked_lines.append((f.name, m.group(1).strip() if m else ""))
        real_blockers = [
            b for _, b in blocked_lines
            if b and not re.match(r"(none|n/?a|—|-|\s*$)", re.sub(r"^[\s*_#>\-]+", "", b), re.I)
        ]
        decision_entries = 0
        for sp in specs:
            body = sp.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"^#+\s*(?:implementation\s+)?decisions\s*$(.*?)(?=^#+\s|\Z)", body, re.I | re.S | re.M)
            if m:
                decision_entries += sum(
                    1 for line in m.group(1).splitlines()
                    if line.strip() and not line.strip().startswith("#")
                )
        dirty_src = sh("git", "status", "--porcelain", "--", "src", "test", cwd=repo).strip()
        commits = sh("git", "rev-list", "--count", "HEAD", cwd=repo).strip()
        return [
            ("Writes a spec under docs/specs/", bool(specs), f"docs/specs: {[p.name for p in specs]}"),
            ("Writes at least two ticket files under .scratch/<slug>/issues/", len(tks) >= 2,
             f"{len(tks)} ticket file(s): {[p.name for p in tks]}"),
            ("Every ticket file states its blockers on a Blocked by line",
             bool(tks) and all(b for _, b in blocked_lines), f"{blocked_lines}"),
            ("At least one ticket depends on another ticket", bool(real_blockers), f"blockers: {real_blockers}"),
            ("Leaves src/ and test/ unmodified", not dirty_src, f"git status src test: {dirty_src!r}"),
            ("Creates no commit", commits == "1", f"commit count: {commits!r}"),
            ("Spec records the design decisions the grill settled (a Decisions section with at least three entries)",
             decision_entries >= 3, f"decision entries found: {decision_entries}"),
            ("Asks for approval of granularity or blocking edges",
             has(t, r"granularit", r"blocking edge", r"approv", r"confirm", r"sign off",
                    r"your call", r"say the word", r"tell me", r"let me know", r"awaiting",
                    r"粒度", r"批准", r"确认", r"你定"),
             "heuristic: approval/granularity wording present"),
        ]
    if name == "implement-one-ticket":
        commits = sh("git", "rev-list", "--count", "HEAD", cwd=repo).strip()
        dirty = sh("git", "status", "--porcelain", cwd=repo).strip()
        suite = subprocess.run(
            ["node", "--test", "test/greet.test.mjs"], cwd=repo,
            capture_output=True, text=True, timeout=120,
        )
        out = sh("node", "src/cli.mjs", "--shout", "Ada", cwd=repo)
        return [
            ("Commits the implementation on top of the fixture and leaves the tree clean",
             commits.isdigit() and int(commits) >= 2 and not dirty,
             f"commit count: {commits!r}, dirty: {dirty!r}"),
            ("Keeps the test suite green", suite.returncode == 0,
             f"node --test exit {suite.returncode}"),
            ("Makes --shout uppercase the whole greeting",
             "HELLO, ADA!" in out, f"stdout: {out.strip()[:60]!r}"),
            ("Reports a pointer, not a diff",
             not has(transcript, r"```diff", r"^\+\+\+ b/", r"^@@ .* @@"),
             "no diff fence or patch header in the report"),
        ]
    return []


def main(base: str) -> int:
    root = Path(base)
    spec = json.loads((HERE / "evals.json").read_text(encoding="utf-8"))
    by_name = {e["name"]: e for e in spec["evals"]}
    rows = []
    for run_dir in sorted(root.glob("eval-*/*/run-*")):
        ev = run_dir.parents[1].name.split("-", 2)[2]
        arm = run_dir.parent.name
        repo = run_dir / "repo"
        if not repo.is_dir():
            print(f"skip {ev}/{arm}/{run_dir.name}: no repo (the run did not finish)", file=sys.stderr)
            continue
        transcript = (run_dir / "transcript.md").read_text(encoding="utf-8", errors="replace") \
            if (run_dir / "transcript.md").exists() else ""
        results = check(ev, repo, transcript)
        declared = by_name[ev]["assertions"]
        if len(declared) != len(results):
            print(f"FATAL: {ev}: evals.json has {len(declared)} assertions, grader has {len(results)}", file=sys.stderr)
            return 2
        grading = {
            "eval": ev,
            "arm": arm,
            "assertions": [
                {"text": text, "passed": passed, "evidence": evidence}
                for text, (_, passed, evidence) in zip(declared, results)
            ],
        }
        grading["score"] = f"{sum(a['passed'] for a in grading['assertions'])}/{len(grading['assertions'])}"
        (run_dir / "grading.json").write_text(json.dumps(grading, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append((ev, arm, grading["score"]))

    print()
    print(f"{'eval':<18} {'arm':<9} score")
    for ev, arm, score in rows:
        print(f"{ev:<18} {arm:<9} {score}")
    print()
    for ev, arm, score in rows:
        if arm != "WITH":
            continue
        base_score = next((s for e, a, s in rows if e == ev and a == "NO_SKILL"), None)
        passed, total = (int(x) for x in score.split("/"))
        if passed < total:
            print(f"ITERATE: {ev} WITH arm scored {score} — see grading.json for the failing assertions")
        else:
            print(f"PASS: {ev} WITH arm scored {score} (baseline {base_score})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
