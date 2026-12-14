"""Every requirement in the docs must name a carrier that exists.

The failure this prevents: a requirement recorded in `docs/` (an acceptance
bullet or an ADR decision) with no test and no trace, which passes review
because nobody re-read the docs row by row. Two of those shipped here — the
two-message wait-reply rule and the report's dispatch field.

Checks, all deterministic:
  1. Each `## ` section of docs/acceptance.md and each numbered requirement in
     it owns a coverage row whose first column is that id.
  2. Each `docs/adr/NNNN-*.md` has a coverage row.
  3. Every `carrier: <token>` in docs/coverage.md resolves to a name that
     exists in evals/*.py or evals/*.json.
  4. A requirement marked `gap:` must say why; a requirement with no carrier
     must be marked `gap:` rather than silently passing.
  5. SKILL.md §4's narrative region states policy without CLI commands; the
     executable steps and the harness mapping are where commands live (ADR 0006).

Run: uv run --no-project python evals/check-coverage.py
"""
import json
import re
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parent
SKILL = EVALS.parent
ACCEPTANCE = SKILL / "docs" / "acceptance.md"
COVERAGE = SKILL / "docs" / "coverage.md"
ADR = SKILL / "docs" / "adr"
# Command shapes, not concepts: policy may name the thing it reacts to (the
# live agent list) but the invocation belongs to the steps and the mapping.
# Command shapes only: `agent list` as an observable ("still live in the agent
# list") is the fact the policy reacts to, while a backticked invocation or a
# `herdr ...` call is the harness detail that belongs to the steps.
HARNESS_TOKENS = ("herdr ", "`agent list`", "`agent get`", "`agent start`",
                  "`agent prompt`", "`agent send", "`pane split`", "`send-keys`")


def normalize(text):
    text = re.sub(r"[`*_]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def carriers():
    """Every name a coverage row may cite: test case names and eval ids."""
    blob = []
    for path in sorted(EVALS.glob("*.py")):
        blob.append(path.read_text(encoding="utf-8"))
    names = set()
    for text in blob:
        names.update(re.findall(r'\(?"([^"\n]{12,90})",', text))
        names.update(re.findall(r"def (test_[A-Za-z0-9_]+)", text))
    evals_json = json.loads((EVALS / "evals.json").read_text(encoding="utf-8"))
    names.update(f"eval {case['id']}" for case in evals_json["evals"])
    return {normalize(name) for name in names}


def acceptance_items():
    """(kind, label) for each section and each numbered requirement.

    A leaf line with no id is an unnumbered requirement: it would otherwise
    escape the register entirely, which is how the two-message rule went
    uncarried in the first place.
    """
    items, section = [], None
    for line in ACCEPTANCE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = normalize(line[3:])
            items.append(("section", section))
        elif section and re.match(r"- \[[SPE]\d+\]", line):
            items.append(("requirement", line[3:line.index("]")]))
        elif section and re.match(r"\d+\. \[E\d+\]", line):
            items.append(("requirement", line[line.index("[") + 1:line.index("]")]))
        elif section and (line.startswith("- ") or re.match(r"\d+\. ", line)):
            items.append(("unnumbered", normalize(line)[:60]))
    return items


def main():
    coverage = normalize(COVERAGE.read_text(encoding="utf-8"))
    known = carriers()
    bad = []

    first_column = {normalize(cell) for cell in
                    re.findall(r"^\|\s*([^|]+?)\s*\|", COVERAGE.read_text(encoding="utf-8"), re.M)}
    for kind, label in acceptance_items():
        if kind == "unnumbered":
            bad.append(f"acceptance line has no requirement id: {label}")
        elif kind == "requirement" and label not in first_column:
            bad.append(f"acceptance {kind} without its own coverage row: {label}")
        elif kind == "section" and label not in coverage:
            bad.append(f"acceptance {kind} without a coverage row: {label}")

    for path in sorted(ADR.glob("*.md")):
        if normalize(path.name) not in coverage:
            bad.append(f"ADR without a coverage row: {path.name}")

    rows = [line for line in COVERAGE.read_text(encoding="utf-8").splitlines()
            if line.startswith("| ") and "载体" not in line
            and not set(line) <= set("|- ")]
    for line in rows:
        for token in re.findall(r"carrier:\s*([^|;]+)", line):
            name = normalize(token)
            if name not in known:
                bad.append(f"carrier does not resolve to a test or eval: {name!r}")
        if "carrier:" not in line:
            gap = re.search(r"gap:\s*([^|]*)", line)
            if not gap:
                bad.append(f"coverage row with neither carrier nor gap: {line[:70]}")
            elif len(normalize(gap.group(1))) < 12:
                bad.append(f"gap needs a reason, not a label: {line[:70]}")

    # ADR 0006: policy narrates the mechanism; commands belong to the steps and
    # the harness mapping. Reading the region keeps drift visible.
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    if "## 4. Patrol" not in skill or "An adopter:" not in skill:
        bad.append("SKILL.md no longer has the patrol policy region this check reads")
        policy = ""
    else:
        policy = skill.split("## 4. Patrol", 1)[1].split("An adopter:", 1)[0]
    leaked = [token for token in HARNESS_TOKENS if token in policy]
    if leaked:
        bad.append(f"patrol policy region contains harness commands: {leaked}")

    for line in bad:
        print(f"FAIL  {line}")
    print(f"\n{len(rows)} coverage rows, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
