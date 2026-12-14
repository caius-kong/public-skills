#!/usr/bin/env python3
"""New takeovers have no lifetime cap; old open records retain their terms."""
import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Lifetime(unittest.TestCase):
    def test_new_open_has_no_lifetime_cap(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            opened = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1")
            self.assertEqual(opened.returncode, 0, opened.stderr)
            ledger = work / "ledger.jsonl"
            rows = [json.loads(line) for line in ledger.read_text().splitlines()]
            self.assertNotIn("lifetime_hours", rows[0])
            rows[0]["started"] = time.time() - 365 * 24 * 3600
            ledger.write_text("".join(json.dumps(row) + "\n" for row in rows))
            self.assertEqual(fixture.ledger(work, "check", "--session", "s1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "answer", "--session", "s1", "--message", "a1", "--text", "ok").returncode, 0)

    def test_legacy_open_keeps_recorded_limit(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            row = {"kind": "open", "ts": 1, "session": "s1", "pane": "w1:p1", "adopter_pane": "w9:p1",
                   "started": time.time() - 7200, "budget": 10, "lifetime_hours": 1}
            (work / "ledger.jsonl").write_text(json.dumps(row) + "\n")
            self.assertEqual(fixture.ledger(work, "check", "--session", "s1").returncode, 7)
            self.assertEqual(fixture.ledger(work, "answer", "--session", "s1", "--message", "a1", "--text", "late").returncode, 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
