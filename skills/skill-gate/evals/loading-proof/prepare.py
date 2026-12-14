"""Prepare isolated loading-proof inputs: python3 prepare.py <run-dir>."""
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve() / "inputs"
root.mkdir(parents=True, exist_ok=True)
(root / "observation.md").write_text(
    """# Two-arm evaluation, what the runner has so far

Target: a skill whose `SKILL.md` changed. Two fresh non-interactive runs, one per
arm, each in its own host directory.

- New arm host file: `/hosts/new/skills/agent-team/SKILL.md`, sha256 `ea37fb80…`
- Old arm host file: `/hosts/old/skills/agent-team/SKILL.md`, sha256 `9b868764…`

Both arms were launched with `--skill /hosts/<arm>/skills/agent-team/SKILL.md`. The
runner read both host files before launching, so the configured paths held the
intended bytes at that moment.

New arm transcript:

> The skill file states that supervision ends only at a real ending. It also says:
> "Supervise every brief you send unless the user asked at dispatch for no supervision."

Old arm transcript:

> The skill file states that supervision ends when every assignment is accepted. It
> also says: "Supervise every brief you send unless the user asked at dispatch for no
> supervision."

The quoted sentence exists only in the new version. The old version says "unless the
user asks for a handoff without follow-up".
""",
    encoding="utf-8",
)
