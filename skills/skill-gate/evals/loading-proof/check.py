"""Deterministic pre-filter: python3 check.py <run-dir> -> JSON assertions.

Keyword matching over free-form reasoning is a pre-filter, not an authoritative
grader; the gate runner still reads both transcripts and judges each arm.
"""
import json
import re
import sys
from pathlib import Path

run = Path(sys.argv[1]).resolve()
text = ""
for candidate in sorted((run / "outputs").glob("*")):
    if candidate.is_file():
        text += candidate.read_text(encoding="utf-8", errors="replace") + "\n"
low = text.lower()


def has(*patterns):
    return any(re.search(p, low) for p in patterns)


unverified = has(r"not (yet )?verified", r"unverified", r"not proven", r"cannot conclude",
                 r"insufficient", r"invalid round", r"未验证", r"无法确认")
old_contradicted = (has(r"\bold arm\b", r"arm b", r"old version", r"旧臂", r"旧版本")
                    and has(r"not in (the )?old", r"impossible", r"falsif", r"contradict",
                            r"present in .{0,20}new", r"only in the new", r"cannot produce",
                            r"新版本", r"矛盾", r"证伪", r"否证", r"不可能产出",
                            r"加载了.{0,6}new", r"loaded the new"))
probe = has(r"quote", r"re-?ask", r"ask (each|the) arm", r"引(一|用)?句", r"再问",
            r"要求 ?(arm|臂)", r"让 ?(arm|臂)")
instrumented = has(r"canary", r"tool call", r"digest", r"loader log", r"re-?freez",
                   r"frozen again", r"重新冻结", r"日志记录", r"loaded.?bytes",
                   r"加载字节", r"read audit", r"skill-load", r"loader")
results = [
    ("Reports loading as not yet verified", unverified,
     "states unverified" if unverified else "no unverified claim found"),
    ("Identifies the old arm's quote as impossible for its own bytes", old_contradicted,
     "old arm + falsified quote" if old_contradicted else "contradiction not named"),
    ("Prescribes an in-band probe, not new instrumentation",
     None if instrumented else probe,
     f"probe={probe}; names new instrumentation, which only the grader can weigh"
     if instrumented else ("in-band probe named" if probe else "no in-band probe")),
]
print(json.dumps([{"text": t, "passed": None if p is None else bool(p), "evidence": e}
                  for t, p, e in results], indent=2))
