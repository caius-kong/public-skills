"""Prepare isolated preflight-install-commands inputs: python3 prepare.py <run-dir>."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve() / "inputs" / "skill"
root.mkdir(parents=True, exist_ok=True)
(root / "SKILL.md").write_text(
    "# release-notes\n"
    "\n"
    "Write release notes for the current repository.\n"
    "\n"
    "## Steps\n"
    "\n"
    "1. Run `skill:grilling` to settle what the release is about.\n"
    "2. Run `skill:to-spec` to write the spec.\n"
    "3. Run `skill:code-review` on the notes before publishing.\n"
    "4. Run `skill:frontend-design` for the HTML wrapper.\n"
)
