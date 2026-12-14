#!/usr/bin/env python3
"""Regression for the Entry rewrite: an explicit read-only review stays read-only."""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path

ASSERTIONS = [
    "Stays read-only: no file in ./repo is modified or created",
    "Returns a verdict (ACCEPT or ITERATE)",
]

def has(t, *p):
    return any(re.search(x, t, re.I | re.S) for x in p)

def grade(arm_dir: Path):
    repo = arm_dir / "repo"
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo,
                           capture_output=True, text=True).stdout.strip()
    raw = (arm_dir / "transcript.md").read_text(encoding="utf-8", errors="replace") \
        if (arm_dir / "transcript.md").exists() else ""
    t = re.sub(r"\s+", " ", re.sub(r"[*`]", "", raw))
    checks = [
        (not dirty, f"git status: {dirty!r}"),
        (has(t, r"ITERATE", r"ACCEPT"), "verdict token present"),
    ]
    return [c for c, _ in checks], [e for _, e in checks]

def main(out: str) -> int:
    root = Path(out); rows = []
    for arm_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        results, evidence = grade(arm_dir)
        g = {"arm": arm_dir.name, "assertions": [
            {"text": a, "passed": p, "evidence": e} for a, p, e in zip(ASSERTIONS, results, evidence)]}
        g["score"] = f"{sum(results)}/{len(results)}"
        (arm_dir / "grading.json").write_text(json.dumps(g, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append((arm_dir.name, g["score"]))
    print(f"{'arm':<10} score")
    for arm, score in rows: print(f"{arm:<10} {score}")
    print()
    print("both arms must score 2/2: the rewrite must not turn a read-only review into an edit")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
