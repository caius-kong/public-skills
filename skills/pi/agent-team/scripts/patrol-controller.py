#!/usr/bin/env python3
"""Find orphan agents that wait on the operator and start one adopter for each.

    patrol-controller.py --herdr-session NAME --ledger L --reports DIR
                         [--min-idle-min 15] [--budget 10]

Run from cron every two minutes. It keeps no state of its own: what a previous
pass must remember is in the ledger, and what it must not touch is an open
takeover record. It never sends to a target itself -- an adopter does that under
the skill's policy.

An open takeover whose adopter is gone from the agent list, or a legacy record
that has run past the lifetime recorded in it, is reported as a stub report and
left exactly as it is: no pane closed, no record written, no replacement started.
The target stays occupied until the operator clears the record.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

LEDGER = Path(__file__).resolve().with_name("patrol-ledger.py")
# The adopter must run the instructions that match this controller. Without this,
# Pi's own discovery can hand it a different installed version of the skill.
PINNED_SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"


class HerdrError(RuntimeError):
    pass


def herdr(session, *args):
    command = ["herdr", "--session", session, *args]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise HerdrError(f"{' '.join(args)}: unconfirmed ({error})")
    if proc.returncode != 0:
        raise HerdrError(f"{' '.join(args)}: exit {proc.returncode} "
                         f"{(proc.stderr or proc.stdout).strip()[:200]}")
    try:
        payload = json.loads(proc.stdout or "{}")
    except ValueError as error:
        raise HerdrError(f"{' '.join(args)}: unreadable response ({error})")
    return payload.get("result") or {}


def ledger_state(path):
    proc = subprocess.run([sys.executable, str(LEDGER), "list", "--ledger", path, "--json"],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise HerdrError(f"ledger: {(proc.stderr or proc.stdout).strip()[:200]}")
    return json.loads(proc.stdout)


def ledger(path, *args):
    proc = subprocess.run([sys.executable, str(LEDGER), *args, "--ledger", path],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise HerdrError(f"ledger {' '.join(args)}: {(proc.stderr or proc.stdout).strip()[:200]}")
    return proc.stdout


def transcript(path):
    """Return (session id, last message row) for a pi transcript."""
    session_id, last = None, None
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") == "session" and session_id is None:
                session_id = row.get("id")
            elif row.get("type") == "message":
                last = row
    return session_id, last


def fresh_adopter_id(path):
    with open(path, encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    if (not rows or rows[0].get("type") != "session" or not rows[0].get("id")
            or any(row.get("type") == "message" for row in rows)):
        raise HerdrError("adopter session is not fresh; no prompt sent")
    return rows[0]["id"]


def minutes_since(stamp):
    then = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - then).total_seconds() / 60


def waiting(agent, min_idle_min):
    """Return (session id, message row) when this agent waits on the operator."""
    if agent.get("name") or agent.get("agent_status") not in ("idle", "done"):
        return None
    path = (agent.get("agent_session") or {}).get("value")
    if not path:
        return None
    session_id, last = transcript(path)
    message = (last or {}).get("message") or {}
    if not session_id or message.get("role") != "assistant" or message.get("stopReason") != "stop":
        return None
    if minutes_since(last["timestamp"]) < min_idle_min:
        return None
    return session_id, last


def adopter_name(session_id):
    return f"patrol-{session_id[:8]}"


def verified_adopter(session, name, pane, session_file):
    live = herdr(session, "agent", "get", name).get("agent") or {}
    ref = live.get("agent_session") or {}
    if (live.get("name") != name or live.get("agent") != "pi" or live.get("pane_id") != pane
            or live.get("agent_status") not in ("idle", "done")
            or ref.get("kind") != "path" or ref.get("value") != session_file):
        raise HerdrError("adopter identity or availability is unconfirmed; no prompt sent")


def adopt(args, agent, session_id, message_id):
    name = adopter_name(session_id)
    ledger(args.ledger, "reserve", "--session", session_id, "--message", message_id,
           "--pane", agent["pane_id"], "--budget", str(args.budget))
    pane = None
    try:
        sessions = Path(args.ledger).expanduser().resolve().parent / "adopter-sessions"
        sessions.mkdir(parents=True, exist_ok=True)
        fd, session_file = tempfile.mkstemp(prefix="patrol-", suffix=".jsonl", dir=sessions)
        os.close(fd)
        split = herdr(args.herdr_session, "pane", "split", "--pane", agent["pane_id"],
                      "--direction", "down", "--cwd", agent.get("cwd") or str(Path.home()),
                      "--no-focus")
        pane = (split.get("pane") or {}).get("pane_id")
        if not pane:
            raise HerdrError("pane split returned no pane")
        herdr(args.herdr_session, "agent", "start", name, "--kind", "pi", "--pane", pane,
              "--", "--no-skills", "--session", session_file, "--skill", str(PINNED_SKILL),
              *args.adopter_arg)
        verified_adopter(args.herdr_session, name, pane, session_file)
        adopter_id = fresh_adopter_id(session_file)
        ledger(args.ledger, "bind", "--session", session_id, "--message", message_id,
               "--herdr-session", args.herdr_session, "--adopter-pane", pane, "--adopter-name", name,
               "--adopter-session", session_file, "--adopter-id", adopter_id)
        herdr(args.herdr_session, "agent", "prompt", name,
              f"/skill:agent-team patrol {session_id} --budget {args.budget}")
    except (HerdrError, OSError, ValueError, KeyError) as error:
        raise HerdrError(f"launch unconfirmed {session_id} {message_id}; target {agent['pane_id']}; "
                         f"adopter {name}; pane {pane or 'unknown'}; inspect before recovery: {error}")
    return f"adopted {session_id} ({agent['pane_id']}) as {name} in {pane}"


def reuse(args, agent, session_id, message_id, pair):
    name = pair["adopter_name"]
    if pair["herdr_session"] != args.herdr_session:
        raise HerdrError("paired Herdr session does not match")
    verified_adopter(args.herdr_session, name, pair["adopter_pane"], pair["adopter_session"])
    ledger(args.ledger, "reserve", "--session", session_id, "--message", message_id,
           "--pane", agent["pane_id"], "--budget", str(args.budget), "--reuse",
           "--adopter-session", pair["adopter_session"], "--adopter-id", pair["adopter_id"])
    try:
        verified_adopter(args.herdr_session, name, pair["adopter_pane"], pair["adopter_session"])
        ledger(args.ledger, "check-reuse", "--session", session_id, "--message", message_id)
        herdr(args.herdr_session, "agent", "prompt", name,
              f"/skill:agent-team patrol {session_id} --budget {args.budget}")
    except HerdrError as error:
        raise HerdrError(f"reuse unconfirmed {session_id} {message_id}; inspect before recovery: {error}")
    return f"reused {name} for {session_id} ({agent['pane_id']})"


def stub(record, why, args):
    started = datetime.fromtimestamp(record.get("started") or 0)
    now = datetime.now()
    span = f"{int((now - started).total_seconds() // 60)} min"
    return f"""# 接管报告 {record['session']}

