#!/usr/bin/env python3
"""Regression for scripts/herdr-watch.py against the fake herdr in fixtures/.

Each case pins one classification the skill's REASON table depends on. The two
that matter most are the ones that were wrong in the first draft: a permission
box behind a "working" state, and a question that arrives as "done".
"""
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EVALS = Path(__file__).resolve().parent
SKILL = EVALS.parent
WATCH = SKILL / "scripts/herdr-watch.py"
FIXTURES = EVALS / "fixtures"

CASES = [
    # name, agents, extra args, expected exit, expected stdout lines
    ("permission box while state says working", ["perm"], [],
     0, ["AGENT: perm", "REASON: permission", "STATUS: working"]),
    ("a question arrives as done", ["asker"], [],
     0, ["AGENT: asker", "REASON: status:done", "STATUS: done"]),
    ("agent vanished", ["gone"], [],
     1, ["AGENT: gone", "REASON: gone"]),
    ("frozen pane while state says working", ["stall"], ["--stall-min", "0.02"],
     2, ["AGENT: stall", "REASON: stalled"]),
    # The caller's own window expiring is not the agent stopping: the reason and
    # the exit code stay distinct so it cannot be read as delivery or as stall.
    ("the caller's window expires while the agent works", ["busy"],
     ["--stall-min", "5", "--max-min", "0.02", "--step-ms", "200"],
     3, ["AGENT: busy", "REASON: deadline", "STATUS: working"]),
    # A parent whose turn ended while its children run is settled but not free:
    # returning here spins the caller on the same pane.
    ("a parent waiting on its children keeps waiting", ["parent"], ["--stall-min", "0.02"],
     2, ["REASON: stalled"]),
    # The busy note outlives the children: the live-child count is what says work
    # is still in flight. Without it the caller must be woken, not blocked.
    ("a stale busy note wakes the caller", ["parentstale"], [],
     0, ["AGENT: parentstale", "REASON: status:done"]),
    ("two agents: the one needing a human wins the race", ["quiet", "perm"], [],
     0, ["AGENT: perm", "REASON: permission"]),
    ("two agents, both gone", ["gone", "gone2"], [],
     1, ["REASON: gone"]),
    ("lagging idle and queued steering give way to a fresh result", ["lagging"],
     ["--after", "lagging=42", "--max-min", "0.1", "--step-ms", "50"],
     0, ["REASON: status:idle", "new result from completion 84"]),
    ("unchanged settled state stays pending only for the watch window", ["queued"],
     ["--after", "queued=42", "--max-min", "0.03", "--step-ms", "50"],
     3, ["REASON: deadline", "STATUS: idle", "Steering:"]),
    ("pending startup does not hide another worker's approval", ["queued", "perm"],
     ["--after", "queued=42"],
     0, ["AGENT: perm", "REASON: permission"]),
    ("pending startup does not hide its own dialog", ["queuedperm"],
     ["--after", "queuedperm=42"],
     0, ["REASON: permission", "STATUS: idle"]),
    ("blocked is actionable before a new completion", ["blocked"],
     ["--after", "blocked=42"],
     0, ["REASON: status:blocked"]),
    ("fast turn is observed even if working was missed", ["queued", "fast"],
     ["--after", "queued=42", "--after", "fast=50"],
     0, ["AGENT: fast", "REASON: status:idle", "new result from completion 84"]),
    ("baseline must name a watched agent", ["queued"],
     ["--after", "other=42"], 2, []),
    # A settled turn is judged from the transcript, not from what is left on
    # screen: the pane tail carries the brief echo and chrome, neither message.
    ("a settled turn reports the two messages, not the pane", ["reader"], [],
     0, ["REASON: status:done", "LINES: 8", "ASSISTANT:",
         "final answer for the watch", "USER:", "operator: answered above"]),
    # An assistant row that is still being written is not the message to judge.
    ("an unfinished assistant turn is skipped for the completed one", ["trailing"], [],
     0, ["REASON: status:done", "final answer for the watch"]),
    ("only envelopes before the answer means no operator message", ["envelopeonly"], [],
     0, ["REASON: status:done", "answered the envelope", "USER:", "(none)"]),
    # Without a session path there is nothing to judge from but the screen, and
    # the caller must be able to tell that apart from a real transcript.
    ("a settled turn without a session path falls back to the pane", ["nosession"], [],
     0, ["SESSION: -", "---"]),
    # Pi writes the session header before the first message: a path that holds
    # only that header has nothing to judge, so the wake must show the pane.
    ("a session holding only its header falls back to the pane", ["headeronly"], [],
     0, ["REASON: status:done", "SESSION: /", "---"]),
]

