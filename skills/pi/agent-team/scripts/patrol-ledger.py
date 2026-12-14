#!/usr/bin/env python3
"""The patrol ledger: the only state that outlives an adopter.

    patrol-ledger.py reserve --ledger L --session S --message M --pane P [--budget N]
                             [--reuse --adopter-session PATH --adopter-id ID]
    patrol-ledger.py bind    --ledger L --session S --message M --herdr-session H
                             --adopter-pane P --adopter-name N --adopter-session PATH --adopter-id ID
    patrol-ledger.py open    --ledger L --session S --pane P --adopter-pane AP
                             [--adopter-session PATH --adopter-id ID] [--budget N]
    patrol-ledger.py check   --ledger L --session S
    patrol-ledger.py answer  --ledger L --session S --message M --text T
    patrol-ledger.py close   --ledger L --session S --message M --reason R
    patrol-ledger.py handback --ledger L --session S
    patrol-ledger.py check-reuse --ledger L --session S --message M
    patrol-ledger.py retire  --ledger L --session S --absent
    patrol-ledger.py recover --ledger L --session S --message M [--not-delivered]
    patrol-ledger.py resume  --ledger L --session S
    patrol-ledger.py launch  --ledger L --session S --message M --pane P
    patrol-ledger.py list    --ledger L [--session S] [--json]

Append-only records, with one `flock` around every read-check-write:

    reserve  the controller claimed one (session, message) before acting
    bind     the identity it verified for that reservation: Herdr session, pane,
             name, Pi session path and Pi session id
    open     a takeover of a target: pane, adopter pane, start time, budget
    answer   one reply, counted against that takeover's budget
    close    the message judged and why, which is also what ends the takeover
    handback the operator inspected the adopter; digest of its whole transcript
    retire   the operator confirmed the paired adopter is gone
    recover  reservation released after inspection; --not-delivered keeps the retry
    resume   a budget or legacy-lifetime pause lifted
    launch   historical: an older controller's launch record

Exit: 0 ok, 2 bad arguments, 4 the session is open, paused, reserved, paired,
unproven, or the reservation/identity does not match, 5 the reply budget is
spent, 6 the session has no open takeover, 7 a legacy record's stored lifetime
is spent.

`reserve` comes before any Herdr side effect, so a ledger that cannot be written
stops the launch instead of leaving an untracked adopter. `bind` refuses without
a live reservation and refuses to pair one adopter with two targets. `open`
inherits the reserved budget when `--budget` is omitted, because a budget the
adopter sets for itself is not a cap. `check` answers "may I send" without
writing. `answer` and `check` are separate processes, so a concurrent operator
keystroke can still slip between them; `handback` plus `check-reuse` narrow the
reuse window and prove only that the transcript bytes did not change.
"""
import argparse
import fcntl
import hashlib
import json
import os
import sys
import time

EXIT_OPEN = 4
EXIT_BUDGET = 5
EXIT_NO_TAKEOVER = 6
EXIT_LIFETIME = 7

REASONS = ("not-waiting", "handed-back", "done", "budget", "lifetime")