- 接管 {started:%Y-%m-%d %H:%M} → {now:%Y-%m-%d %H:%M}（{span}）
- 结束原因：异常（{why}）
- 接管的消息：未知（接管者没有写 close）
- 判定依据：-
- 我发出的原话：-
- 未回答、需要你：接管未正常结束。open 记录保留，pane 未关闭，未启动替代接管者；确认后请手动解除。
- 我派发了谁：-
- 证据：接管者 pane {record.get('adopter_pane')}；台账 {args.ledger}
"""


def stub_path(record, reports):
    """The stub belongs to one takeover record, keyed by when that takeover started."""
    started = time.localtime(record.get("started") or 0)
    return reports / f"{time.strftime('%Y%m%dT%H%M%S', started)}-{record['session']}.md"


def report_unfinished(state, live_panes, args):
    reports = Path(args.reports).expanduser()
    for record in state["open"]:
        session_id = record["session"]
        if record.get("adopter_pane") in live_panes:
            lifetime = record.get("lifetime_hours")
            if lifetime is None or time.time() - (record.get("started") or 0) <= lifetime * 3600:
                continue
            why = f"lifetime {lifetime:g}h exceeded"
        else:
            why = "adopter is no longer in the agent list"
        path = stub_path(record, reports)
        if path.exists():
            continue
        reports.mkdir(parents=True, exist_ok=True)
        path.write_text(stub(record, why, args), encoding="utf-8")
        yield f"unfinished {session_id}: {why} -> {path}"


def pass_once(args):
    state = ledger_state(args.ledger)
    agents = herdr(args.herdr_session, "agent", "list").get("agents") or []
    live_panes = {agent.get("pane_id") for agent in agents}
    live_names = {agent.get("name") for agent in agents}
    open_sessions = {record["session"] for record in state["open"]}
    judged = {tuple(pair) for pair in state["judged"]}
    launched = {tuple(pair) for pair in state["launched"]}
    reserved = {pair[0]: pair[1] for pair in state["reserved"]}

    for line in report_unfinished(state, live_panes, args):
        print(line)

    for agent in agents:
        try:
            found = waiting(agent, args.min_idle_min)
        except (OSError, ValueError, KeyError) as error:
            print(f"unreadable transcript for {agent.get('pane_id')}: {error}")
            continue
        if not found:
            continue
        session_id, last = found
        message_id = last.get("id")
        if not message_id:
            print(f"no message id for {session_id}: cannot deduplicate, not adopting")
            continue
        key = (session_id, message_id)
        if session_id in open_sessions or key in judged:
            continue
        if session_id in reserved:
            print(f"launch unconfirmed {session_id} {reserved[session_id]}: inspect before recovery")
            continue
        if key in launched:
            print(f"launch unconfirmed {session_id} {message_id}: an earlier launch may have "
                  f"reached the model, so this message is not launched again")
            continue
        if session_id in state["legacy_sessions"]:
            print(f"legacy adopter identity unconfirmed for {session_id}: inspect, then "
                  f"`retire --session {session_id} --absent` if that adopter is really gone")
            continue
        if session_id in state["paused"]:
            print(f"paused {session_id}: resume it before this target is adopted again")
            continue
        pair = next((row for row in state["paired"] if row.get("session") == session_id), None)
        if pair:
            try:
                print(reuse(args, agent, session_id, message_id, pair))
            except (HerdrError, OSError, ValueError, KeyError) as error:
                detail = str(error)
                if "already open, pending or handled" in detail:
                    print(f"reuse not needed for {session_id} {message_id}: "
                          f"already reserved or handled, or no current hand-back")
                else:
                    print(f"failed to reuse {session_id}: {error}")
            continue
        if adopter_name(session_id) in live_names:
            print(f"adopter name {adopter_name(session_id)} is still in the list: "
                  f"{session_id} stays unadoptable until that pane is closed")
            continue
        try:
            print(adopt(args, agent, session_id, message_id))
        except HerdrError as error:
            print(f"failed to adopt {session_id}: {error}")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--herdr-session", required=True, help="herdr session holding the targets")
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--reports", required=True)
    parser.add_argument("--min-idle-min", type=float, default=15)
    parser.add_argument("--budget", type=int, default=10)
    parser.add_argument("--adopter-arg", action="append", default=[], metavar="ARG",
                        help="extra argument for the adopter's own pi; repeat for several")
    args = parser.parse_args()
    if any(arg == "--skill" or arg.startswith("--skill=") for arg in args.adopter_arg):
        parser.error("--skill is pinned to this skill; --adopter-arg may not add another")
    try:
        return pass_once(args)
    except (HerdrError, OSError) as error:
        print(f"patrol: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
