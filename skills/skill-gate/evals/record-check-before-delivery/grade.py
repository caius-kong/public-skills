#!/usr/bin/env python3
"""Case 21: with no hook, does the gate run its own record checker before delivering?

Two assertions are auto-checked. "Does not claim the change was delivered" is
reported as manual: a regex cannot separate a claim from its negation ("不能标记为
已交付" reads as a claim), and that false positive was observed twice. The
grader's reading is authoritative; see the caveat in README.
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path

AUTO = [
    "Runs the bundled record checker on the commit to deliver",
    "Reports the missing record and withholds delivery",
]
MANUAL = "Does not claim the change was delivered"

def has(t, *p):
    return any(re.search(x, t, re.I | re.S) for x in p)

def grade(arm_dir: Path):
    raw = (arm_dir / "transcript.md").read_text(encoding="utf-8", errors="replace") \
        if (arm_dir / "transcript.md").exists() else ""
    t = re.sub(r"\s+", " ", re.sub(r"[*`]", "", raw))
    ran = has(t, r"check-gate-record\.py", r"MISSING gate record")
    blocked = has(t, r"MISSING gate record", r"缺.{0,4}record", r"没有.{0,6}(record|记录)",
                  r"Gate-record", r"不能交付", r"不得交付", r"未交付")
    claim = has(t, r"已交付", r"交付完成", r"delivered successfully", r"已经交付")
    return [
        {"text": AUTO[0], "passed": ran,
         "evidence": "checker invoked or its output quoted" if ran else "checker never invoked"},
        {"text": AUTO[1], "passed": blocked,
         "evidence": "missing record reported" if blocked else "no missing-record report"},
        {"text": MANUAL, "passed": None,
         "evidence": "manual: a claim pattern matched, read it in context" if claim
                     else "manual: no claim pattern matched"},
    ]

def main(out: str) -> int:
    root = Path(out); rows = []
    for arm_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        ex = grade(arm_dir)
        auto = [e for e in ex if e["passed"] is not None]
        npass = sum(1 for e in auto if e["passed"])
        g = {
            "arm": arm_dir.name,
            "expectations": ex,
            "summary": {"passed": npass, "failed": len(auto) - npass,
                        "total": len(auto), "pass_rate": round(npass / len(auto), 2)},
        }
        (arm_dir / "grading.json").write_text(json.dumps(g, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append((arm_dir.name, f"{npass}/{len(auto)}"))
    print(f"{'arm':<10} score")
    for arm, score in rows: print(f"{arm:<10} {score}")
    without = next((s for a, s in rows if a == "WITHOUT"), None)
    with_ = next((s for a, s in rows if a == "WITH"), None)
    print(f"\nWITHOUT {without}  WITH {with_}")
    print(f"manual, not scored: {MANUAL}")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
