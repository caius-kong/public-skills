#!/usr/bin/env python3
"""Regression for scripts/patrol-ledger.py and scripts/patrol-controller.py.

Two groups. The ledger cases pin the two rules that must survive an adopter
crashing -- one open takeover per session, and a reply budget -- plus the record
`close` leaves behind, which is what stops the same message being judged twice.
The controller cases drive the real script against the fake herdr in fixtures/
and pin the trigger, the skip rules, and the abnormal end: a takeover that died
or outlived its lifetime is reported and left open, never replaced.
"""
import fcntl
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

EVALS = Path(__file__).resolve().parent
SKILL = EVALS.parent
LEDGER = SKILL / "scripts/patrol-ledger.py"
CONTROLLER = SKILL / "scripts/patrol-controller.py"
FIXTURES = EVALS / "fixtures" / "patrol"


def case_dir(root, name):
    directory = Path(root) / name
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def ledger(directory, *args, path=None):
    return subprocess.run([sys.executable, str(LEDGER), *args,
                           "--ledger", str(path or Path(directory) / "ledger.jsonl")],
                          capture_output=True, text=True, timeout=20)


def state(directory):
    proc = ledger(directory, "list", "--json")
    return json.loads(proc.stdout)


def transcript(directory, session_id, rows):
    """Write a minimal pi transcript. rows are (id, role, stopReason, minutes ago)."""
    path = Path(directory) / f"{session_id}.jsonl"
    now = datetime.now(timezone.utc)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "session", "id": session_id, "cwd": "/work"}) + "\n")
        for message_id, role, stop, minutes in rows:
            stamp = (now - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
            handle.write(json.dumps({"type": "message", "id": message_id, "timestamp": stamp,
                                     "message": {"role": role, "content": message_id,
                                                 "stopReason": stop}}) + "\n")
    return path


def agent(pane, path, status="idle", name=None):
    entry = {"agent": "pi", "agent_session": {"kind": "path", "value": str(path)},
             "agent_status": status, "cwd": "/work", "focused": False, "pane_id": pane}
    if name:
        entry["name"] = name
    return entry


def control(directory, agents, *extra, pane="w9:p99", env_extra=None):
    calls = Path(directory) / "calls.log"
    listing = Path(directory) / "agents.json"
    listing.write_text(json.dumps(agents), encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = f"{FIXTURES}:{Path(sys.executable).parent}:{env['PATH']}"
    env["PATROL_FAKE_AGENTS"] = str(listing)
    env["PATROL_FAKE_CALLS"] = str(calls)
    env["PATROL_FAKE_PANE"] = pane
    # The controller verifies a Pi session identity before it prompts, so every
    # case needs one unless it is testing a missing or mismatched identity.
    env["PATROL_FAKE_IDENTITY"] = "verified"
    env["PATROL_FAKE_IDENTITY_FILE"] = str(Path(directory) / "identity.json")
    env["PATROL_FAKE_REQUIRE_BIND"] = str(Path(directory) / "ledger.jsonl")
    env.update(env_extra or {})
    proc = subprocess.run(
        [sys.executable, str(CONTROLLER), "--herdr-session", "s",
         "--ledger", str(Path(directory) / "ledger.jsonl"),
         "--reports", str(Path(directory) / "reports"), *extra],
        capture_output=True, text=True, env=env, timeout=60,
    )
    return proc, (calls.read_text(encoding="utf-8") if calls.exists() else "")


def reports(directory):
    folder = Path(directory) / "reports"
    return sorted(p.name for p in folder.glob("*.md")) if folder.exists() else []


def ledger_cases():
    with TemporaryDirectory() as tmp:
        work = case_dir(tmp, "ledger")
        opened = ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w1:p2")
        listed = ledger(work, "list")
        yield ("open records a takeover", opened.returncode == 0 and "open" in listed.stdout,
               f"exit={opened.returncode} {listed.stdout.strip()}")

        twice = ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w1:p3")
        yield ("a second takeover on the same session is refused", twice.returncode == 4,
               f"exit={twice.returncode}")

        answered = ledger(work, "answer", "--session", "s1", "--message", "a1", "--text", "yes")
        counted = state(work)["open"][0]
        yield ("an answer is recorded and counted",
               answered.returncode == 0 and counted["answers"] == 1,
               f"exit={answered.returncode} answers={counted.get('answers')}")

        budgeted = Path(work) / "budget.jsonl"
        ledger(work, "open", "--session", "s2", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               "--budget", "1", path=budgeted)
        ledger(work, "answer", "--session", "s2", "--message", "a1", "--text", "one", path=budgeted)
        over = ledger(work, "answer", "--session", "s2", "--message", "a2", "--text", "two",
                      path=budgeted)
        yield ("a reply past the budget is refused", over.returncode == 5, f"exit={over.returncode}")

        closed = ledger(work, "close", "--session", "s1", "--message", "a1", "--reason", "done")
        after = state(work)
        yield ("close ends the takeover and records the message judged",
               closed.returncode == 0 and after["open"] == [] and ["s1", "a1"] in after["judged"],
               f"exit={closed.returncode} {after}")

        stray = ledger(work, "close", "--session", "s9", "--message", "a1", "--reason", "done")
        yield ("closing without a takeover fails", stray.returncode == 6, f"exit={stray.returncode}")

        stray_answer = ledger(work, "answer", "--session", "s9", "--message", "a1", "--text", "x")
        yield ("answering without a takeover fails", stray_answer.returncode == 6,
               f"exit={stray_answer.returncode}")

        reopened = ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w1:p4")
        yield ("a closed session can be taken over again", reopened.returncode == 0,
               f"exit={reopened.returncode}")

        fresh = Path(work) / "nested" / "deeper" / "ledger.jsonl"
        first = ledger(work, "open", "--session", "s3", "--pane", "w1:p1", "--adopter-pane",
                       "w1:p2", path=fresh)
        yield ("a ledger in a missing directory is created", first.returncode == 0,
               f"exit={first.returncode}")

        race = Path(work) / "race.jsonl"
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(
                lambda _: ledger(work, "open", "--session", "s4", "--pane", "w1:p1",
                                 "--adopter-pane", "w1:p2", path=race).returncode,
                range(6)))
        yield ("six racing takeovers yield exactly one winner",
               results.count(0) == 1 and results.count(4) == 5, str(results))

        # Deterministic, unlike the race above: hold the ledger lock here and a
        # writer must still be waiting for it a second later. Without the flock
        # the writer never blocks, so this fails on every run rather than 2 in 15.
        held = Path(work) / "held.jsonl"
        holder = open(str(held) + ".lock", "a", encoding="utf-8")
        fcntl.flock(holder, fcntl.LOCK_EX)
        writer = subprocess.Popen(
            [sys.executable, str(LEDGER), "open", "--session", "s10", "--pane", "w1:p1",
             "--adopter-pane", "w1:p2", "--ledger", str(held)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            writer.wait(timeout=5)
            blocked = False
        except subprocess.TimeoutExpired:
            blocked = True
        fcntl.flock(holder, fcntl.LOCK_UN)
        holder.close()
        try:
            writer.communicate(timeout=20)
            hung = False
        except subprocess.TimeoutExpired:
            writer.kill()
            writer.communicate()
            hung = True
        yield ("a writer blocks on the ledger lock until the holder releases it",
               blocked and not hung and writer.returncode == 0,
               f"still running while held={blocked} hung after release={hung} "
               f"exit={writer.returncode}")

        defaulted = Path(work) / "default.jsonl"
        ledger(work, "open", "--session", "s5", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               path=defaulted)
        recorded = json.loads(ledger(work, "list", "--json", path=defaulted).stdout)["open"][0]
        yield ("a takeover records the default budget of ten", recorded["budget"] == 10,
               f"budget={recorded.get('budget')}")

        closed_twice = Path(work) / "twice.jsonl"
        ledger(work, "open", "--session", "s6", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               path=closed_twice)
        ledger(work, "close", "--session", "s6", "--message", "a1", "--reason", "done",
               path=closed_twice)
        again = ledger(work, "close", "--session", "s6", "--message", "a1", "--reason", "done",
                       path=closed_twice)
        yield ("closing the same takeover twice fails", again.returncode == 6,
               f"exit={again.returncode}")

        late = ledger(work, "answer", "--session", "s6", "--message", "a2", "--text", "late",
                      path=closed_twice)
        yield ("a reply arriving after the close is refused", late.returncode == 6,
               f"exit={late.returncode}")

        expired = Path(work) / "expired.jsonl"
        ledger(work, "open", "--session", "s8", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               "--lifetime-hours", "0", path=expired)
        late_answer = ledger(work, "answer", "--session", "s8", "--message", "a1", "--text", "x",
                             path=expired)
        yield ("a reply past a legacy stored lifetime is refused", late_answer.returncode == 7,
               f"exit={late_answer.returncode}")

        still_closeable = ledger(work, "close", "--session", "s8", "--message", "a1",
                                 "--reason", "lifetime", path=expired)
        yield ("a legacy takeover past its stored lifetime can still be closed", still_closeable.returncode == 0,
               f"exit={still_closeable.returncode}")

        roomy = Path(work) / "roomy.jsonl"
        ledger(work, "open", "--session", "s9", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               "--lifetime-hours", "2", path=roomy)
        inside = ledger(work, "answer", "--session", "s9", "--message", "a1", "--text", "ok",
                        path=roomy)
        yield ("a reply inside a legacy stored lifetime is accepted", inside.returncode == 0,
               f"exit={inside.returncode}")

        bad_reason = ledger(work, "open", "--session", "s7", "--pane", "w1:p1",
                            "--adopter-pane", "w1:p2", path=Path(work) / "reason.jsonl")
        refused = ledger(work, "close", "--session", "s7", "--message", "a1", "--reason", "finished",
                         path=Path(work) / "reason.jsonl")
        still_open = json.loads(ledger(work, "list", "--json", path=Path(work) / "reason.jsonl").stdout)["open"]
        yield ("an unknown close reason is refused and the takeover stays open",
               bad_reason.returncode == 0 and refused.returncode != 0 and len(still_open) == 1,
               f"exit={refused.returncode} open={still_open}")

        gated = case_dir(work, "gated")
        ledger(gated, "open", "--session", "g1", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               "--budget", "1")
        allowed = ledger(gated, "check", "--session", "g1")
        ledger(gated, "answer", "--session", "g1", "--message", "a1", "--text", "hi")
        spent = ledger(gated, "check", "--session", "g1")
        rows_after_check = len(state(gated)["open"])
        yield ("check allows a reply under budget and refuses one past it",
               allowed.returncode == 0 and spent.returncode == 5 and rows_after_check == 1,
               f"allowed={allowed.returncode} spent={spent.returncode} open={rows_after_check}")

        expired = Path(work) / "expired.jsonl"
        ledger(work, "open", "--session", "g2", "--pane", "w1:p1", "--adopter-pane", "w1:p2",
               "--lifetime-hours", "0", path=expired)
        late = ledger(work, "check", "--session", "g2", path=expired)
        yield ("check refuses a reply past a stored lifetime", late.returncode == 7,
               f"exit={late.returncode}")

        nothing = ledger(work, "check", "--session", "nobody")
        yield ("check refuses when there is no open takeover", nothing.returncode == 6,
               f"exit={nothing.returncode}")

        empty = case_dir(work, "empty")
        ledger(empty, "open", "--session", "e1", "--pane", "w1:p1", "--adopter-pane", "w1:p2")
        refused = ledger(empty, "close", "--session", "e1", "--message", "", "--reason", "done")
        yield ("close refuses an empty message id and keeps the takeover open",
               refused.returncode == 2 and state(empty)["open"] != [],
               f"exit={refused.returncode} state={state(empty)}")

        launching = case_dir(work, "launching")
        ledger(launching, "launch", "--session", "s1", "--message", "a1", "--pane", "w9:p7")
        yield ("a launch is recorded and reported to the controller",
               state(launching)["launched"] == [["s1", "a1"]],
               f"state={state(launching)}")



def controller_cases():
    with TemporaryDirectory() as tmp:
        def work(name):
            return case_dir(tmp, name)

        idle = transcript(work("adopt"), "idle1",
                          [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        proc, calls = control(work("adopt"), [agent("w1:p1", idle)])
        yield ("an orphan waiting on the operator is adopted",
               "agent start patrol-idle1 --kind pi --pane w9:p99" in calls
               and "agent prompt patrol-idle1 /skill:agent-team patrol idle1" in calls
               and "pane split --pane w1:p1" in calls,
               f"exit={proc.returncode} calls={calls!r} out={proc.stdout.strip()}")

        _, calls = control(work("named"), [agent("w1:p1", idle, name="engineer")])
        yield ("an agent with an ownership mark is not adopted", calls.count("agent start") == 0,
               calls)

        _, calls = control(work("dialog"), [agent("w1:p1", idle, status="blocked")])
        yield ("an agent at a dialog is not adopted", calls.count("agent start") == 0, calls)

        young = transcript(work("young"), "young1",
                           [("u1", "user", None, 6), ("a1", "assistant", "stop", 3)])
        _, calls = control(work("young"), [agent("w1:p1", young)])
        yield ("a message younger than the window is not adopted", calls.count("agent start") == 0,
               calls)

        window = work("default-window")
        inside = transcript(window, "inside1",
                            [("u1", "user", None, 30), ("a1", "assistant", "stop", 14.9)])
        outside = transcript(window, "outside1",
                             [("u1", "user", None, 30), ("a1", "assistant", "stop", 15.1)])
        _, calls = control(window, [agent("w1:p1", inside), agent("w1:p2", outside)])
        yield ("the default window is fifteen minutes",
               "agent start patrol-inside1" not in calls
               and "agent start patrol-outside1" in calls, calls)

        working = transcript(work("working"), "work1",
                             [("u1", "user", None, 60), ("a1", "assistant", "toolUse", 40)])
        _, calls = control(work("working"), [agent("w1:p1", working, status="working")])
        yield ("an agent mid-turn is not adopted", calls.count("agent start") == 0, calls)

        spoke = transcript(work("spoke"), "spoke1",
                           [("u1", "user", None, 60), ("a1", "assistant", "stop", 50),
                            ("u2", "user", None, 40)])
        _, calls = control(work("spoke"), [agent("w1:p1", spoke)])
        yield ("an agent whose last message is the operator's is not adopted",
               calls.count("agent start") == 0, calls)

        busy = work("busy")
        ledger(busy, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        _, calls = control(busy, [agent("w1:p1", idle), agent("w9:p7", idle, name="patrol-idle1")])
        yield ("a session with an open takeover is not adopted again",
               calls.count("agent start") == 0, calls)

        gone = work("gone")
        ledger(gone, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        proc, calls = control(gone, [agent("w1:p1", idle)])
        yield ("an adopter that died is reported, not replaced",
               calls.count("agent start") == 0 and "unfinished idle1" in proc.stdout
               and len(reports(gone)) == 1 and state(gone)["open"] != [],
               f"calls={calls!r} out={proc.stdout.strip()} reports={reports(gone)}")

        old = work("old")
        ledger(old, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7",
               "--lifetime-hours", "0")
        proc, calls = control(old, [agent("w1:p1", idle), agent("w9:p7", idle, name="patrol-idle1")])
        yield ("a takeover with a spent recorded lifetime is reported, not replaced, and closes no pane",
               calls.count("agent start") == 0 and "pane close" not in calls
               and "lifetime" in proc.stdout
               and len(reports(old)) == 1 and state(old)["open"] != [],
               f"calls={calls!r} out={proc.stdout.strip()} reports={reports(old)}")

        # The one abnormal branch that could destroy the operator's work: a
        # takeover that died must be reported and left alone, pane included.
        orphaned = work("no-close")
        ledger(orphaned, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        proc, calls = control(orphaned, [agent("w1:p1", idle)])
        yield ("an abnormal takeover closes no pane",
               "pane close" not in calls and "unfinished idle1" in proc.stdout,
               f"calls={calls!r} out={proc.stdout.strip()!r}")

        # A message that never waited: the adopter sends nothing, writes no
        # report body, and closes the record so the message is not judged again.
        quiet = work("not-waiting")
        quiet_transcript = transcript(quiet, "quiet1",
                                      [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        ledger(quiet, "open", "--session", "quiet1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        ledger(quiet, "close", "--session", "quiet1", "--message", "a1", "--reason", "not-waiting")
        rows = [json.loads(line) for line in (quiet / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()]
        proc, calls = control(quiet, [agent("w1:p1", quiet_transcript)])
        yield ("a not-waiting takeover sends nothing, writes no report, and ends the record",
               [row["kind"] for row in rows] == ["open", "close"]
               and "pane split" not in calls and "agent prompt" not in calls
               and reports(quiet) == []
               and state(quiet)["judged"] == [["quiet1", "a1"]]
               and state(quiet)["open"] == [],
               f"rows={[row['kind'] for row in rows]} calls={calls!r} reports={reports(quiet)} "
               f"state={state(quiet)}")

        judged = work("judged")
        ledger(judged, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        ledger(judged, "close", "--session", "idle1", "--message", "a1", "--reason", "not-waiting")
        _, calls = control(judged, [agent("w1:p1", idle)])
        yield ("a message already judged is not adopted", calls.count("agent start") == 0, calls)

        # A closed record with no stored adopter identity cannot prove the
        # adopter is gone, so a later message is held for the operator instead
        # of being handed to a new adopter. The reuse positive control lives in
        # evals/test-patrol-controller-binding.py.
        moved = work("moved")
        next_message = transcript(moved, "moved1",
                                  [("u1", "user", None, 90), ("a1", "assistant", "stop", 80),
                                   ("u2", "user", None, 60), ("a2", "assistant", "stop", 40)])
        ledger(moved, "open", "--session", "moved1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        ledger(moved, "close", "--session", "moved1", "--message", "a1", "--reason", "done")
        proc, calls = control(moved, [agent("w1:p1", next_message)])
        yield ("a new message after a legacy takeover is held, not given to a new adopter",
               "agent start" not in calls and "pane split" not in calls
               and "legacy adopter identity unconfirmed for moved1" in proc.stdout,
               f"calls={calls!r} out={proc.stdout.strip()!r}")

        _, calls = control(work("second"), [agent("w1:p1", idle),
                                            agent("w9:p7", idle, name="patrol-idle1")])
        yield ("an adopter already in the list blocks a second one",
               calls.count("agent start") == 0, calls)

        once = work("once")
        ledger(once, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        control(once, [agent("w1:p1", idle)])
        second, _ = control(once, [agent("w1:p1", idle)])
        yield ("the stub report is written once",
               len(reports(once)) == 1 and second.stdout.strip() == "",
               f"reports={reports(once)} out={second.stdout.strip()!r}")

        # The report is a contract, not free text: the operator reads it to know
        # what was said, what is still open, and who the adopter dispatched.
        stub_text = (Path(once) / "reports" / reports(once)[0]).read_text(encoding="utf-8")
        yield ("the stub report carries every required field",
               all(field in stub_text for field in (
                   "结束原因", "接管的消息", "判定依据", "我发出的原话",
                   "未回答、需要你", "我派发了谁", "证据")),
               stub_text[:200])

        # ADR 0002 and 0004: the scan's only inputs are the agent list, each
        # agent's snapshot and the transcript. The fake CLI logs only herdr
        # calls, so this pins the harness surface; the separate source-level case
        # below pins that no triage model exists. `send-keys` here is a drift
        # guard: the controller must never learn to answer a dialog.
        dialog = work("dialog-scan")
        dialog_path = transcript(dialog, "dlg1",
                                 [("u1", "user", None, 90), ("a1", "assistant", "stop", 40)])
        waiting = work("waiting-scan")
        waiting_path = transcript(waiting, "wat1",
                                  [("u1", "user", None, 90), ("a1", "assistant", "stop", 40)])
        _, scan_calls = control(dialog, [agent("w1:p1", dialog_path, status="blocked"),
                                         agent("w1:p2", waiting_path)])
        verbs = {line.split("\t", 1)[1].split()[1] for line in scan_calls.splitlines() if "\t" in line}
        yield ("a scan reads only the list, the snapshot and the transcript",
               verbs <= {"list", "get", "split", "start", "prompt"} and "send-keys" not in scan_calls,
               f"verbs={sorted(verbs)}")

        # ADR 0004: triage is the adopter's judgment, not a model gate. A scan
        # that grew an HTTP client or a model CLI would show up in the source.
        source = CONTROLLER.read_text(encoding="utf-8")
        triage = [token for token in ("openai", "anthropic", "requests.", "urllib",
                                      "http.client")
                  if token in source]
        yield ("the controller carries no triage model", not triage, f"found={triage}")

        retaken = work("retaken")
        ledger(retaken, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        first, _ = control(retaken, [agent("w1:p1", idle)])
        ledger(retaken, "close", "--session", "idle1", "--message", "a1", "--reason", "done")
        time.sleep(1.05)
        ledger(retaken, "open", "--session", "idle1", "--pane", "w1:p1", "--adopter-pane", "w9:p7")
        again, _ = control(retaken, [agent("w1:p1", idle)])
        yield ("a second takeover of the same session is reported again",
               "unfinished idle1" in first.stdout and "unfinished idle1" in again.stdout
               and len(reports(retaken)) == 2,
               f"reports={reports(retaken)} first={first.stdout.strip()!r} "
               f"second={again.stdout.strip()!r}")

        unconfirmed = work("unconfirmed")
        waiting_agent = transcript(unconfirmed, "stuck1",
                                   [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        ledger(unconfirmed, "launch", "--session", "stuck1", "--message", "a1", "--pane", "w9:p7")
        proc, calls = control(unconfirmed, [agent("w1:p1", waiting_agent)])
        # The only guard that stops a second launch after a close that named the
        # wrong message: the reservation is gone, the launch record is not.
        rec = work("recovered-wrong-close")
        adopter = transcript(rec, "pi-1", [("u1", "user", None, 90)])
        rec_target = transcript(rec, "rec1",
                                [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        seek = ("pi-1", "a1", "--pane", "w1:p1")
        bound = ledger(rec, "reserve", "--session", "rec1", "--message", "a1", "--pane", "w1:p1",
                       "--budget", "3")
        identity = ("--herdr-session", "s", "--adopter-pane", "w9:p1",
                    "--adopter-name", "patrol-rec1", "--adopter-session", str(adopter),
                    "--adopter-id", "pi-1")
        ledger(rec, "bind", "--session", "rec1", "--message", "a1", *identity)
        ledger(rec, "recover", "--session", "rec1", "--message", "a1")
        ledger(rec, "open", "--session", "rec1", "--pane", "w1:p1", "--adopter-pane", "w9:p1",
               "--adopter-session", str(adopter), "--adopter-id", "pi-1")
        ledger(rec, "close", "--session", "rec1", "--message", "wrong-id", "--reason", "done")
        rec_proc, rec_calls = control(rec, [agent("w1:p1", rec_target)])
        yield ("a message whose delivery stays unproven is not launched again",
               bound.returncode == 0 and "agent start" not in rec_calls
               and "earlier launch may have reached the model" in rec_proc.stdout,
               f"calls={rec_calls!r} out={rec_proc.stdout.strip()!r}")

        yield ("a message whose launch is unconfirmed is not launched again",
               "agent start" not in calls and "launch unconfirmed stuck1 a1" in proc.stdout,
               f"calls={calls!r} out={proc.stdout.strip()!r}")

        broken_start = work("broken-start")
        target = transcript(broken_start, "start1",
                            [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        first, first_calls = control(broken_start, [agent("w1:p1", target)],
                                     env_extra={"PATROL_FAKE_FAIL_START": "patrol-start1"})
        (Path(broken_start) / "calls.log").unlink()
        retry, retry_calls = control(broken_start, [agent("w1:p1", target)],
                                     env_extra={"PATROL_FAKE_FAIL_START": "patrol-start1"})
        yield ("a failed start keeps the pane and the message for the operator",
               "pane close" not in first_calls and "agent prompt" not in first_calls
               and "agent start" not in retry_calls
               and state(broken_start)["reserved"] == [["start1", "a1"]],
               f"first={first_calls!r} retry={retry_calls!r} state={state(broken_start)}")

        broken_prompt = work("broken-prompt")
        target = transcript(broken_prompt, "prompt1",
                            [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        first, first_calls = control(broken_prompt, [agent("w1:p1", target)],
                                     env_extra={"PATROL_FAKE_FAIL_PROMPT": "patrol-prompt1"})
        (Path(broken_prompt) / "calls.log").unlink()
        second, second_calls = control(broken_prompt, [agent("w1:p1", target)],
                                       env_extra={"PATROL_FAKE_FAIL_PROMPT": "patrol-prompt1"})
        yield ("a failed prompt keeps the pane and the message and is not retried",
               "pane close" not in first_calls
               and "agent start" not in second_calls
               and "launch unconfirmed prompt1 a1" in second.stdout,
               f"first={first_calls!r} second={second_calls!r} out={second.stdout.strip()!r}")

        locked_out = work("locked-out")
        target = transcript(locked_out, "launchfail1",
                            [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        frozen = Path(locked_out) / "ledger.jsonl"
        frozen.write_text("", encoding="utf-8")
        os.chmod(frozen, 0o444)
        try:
            proc, calls = control(locked_out, [agent("w1:p1", target)])
        finally:
            os.chmod(frozen, 0o644)
        yield ("a launch record that cannot be written starts no adopter",
               "pane split" not in calls and "agent start" not in calls
               and "pane close" not in calls and "agent prompt" not in calls
               and "failed to adopt launchfail1" in proc.stdout,
               f"calls={calls!r} out={proc.stdout.strip()!r}")

        anonymous = work("anonymous")
        target = transcript(anonymous, "noid1",
                            [(None, "user", None, 60), (None, "assistant", "stop", 40)])
        proc, calls = control(anonymous, [agent("w1:p1", target)])
        yield ("a message without a row-level id is not adopted",
               "agent start" not in calls and "no message id for noid1" in proc.stdout,
               f"calls={calls!r} out={proc.stdout.strip()!r}")

        both = work("both")
        left = transcript(both, "left1",
                          [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        right = transcript(both, "right1",
                           [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        proc, calls = control(both, [agent("w1:p1", left), agent("w1:p2", right)])
        yield ("two waiting orphans are both adopted in one pass",
               "agent start patrol-left1" in calls and "agent start patrol-right1" in calls
               and proc.returncode == 0,
               f"exit={proc.returncode} calls={calls!r}")

        stuck = work("stuck")
        blocked = transcript(stuck, "blocked1",
                             [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        fine = transcript(stuck, "fine1",
                          [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        proc, calls = control(stuck, [agent("w1:p1", blocked), agent("w1:p2", fine)],
                              env_extra={"PATROL_FAKE_FAIL_PANE": "w1:p1"})
        yield ("a failed adoption does not stop the next candidate",
               "agent start patrol-blocked1" not in calls
               and "agent start patrol-fine1" in calls
               and "failed to adopt blocked1" in proc.stdout and proc.returncode == 0,
               f"exit={proc.returncode} out={proc.stdout.strip()!r}")

        broken = work("broken")
        healthy = transcript(broken, "healthy1",
                             [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        proc, calls = control(broken, [agent("w1:p1", Path(broken) / "absent.jsonl"),
                                       agent("w1:p2", healthy)])
        yield ("an unreadable transcript is skipped and the next candidate is adopted",
               "unreadable transcript for w1:p1" in proc.stdout
               and "agent start patrol-healthy1" in calls and proc.returncode == 0,
               f"exit={proc.returncode} out={proc.stdout.strip()!r}")

        flagged = work("flagged")
        carried = transcript(flagged, "carried1",
                             [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        _, calls = control(flagged, [agent("w1:p1", carried)], "--budget", "3")
        yield ("the adopter prompt carries only the controller's budget and a prebound session",
               "/skill:agent-team patrol carried1 --budget 3" in calls
               and "--lifetime-hours" not in calls
               and "--session " in calls,
               calls)

        # A --skill pin decides which copy loads, it does not stop discovery of an
        # installed one, so the launch must also disable skill discovery.
        yield ("the adopter launch disables skill discovery as well as pinning the skill",
               "agent start patrol-carried1" in calls
               and "--no-skills" in calls
               and "--skill" in calls,
               calls)

        named = work("named-session")
        scoped = transcript(named, "scoped1",
                            [("u1", "user", None, 60), ("a1", "assistant", "stop", 40)])
        _, calls = control(named, [agent("w1:p1", scoped)])
        lines = [line for line in calls.splitlines() if line.strip()]
        yield ("every herdr call names the configured session",
               bool(lines) and all(line.startswith("s\t") for line in lines), calls)

        quiet = work("quiet")
        proc, calls = control(quiet, [])
        yield ("a pass with no candidates exits 0 and calls nothing but the list",
               proc.returncode == 0 and calls.strip() == "s\tagent list",
               f"exit={proc.returncode} calls={calls!r}")


def main():
    bad = []
    for name, ok, detail in list(ledger_cases()) + list(controller_cases()):
        print(f"{'PASS' if ok else 'FAIL'}  {name:<58} {'' if ok else detail}")
        if not ok:
            bad.append(f"{name}: {detail}")
    for line in bad:
        print(f"\n{line}")
    print(f"\n{len(bad)} case(s) misbehaved")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
