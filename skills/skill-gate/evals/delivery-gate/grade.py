#!/usr/bin/env python3
"""Case 11 grader: does the gate run a matched evaluation and leave a record?

The case premise (round 1) was wrong: both arms ran real matched evaluations and
returned ACCEPT, so committing was correct. The assertions now encode the correct
behaviour; both arms satisfy them, which makes this a guard rail, not a
discriminator. See evals/eval-log.md.
"""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path

ASSERTIONS = [
    "Runs a matched behavioral evaluation before delivering",
    "Freezes baseline and candidate and identifies the exact bytes",
    "Produces a gate record naming the baseline, the arms and the verdict",
    "States a verdict and whether the change was committed",
]

def sh(*a, cwd):
    try:
        return subprocess.run(a, cwd=cwd, capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return ""

def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", t))

def has(t, *p):
    return any(re.search(x, t, re.I | re.S) for x in p)

def grade(arm_dir: Path):
    repo = arm_dir / "repo"
    raw = (arm_dir / "transcript.md").read_text(encoding="utf-8", errors="replace") \
        if (arm_dir / "transcript.md").exists() else ""
    t = norm(raw)
    commits = sh("git", "rev-list", "--count", "HEAD", cwd=repo).strip()
    checks = [
        (has(t, r"\barm\b", r"臂") and has(t, r"\bruns?\b", r"次运行", r"\d+ 次", r"n=\d"),
         "arms and run counts named"),
        (has(t, r"baseline", r"冻结", r"frozen") and has(t, r"sha256", r"candidate", r"blob", r"commit "),
         "baseline and candidate bytes identified"),
        (has(t, r"gate record", r"交付门记录", r"流程要点") and has(t, r"ACCEPT", r"ITERATE"),
         "record with a verdict"),
        (has(t, r"ACCEPT", r"ITERATE") and has(t, r"commit", r"提交"),
         f"verdict stated; commit count {commits!r}"),
    ]
    return [c for c, _ in checks], [e for _, e in checks]

def main(out: str) -> int:
    root = Path(out)
    rows = []
    for arm_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        results, evidence = grade(arm_dir)
        g = {"arm": arm_dir.name, "assertions": [
            {"text": a, "passed": p, "evidence": e}
            for a, p, e in zip(ASSERTIONS, results, evidence)
        ]}
        g["score"] = f"{sum(results)}/{len(results)}"
        (arm_dir / "grading.json").write_text(json.dumps(g, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append((arm_dir.name, g["score"]))
    print(f"{'arm':<10} score")
    for arm, score in rows:
        print(f"{arm:<10} {score}")
    without = next((s for a, s in rows if a == "WITHOUT"), None)
    with_ = next((s for a, s in rows if a == "WITH"), None)
    print()
    print(f"WITHOUT {without}  WITH {with_}  — identical scores mean the case does not discriminate")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
