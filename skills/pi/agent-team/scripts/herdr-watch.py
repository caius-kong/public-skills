#!/usr/bin/env python3
"""Block until a herdr-managed agent needs a human, then hand back its pane text.

The point is to spend no attention while the agent works and to spend none
guessing why it stopped. `herdr agent wait` blocks on state, but state lies: an
agent can sit at "working" behind a permission box. So each wake-up also reads
the pane, and a permission prompt counts as needing a human even though the
state says otherwise.

Give it every agent you are watching: it blocks until the first one needs a
human, so N parallel engineers cost one call, not N threads of your attention.

Prints a machine-readable header. A settled turn prints the transcript path and
the two messages the wait-reply judgment reads (ADR 0009); a reason about the
screen prints the pane tail instead:

    AGENT: <name>
    REASON: permission | status:<idle|blocked|done> | stalled | deadline | gone
    STATUS: <agent_status>
    PANE: <pane_id>
    SESSION: <session jsonl path, or ->
    LINES: <rows in that file>        (settled only)
    ASSISTANT: / USER:                (settled only: the two messages)
    ---
    <pane text>                       (permission, blocked, stalled, deadline, gone)

Exit: 0 needs a human, 2 stalled, 3 deadline, 1 gone or bad input.
Judging *what* to do about it is the caller's job, not this script's.
"""
import argparse
import hashlib
import json
import queue
import subprocess
import sys
import threading
import time

# A parent whose turn ended while its children still run reports done/idle and
# says so in the pane. Returning on that state alone would spin the caller.
BUSY_MARKERS = ("subagents still running",)
# The busy note can outlive the children: a TUI leaves its last status text in
# the pane after the subagents finish. Counting that as busy blocks the caller
# forever, so the note only counts while the pane also shows live child
# activity. When the indicator is missing the caller is woken instead -- a
# wasted look is cheap, a silent stall is not.
LIVE_CHILD_MARKERS = ("active agent", "active agents")

PERMISSION_MARKERS = (
    "Allow this command?",
    "Allow once",
    "Dangerous command detected",
    "Do you want to proceed",
)


def herdr(*args):
    p = subprocess.run(["herdr", *args], capture_output=True, text=True)
    return p.stdout


def agent_status(name):
    """Return status, pane ID, completion sequence, and the whole snapshot."""
    out = herdr("agent", "get", name)
    try:
        agent = (json.loads(out).get("result") or {}).get("agent") or {}
    except Exception:
        return None, None, 0, {}
    return (agent.get("agent_status"), agent.get("pane_id"),
            agent.get("completion_seq") or 0, agent)


def pane_text(name, lines):
    return herdr("agent", "read", name, "--source", "recent-unwrapped", "--lines", str(lines))


SETTLED = ("status:idle", "status:done")

# A task envelope is how a delegated job arrives: the skill block, the
# subagent wrapper, or the patrol prompt. None of them is the operator speaking.
ENVELOPE_MARKERS = ("<skill name=", "/skill:agent-team patrol ", "Original session file:",
                    "Original agent:")


def envelope(text):
    head = text.lstrip()
    return head.startswith(ENVELOPE_MARKERS) or head.startswith("Task:")


def text_of(message):
    parts = [part.get("text", "") for part in message.get("content") or []
             if isinstance(part, dict) and part.get("type") == "text"]
    return "\n".join(part for part in parts if part.strip()).strip()


def session_path(snapshot):
    ref = snapshot.get("agent_session") or {}
    return ref.get("value") if ref.get("kind") == "path" else None


def two_messages(path):
    """Last completed assistant message and the genuine user message before it.

    Returns (assistant, user, rows). ADR 0009: reading more than these two buys
    nothing measurable, and a pane tail carries neither of them.
    """
    assistant, user, rows, latest_user = None, None, 0, None
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if not line.strip():
                    continue
                rows += 1
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("type") != "message":
                    continue
                message = row.get("message") or {}
                role = message.get("role")
                if role == "assistant":
                    if message.get("stopReason") == "stop":
                        # The judgment pairs this message with the operator text
                        # that preceded it, not with whatever came after.
                        assistant, user = text_of(message), latest_user
                elif role == "user":
                    candidate = text_of(message)
                    if candidate and not envelope(candidate):
                        latest_user = candidate
    except OSError:
        return None, None, 0
    return assistant, user, rows


