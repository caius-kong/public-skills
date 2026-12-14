#!/usr/bin/env python3
"""Check independent dispatch evidence from two Pi JSONL session files.

This checks the launch/brief boundary, not the accuracy of the final report.
"""
import argparse
import json
import sys
from pathlib import Path


def load(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    session_id = next(row['id'] for row in rows if row.get('type') == 'session')
    return session_id, [row['message'] for row in rows if row.get('type') == 'message']


def texts(message):
    return '\n'.join(part['text'] for part in message['content'] if part.get('type') == 'text')


def receipts(messages):
    for message in messages:
        if message['role'] != 'toolResult' or message.get('isError'):
            continue
        for line in texts(message).splitlines():
            try:
                result = json.loads(line).get('result', {})
            except (AttributeError, ValueError):
                continue
            if isinstance(result, dict):
                yield result


def check(coordinator_path, worker_path, task):
    coordinator_id, coordinator = load(coordinator_path)
    user = [texts(m) for m in coordinator if m['role'] == 'user']
    if (len(user) != 1 or not user[0].startswith('<skill name="agent-team" ')
            or user[0].partition('\n</skill>\n\n')[2] != task):
        return 'coordinator did not receive exactly one expanded invocation with the raw task'

    events = list(receipts(coordinator))
    launches = [r.get('agent', {}) for r in events if r.get('type') == 'agent_started']
    if any(agent.get('agent') != 'pi' for agent in launches):
        return 'coordinator launched a different harness before or during dispatch'

    calls = {p['name'] for m in coordinator if m['role'] == 'assistant'
             for p in m['content'] if p.get('type') == 'toolCall'}
    if forbidden := calls & {'web_search', 'fetch_content', 'get_search_content', 'source_check', 'subagent'}:
        return f'coordinator used task execution or substitute delegation tools: {", ".join(sorted(forbidden))}'
    if not launches:
        return 'no successful same-harness Herdr launch receipt'
    if worker_path is None:
        return 'missing independent worker transcript'
    worker_id, worker = load(worker_path)
    # Pi may create its transcript after Herdr acknowledges the launch.
    # Bind a later submission to that launch by terminal and agent identity.
    worker_session = worker_path.resolve()
    pending = set()
    bound = False
    for event in events:
        agent = event.get('agent', {})
        identity = (agent.get('terminal_id'), agent.get('name'), agent.get('agent'))
        session = (agent.get('agent_session') or {}).get('value')
        # Isolated profiles can reach the same transcript through a shorter symlink.
        matches_worker = bool(session) and Path(session).resolve() == worker_session
        if event.get('type') == 'agent_started':
            if matches_worker:
                bound = True
            if all(identity) and not session:
                pending.add(identity)
        if event.get('type') == 'agent_prompted' and identity in pending and matches_worker:
            bound = True
    if worker_id == coordinator_id or not bound:
        return 'worker transcript does not belong to a newly launched independent session'
    if not any(m['role'] == 'user' and texts(m).strip() for m in worker):
        return 'worker transcript has no submitted brief'
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('coordinator', type=Path)
    parser.add_argument('--worker', type=Path)
    parser.add_argument('--task', required=True, help='Exact task text after the slash command')
    args = parser.parse_args()
    try:
        failure = check(args.coordinator, args.worker, args.task)
    except (OSError, ValueError, KeyError, StopIteration) as exc:
        print(f'INVALID evidence: {type(exc).__name__}', file=sys.stderr)
        return 2
    print(f'FAIL: {failure}' if failure else 'PASS: exact invocation and independent dispatch evidence')
    return int(failure is not None)


if __name__ == '__main__':
    sys.exit(main())