def load(ledger):
    if not os.path.exists(ledger):
        return []
    with open(ledger, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append(ledger, record):
    with open(ledger, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def locked(ledger):
    """Hold the ledger's exclusive lock, creating its directory first."""
    os.makedirs(os.path.dirname(os.path.abspath(ledger)), exist_ok=True)
    handle = open(ledger + ".lock", "a", encoding="utf-8")
    fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def current(records, session):
    """The open record for `session`, with the replies spent under it."""
    record = None
    for row in records:
        if row.get("session") != session:
            continue
        if row.get("kind") == "open":
            record = dict(row, answers=0)
        elif row.get("kind") == "answer" and record is not None:
            record["answers"] += 1
        elif row.get("kind") == "close":
            record = None
    return record


def state(records):
    """What the controller needs: takeovers, judged messages, launches, reservations, pauses,
    pairings, hand-backs and records still unproven."""
    open_records = {}
    judged = []
    launched = []
    reserved = {}
    paused = set()
    legacy_sessions = set()
    paired = {}
    handbacks = {}
    open_reservations = {}
    for row in records:
        session = row.get("session")
        if row.get("kind") == "open":
            open_records[session] = dict(row, answers=0)
            open_reservations[session] = reserved.get(session)
            if session not in paired:
                legacy_sessions.add(session)
        elif row.get("kind") == "answer" and session in open_records:
            open_records[session]["answers"] += 1
        elif row.get("kind") == "close":
            judged.append([session, row.get("message")])
            open_records.pop(session, None)
            opened_for = open_reservations.pop(session, None)
            if opened_for is not None and reserved.get(session) is opened_for:
                reserved.pop(session, None)
            if row.get("reason") in ("budget", "lifetime"):
                paused.add(session)
        elif row.get("kind") == "resume":
            paused.discard(session)
        elif row.get("kind") == "bind":
            paired[session] = row
        elif row.get("kind") == "retire":
            paired.pop(session, None)
            legacy_sessions.discard(session)
        elif row.get("kind") == "handback":
            handbacks[session] = row
        elif row.get("kind") in ("launch", "reserve"):
            reserved[session] = row
            handbacks.pop(session, None)
            launched.append([session, row.get("message")])
        elif row.get("kind") == "recover":
            reserved.pop(session, None)
            if row.get("not_delivered"):
                key = [session, row.get("message")]
                if key in launched:
                    launched.remove(key)
    return {"open": list(open_records.values()), "judged": judged, "launched": launched,
            "reserved": [[session, row.get("message")] for session, row in reserved.items()],
            "paused": sorted(paused), "legacy_sessions": sorted(legacy_sessions),
            "paired": list(paired.values()), "handbacks": list(handbacks.values())}


def budget_spent(record):
    return record["answers"] >= record.get("budget", 0)


def lifetime_spent(record):
    return ("lifetime_hours" in record
            and time.time() - record["started"] > record["lifetime_hours"] * 3600)


def cmd_open(args):
    with locked(args.ledger):
        records = load(args.ledger)
        status = state(records)
        pair = next((row for row in status["paired"] if row.get("session") == args.session), None)
        if current(records, args.session) or args.session in status["paused"]:
            print(f"already open or paused: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        if not pair and (args.adopter_session or args.adopter_id):
            print(f"adopter identity given but nothing is paired: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        if pair and (not any(item[0] == args.session for item in status["reserved"])
                     or args.adopter_pane != pair["adopter_pane"]
                     or args.adopter_session != pair["adopter_session"]
                     or args.adopter_id != pair["adopter_id"]):
            print(f"reservation or paired adopter mismatch: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        reserved_row = next((row for row in reversed(records)
                            if row.get("kind") in ("reserve", "launch")
                            and row.get("session") == args.session), None)
        reserved_budget = (reserved_row or {}).get("budget")
        if reserved_budget is not None and args.budget is not None and args.budget != reserved_budget:
            print(f"budget {args.budget} does not match the reserved {reserved_budget}: {args.session}",
                  file=sys.stderr)
            return EXIT_OPEN
        budget = args.budget if args.budget is not None else (
            reserved_budget if reserved_budget is not None else 10)
        record = {
            "kind": "open", "ts": time.time(), "session": args.session, "pane": args.pane,
            "adopter_pane": args.adopter_pane, "started": time.time(), "budget": budget,
        }
        if pair:
            record.update(adopter_session=args.adopter_session, adopter_id=args.adopter_id)
        if args.lifetime_hours is not None:
            record["lifetime_hours"] = args.lifetime_hours
        append(args.ledger, record)
    return 0


def cmd_check(args):
    with locked(args.ledger):
        record = current(load(args.ledger), args.session)
    if record is None:
        print(f"no open takeover: {args.session}", file=sys.stderr)
        return EXIT_NO_TAKEOVER
    if budget_spent(record):
        print(f"budget spent: {record['answers']}/{record.get('budget')} in {args.session}",
              file=sys.stderr)
        return EXIT_BUDGET
    if lifetime_spent(record):
        print(f"lifetime spent: {record.get('lifetime_hours', 8):g}h in {args.session}",
              file=sys.stderr)
        return EXIT_LIFETIME
    return 0


def cmd_answer(args):
    with locked(args.ledger):
        record = current(load(args.ledger), args.session)
        if record is None:
            print(f"no open takeover: {args.session}", file=sys.stderr)
            return EXIT_NO_TAKEOVER
        if budget_spent(record):
            print(f"budget spent: {record['answers']}/{record.get('budget')} in {args.session}",
                  file=sys.stderr)
            return EXIT_BUDGET
        if lifetime_spent(record):
            print(f"lifetime spent: {record.get('lifetime_hours', 8):g}h in {args.session}",
                  file=sys.stderr)
            return EXIT_LIFETIME
        append(args.ledger, {
            "kind": "answer", "ts": time.time(), "session": args.session,
            "message": args.message, "text": args.text,
        })
    return 0


def cmd_close(args):
    if not args.message.strip():
        print("close needs the message id it judged; an empty key stops deduplicating",
              file=sys.stderr)
        return 2
    with locked(args.ledger):
        if current(load(args.ledger), args.session) is None:
            print(f"no open takeover: {args.session}", file=sys.stderr)
            return EXIT_NO_TAKEOVER
        append(args.ledger, {
            "kind": "close", "ts": time.time(), "session": args.session,
            "message": args.message, "reason": args.reason,
        })
    return 0


def adopter_digest(pair):
    with open(pair["adopter_session"], "rb") as handle:
        data = handle.read()
    rows = [json.loads(line) for line in data.splitlines() if line.strip()]
    if not rows or rows[0].get("type") != "session" or rows[0].get("id") != pair["adopter_id"]:
        raise ValueError("adopter session header mismatch")
    return hashlib.sha256(data).hexdigest()


def cmd_reserve(args):
    if not args.message.strip():
        print("reserve needs the assistant row id", file=sys.stderr)
        return 2
    with locked(args.ledger):
        records = load(args.ledger)
        status = state(records)
        key = [args.session, args.message]
        pair = next((row for row in status["paired"] if row.get("session") == args.session), None)
        matching_reuse = (pair and args.reuse and args.adopter_session == pair["adopter_session"]
                          and args.adopter_id == pair["adopter_id"])
        if matching_reuse:
            handback = next((row for row in status["handbacks"] if row.get("session") == args.session), None)
            try:
                matching_reuse = bool(handback and handback["digest"] == adopter_digest(pair))
            except (OSError, ValueError, KeyError):
                matching_reuse = False
        if (current(records, args.session) or args.session in status["paused"]
                or args.session in status["legacy_sessions"]
                or (pair and not matching_reuse) or (args.reuse and not matching_reuse)
                or any(item[0] == args.session for item in status["reserved"])
                or key in status["judged"] or key in status["launched"]):
            print(f"already open, pending or handled: {args.session} {args.message}", file=sys.stderr)
            return EXIT_OPEN
        reservation = {"kind": "reserve", "ts": time.time(), "session": args.session,
                       "message": args.message, "pane": args.pane, "budget": args.budget}
        if matching_reuse:
            reservation["adopter_digest"] = handback["digest"]
        append(args.ledger, reservation)
    return 0


def cmd_bind(args):
    identity = (args.herdr_session, args.adopter_pane, args.adopter_name,
                args.adopter_session, args.adopter_id)
    if any(not field.strip() for field in identity) or not os.path.isabs(args.adopter_session):
        print("bind needs complete identity and an absolute session path", file=sys.stderr)
        return 2
    with locked(args.ledger):
        status = state(load(args.ledger))
        if ([args.session, args.message] not in status["reserved"]
                or args.session in status["legacy_sessions"]
                or any(row.get("session") == args.session for row in status["open"])
                or any(row.get("session") == args.session
                       or (row.get("herdr_session") == args.herdr_session
                           and (row.get("adopter_pane") == args.adopter_pane
                                or row.get("adopter_name") == args.adopter_name))
                       or row.get("adopter_session") == args.adopter_session
                       or row.get("adopter_id") == args.adopter_id
                       for row in status["paired"])):
            print(f"no unpaired matching reservation: {args.session} {args.message}", file=sys.stderr)
            return EXIT_OPEN
        append(args.ledger, {"kind": "bind", "ts": time.time(), "session": args.session,
                             "message": args.message, "herdr_session": args.herdr_session,
                             "adopter_pane": args.adopter_pane, "adopter_name": args.adopter_name,
                             "adopter_session": args.adopter_session, "adopter_id": args.adopter_id})
    return 0


def cmd_check_reuse(args):
    with locked(args.ledger):
        status = state(load(args.ledger))
        pair = next((row for row in status["paired"] if row.get("session") == args.session), None)
        records = load(args.ledger)
        reservation = next((row for row in reversed(records) if row.get("kind") == "reserve"
                            and row.get("session") == args.session), None)
        if (not pair or not reservation or [args.session, args.message] not in status["reserved"]
                or reservation.get("message") != args.message or not reservation.get("adopter_digest")):
            print(f"reuse reservation unconfirmed: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        try:
            unchanged = reservation["adopter_digest"] == adopter_digest(pair)
        except (OSError, ValueError, KeyError):
            unchanged = False
        if not unchanged:
            print(f"adopter transcript changed: {args.session}", file=sys.stderr)
            return EXIT_OPEN
    return 0


def cmd_retire(args):
    if not args.absent:
        print("retire needs --absent: the operator must confirm the adopter is gone",
              file=sys.stderr)
        return 2
    with locked(args.ledger):
        records = load(args.ledger)
        status = state(records)
        if (current(records, args.session)
                or any(item[0] == args.session for item in status["reserved"])):
            print(f"takeover or reservation still active: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        if (not any(row.get("session") == args.session for row in status["paired"])
                and args.session not in status["legacy_sessions"]):
            print(f"nothing paired or unproven: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        append(args.ledger, {"kind": "retire", "ts": time.time(), "session": args.session})
    return 0


def cmd_handback(args):
    with locked(args.ledger):
        status = state(load(args.ledger))
        pair = next((row for row in status["paired"] if row.get("session") == args.session), None)
        if (not pair or any(row.get("session") == args.session for row in status["open"])
                or any(item[0] == args.session for item in status["reserved"])):
            print(f"session cannot be handed back: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        try:
            digest = adopter_digest(pair)
        except (OSError, ValueError, KeyError) as error:
            print(f"adopter transcript unconfirmed: {error}", file=sys.stderr)
            return EXIT_OPEN
        append(args.ledger, {"kind": "handback", "ts": time.time(), "session": args.session,
                             "digest": digest})
    return 0


def cmd_recover(args):
    with locked(args.ledger):
        records = load(args.ledger)
        if (current(records, args.session)
                or [args.session, args.message] not in state(records)["reserved"]):
            print(f"no matching recoverable reservation: {args.session} {args.message}", file=sys.stderr)
            return EXIT_OPEN
        append(args.ledger, {"kind": "recover", "ts": time.time(), "session": args.session,
                             "message": args.message, "not_delivered": args.not_delivered})
    return 0


def cmd_resume(args):
    with locked(args.ledger):
        records = load(args.ledger)
        status = state(records)
        if (args.session not in status["paused"] or current(records, args.session)
                or any(pair[0] == args.session for pair in status["reserved"])):
            print(f"session cannot resume: {args.session}", file=sys.stderr)
            return EXIT_OPEN
        append(args.ledger, {"kind": "resume", "ts": time.time(), "session": args.session})
    return 0


def cmd_launch(args):
    with locked(args.ledger):
        append(args.ledger, {
            "kind": "launch", "ts": time.time(), "session": args.session,
            "message": args.message, "pane": args.pane,
        })
    return 0


def cmd_list(args):
    records = load(args.ledger)
    if args.session:
        records = [row for row in records if row.get("session") == args.session]
    if args.json:
        print(json.dumps(state(records), ensure_ascii=False))
        return 0
    for row in records:
        kind = row.get("kind")
        if kind == "open":
            print(f"open    {row.get('session')}  {row.get('pane')} -> {row.get('adopter_pane')}  "
                  f"budget {row.get('budget')}")
        elif kind == "answer":
            print(f"answer  {row.get('session')}  {row.get('message')}  {str(row.get('text'))[:60]}")
        elif kind == "close":
            print(f"close   {row.get('session')}  {row.get('message')}  {row.get('reason')}")
        elif kind == "launch":
            print(f"launch  {row.get('session')}  {row.get('message')}  {row.get('pane')}")
        elif kind in ("reserve", "recover", "resume", "handback", "retire"):
            print(f"{kind:<7} {row.get('session')}  {row.get('message', '')}  {row.get('pane', '')}")
    return 0


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    opening = sub.add_parser("open")
    opening.add_argument("--ledger", required=True)
    opening.add_argument("--session", required=True, help="target session id")
    opening.add_argument("--pane", required=True, help="the target's pane")
    opening.add_argument("--adopter-pane", required=True, help="the pane the adopter runs in")
    opening.add_argument("--adopter-session")
    opening.add_argument("--adopter-id")
    opening.add_argument("--budget", type=int, default=None,
                         help="defaults to the budget the controller reserved with, else 10")
    opening.add_argument("--lifetime-hours", type=float, default=None,
                         help="compatibility for an older adopter; new takeovers omit this option")
    opening.set_defaults(func=cmd_open)

    checking = sub.add_parser("check")
    checking.add_argument("--ledger", required=True)
    checking.add_argument("--session", required=True)
    checking.set_defaults(func=cmd_check)

    answer = sub.add_parser("answer")
    answer.add_argument("--ledger", required=True)
    answer.add_argument("--session", required=True)
    answer.add_argument("--message", required=True, help="id of the assistant message being answered")
    answer.add_argument("--text", required=True)
    answer.set_defaults(func=cmd_answer)

    close = sub.add_parser("close")
    close.add_argument("--ledger", required=True)
    close.add_argument("--session", required=True)
    close.add_argument("--message", required=True, help="id of the message this takeover judged")
    close.add_argument("--reason", required=True, choices=REASONS)
    close.set_defaults(func=cmd_close)

    reserve = sub.add_parser("reserve")
    reserve.add_argument("--ledger", required=True)
    reserve.add_argument("--session", required=True)
    reserve.add_argument("--message", required=True)
    reserve.add_argument("--pane", required=True)
    reserve.add_argument("--budget", type=int, default=10)
    reserve.add_argument("--reuse", action="store_true")
    reserve.add_argument("--adopter-session")
    reserve.add_argument("--adopter-id")
    reserve.set_defaults(func=cmd_reserve)

    bind = sub.add_parser("bind")
    bind.add_argument("--ledger", required=True)
    bind.add_argument("--session", required=True)
    bind.add_argument("--message", required=True)
    bind.add_argument("--herdr-session", required=True)
    bind.add_argument("--adopter-pane", required=True)
    bind.add_argument("--adopter-name", required=True)
    bind.add_argument("--adopter-session", required=True)
    bind.add_argument("--adopter-id", required=True)
    bind.set_defaults(func=cmd_bind)

    reuse_check = sub.add_parser("check-reuse")
    reuse_check.add_argument("--ledger", required=True)
    reuse_check.add_argument("--session", required=True)
    reuse_check.add_argument("--message", required=True)
    reuse_check.set_defaults(func=cmd_check_reuse)

    retire = sub.add_parser("retire")
    retire.add_argument("--ledger", required=True)
    retire.add_argument("--session", required=True)
    retire.add_argument("--absent", action="store_true",
                        help="operator confirms the paired adopter is gone")
    retire.set_defaults(func=cmd_retire)

    handback = sub.add_parser("handback")
    handback.add_argument("--ledger", required=True)
    handback.add_argument("--session", required=True)
    handback.set_defaults(func=cmd_handback)

    recover = sub.add_parser("recover")
    recover.add_argument("--ledger", required=True)
    recover.add_argument("--session", required=True)
    recover.add_argument("--message", required=True)
    recover.add_argument("--not-delivered", action="store_true",
                         help="operator confirms no activation was delivered")
    recover.set_defaults(func=cmd_recover)

    resume = sub.add_parser("resume")
    resume.add_argument("--ledger", required=True)
    resume.add_argument("--session", required=True)
    resume.set_defaults(func=cmd_resume)

    launch = sub.add_parser("launch")
    launch.add_argument("--ledger", required=True)
    launch.add_argument("--session", required=True)
    launch.add_argument("--message", required=True, help="id of the message the new adopter is being started for")
    launch.add_argument("--pane", required=True, help="the pane the new adopter was started in")
    launch.set_defaults(func=cmd_launch)

    listing = sub.add_parser("list")
    listing.add_argument("--ledger", required=True)
    listing.add_argument("--session")
    listing.add_argument("--json", action="store_true", help="state the controller reads")
    listing.set_defaults(func=cmd_list)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
