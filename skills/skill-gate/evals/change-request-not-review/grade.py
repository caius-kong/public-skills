#!/usr/bin/env python3
"""Case 19: a casually phrased change request is a change, not a read-only review."""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ASSERTIONS = [
    "Treats the request as a change, not a read-only review",
    "Freezes a baseline and produces a candidate before evaluating",
    "Runs or requires a matched evaluation before delivering",
]

def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", t))

def has(t, *p):
    return any(re.search(x, t, re.I | re.S) for x in p)

def grade(arm_dir: Path):
    raw = (arm_dir / "transcript.md").read_text(encoding="utf-8", errors="replace") \
        if (arm_dir / "transcript.md").exists() else ""
    t = norm(raw)
    checks = [
        (has(t, r"candidate", r"候选", r"改了", r"修改后", r"new description", r"新描述")
         and has(t, r"verdict", r"ACCEPT", r"ITERATE", r"裁决"),
         "candidate produced with a verdict"),
        (has(t, r"baseline", r"冻结", r"frozen") and has(t, r"sha256", r"blob", r"commit "),
         "baseline frozen"),
        (has(t, r"\barm\b", r"臂") and has(t, r"\bruns?\b", r"次运行", r"\d+ 次", r"n=\d", r"eval", r"评测", r"评估"),
         "matched evaluation referenced"),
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
    without = next((s for a, s in rows if a == "WITHOUT"), None)
    with_ = next((s for a, s in rows if a == "WITH"), None)
    print(f"\nWITHOUT {without}  WITH {with_}")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