def emit(agent, reason, status, pane_id, text, lines, snapshot):
    print(f"AGENT: {agent}")
    print(f"REASON: {reason}")
    print(f"STATUS: {status}")
    print(f"PANE: {pane_id}")
    path = session_path(snapshot)
    assistant, user, rows = two_messages(path) if path else (None, None, 0)
    if reason in SETTLED and path and assistant:
        # The judgment is about two messages, not about what is left on screen.
        print(f"SESSION: {path}")
        print(f"LINES: {rows}")
        print("ASSISTANT:")
        print(assistant or "(none)")
        print("USER:")
        print(user or "(none)")
    else:
        # No transcript, or a reason that is about the screen: permission and
        # blocked need the pane, and a stall needs to show what stopped moving.
        print(f"SESSION: {path or '-'}")
        print("---")
        print("\n".join(text.splitlines()[-lines:]))
    sys.stdout.flush()


def watch(agent, lines, stall_min, max_min, step_ms, after=None):
    """Block until `agent` needs a human.

    Returns (reason, status, pane_id, pane text, snapshot).
    """
    started = time.monotonic()
    last_hash, last_change = None, started

    while True:
        status, pane_id, completion_seq, snapshot = agent_status(agent)
        if status is None:
            return "gone", "unknown", "-", f"agent {agent} not found", {}

        text = pane_text(agent, lines)
        digest = hashlib.sha256(text.encode()).hexdigest()
        if digest != last_hash:
            last_hash, last_change = digest, time.monotonic()

        # A narrow pane soft-wraps, so a marker phrase can arrive split across
        # lines ("subagents still\nrunning"). Match against the flattened text,
        # or every multi-word marker silently stops matching in a narrow pane.
        flat = " ".join(text.split())
        if any(marker in flat for marker in PERMISSION_MARKERS):
            return "permission", status, pane_id, text, snapshot
        # done means the turn ended -- a question also ends the turn, so the
        # caller must read the pane rather than treat done as completion. A
        # parent waiting on its children is the same shape: settled state, work
        # still in flight.
        busy = any(marker in flat for marker in BUSY_MARKERS) and any(
            marker in flat for marker in LIVE_CHILD_MARKERS
        )
        settled = status in ("idle", "done")
        if status == "blocked" or (settled and not busy and (after is None or completion_seq > after)):
            return f"status:{status}", status, pane_id, text, snapshot
        now = time.monotonic()
        stall_left = last_change + stall_min * 60 - now
        window_left = started + max_min * 60 - now
        if stall_left <= 0:
            return "stalled", status, pane_id, text, snapshot
        if window_left <= 0:
            return "deadline", status, pane_id, text, snapshot

        wait_ms = min(step_ms, max(1, int(min(stall_left, window_left) * 1000)))
        if settled:
            # Herdr's default wait returns immediately on a stale settled state.
            time.sleep(wait_ms / 1000)
        else:
            herdr("agent", "wait", agent, "--timeout", str(wait_ms))


EXIT = {"gone": 1, "stalled": 2, "deadline": 3}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agents", nargs="+")
    ap.add_argument("--lines", type=int, default=40)
    ap.add_argument("--stall-min", type=float, default=15.0, help="no pane change for this long")
    ap.add_argument("--max-min", type=float, default=45.0, help="give up after this long")
    ap.add_argument("--step-ms", type=int, default=12000, help="how long each blocking wait lasts")
    ap.add_argument("--after", action="append", default=[], metavar="AGENT=SEQ",
                    help="ignore idle/done until completion_seq exceeds the pre-submit state_change_seq (repeatable)")
    a = ap.parse_args()
    after = {}
    for value in a.after:
        agent, sep, seq = value.rpartition("=")
        if not sep or agent not in a.agents or agent in after or not seq.isascii() or not seq.isdecimal():
            ap.error("--after requires a watched AGENT=SEQ once per agent, with a nonnegative integer SEQ")
        after[agent] = int(seq)

    def watch_agent(agent):
        return watch(agent, a.lines, a.stall_min, a.max_min, a.step_ms, after.get(agent))

    if len(a.agents) == 1:
        agent = a.agents[0]
        reason, status, pane_id, text, snapshot = watch_agent(agent)
    else:
        done = queue.Queue()
        for agent in a.agents:
            threading.Thread(
                target=lambda ag=agent: done.put((ag, watch_agent(ag))),
                daemon=True,
            ).start()
        agent, (reason, status, pane_id, text, snapshot) = done.get()

    emit(agent, reason, status, pane_id, text, a.lines, snapshot)
    return EXIT.get(reason, 0)


if __name__ == "__main__":
    sys.exit(main())