# These need the transcript's own path, which changes per run.
DETAIL_CASES = [
    # name, agents, must not appear in stdout
    # The transcript path is the one thing from the session that must appear;
    # the pane body, the brief echo and the superseded turn must not.
    # A reader pane exists so a leaked body would show: the discriminator is
    # its border, not a phrase the pane never had.
    ("no pane body on a settled turn", ["reader"],
     ("---", "preflight", "first question?", "reader chrome")),
    # An envelope is the delegated job, not the operator speaking.
    ("an envelope is never reported as the operator message", ["envelopeonly"],
     ("preflight", "</skill>", "Task: fix the thing")),
]


def frontmatter_cases():
    """The skill is explicit-invocation only; dropping that field silently
    restores model selection, which is the thing the field exists to prevent."""
    head = (SKILL / "SKILL.md").read_text().split("---")[1]
    return [("explicit invocation only", "disable-model-invocation: true" in head)]


def main():
    env = dict(os.environ)
    # The fake CLI's env-python3 shebang should use this runner's interpreter,
    # not a user shim that can dominate sub-second fixture deadlines.
    env["PATH"] = f"{FIXTURES}:{Path(sys.executable).parent}:{env['PATH']}"
    bad = []
    for name, ok in frontmatter_cases():
        print(f"{'PASS' if ok else 'FAIL'}  {name:<48}")
        if not ok:
            bad.append(f"{name}: missing disable-model-invocation: true")

    for name, agents, extra, want_rc, want_lines in CASES:
        try:
            with TemporaryDirectory() as state:
                proc = subprocess.run(
                    [sys.executable, str(WATCH), *agents, "--lines", "6", *extra],
                    capture_output=True, text=True, env={**env, "HERDR_FIXTURE_STATE": state}, timeout=20,
                )
        except subprocess.TimeoutExpired:
            # A watchdog that never returns is the failure it exists to prevent:
            # report it as a failed case, not as a crashed runner.
            print(f"FAIL  {name:<48} hung (no return in 20s)")
            bad.append(f"{name}: hung")
            continue
        missing = [line for line in want_lines if line not in proc.stdout]
        ok = proc.returncode == want_rc and not missing
        print(f"{'PASS' if ok else 'FAIL'}  {name:<48} exit={proc.returncode} want={want_rc}")
        if not ok:
            bad.append(f"{name}: exit={proc.returncode} want={want_rc} missing={missing} :: {proc.stdout[:300]}")

    for name, agents, forbidden in DETAIL_CASES:
        try:
            with TemporaryDirectory() as state:
                proc = subprocess.run(
                    [sys.executable, str(WATCH), *agents, "--lines", "40"],
                    capture_output=True, text=True,
                    env={**env, "HERDR_FIXTURE_STATE": state}, timeout=20,
                )
        except subprocess.TimeoutExpired:
            print(f"FAIL  {name:<48} hung (no return in 20s)")
            bad.append(f"{name}: hung")
            continue
        present = [item for item in forbidden if item in proc.stdout]
        ok = proc.returncode == 0 and not present and "SESSION: /" in proc.stdout
        print(f"{'PASS' if ok else 'FAIL'}  {name:<48} exit={proc.returncode}")
        if not ok:
            bad.append(f"{name}: exit={proc.returncode} leaked={present} :: {proc.stdout[:300]}")

    for line in bad:
        print(f"\n{line}")
    print(f"\n{len(bad)} case(s) misbehaved")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
