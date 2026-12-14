#!/usr/bin/env python3
"""Only legacy takeovers are evaluated against a recorded lifetime."""
import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ControllerLifetime(unittest.TestCase):
    def test_new_active_takeover_is_not_expired(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "s1", [("a1", "assistant", "stop", 60)])
            adopter = fixture.transcript(work, "adopter", [("a1", "assistant", "stop", 60)])
            fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1")
            ledger = work / "ledger.jsonl"
            rows = [json.loads(line) for line in ledger.read_text().splitlines()]
            rows[0]["started"] = time.time() - 30 * 24 * 3600
            ledger.write_text("".join(json.dumps(row) + "\n" for row in rows))
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target),
                                                  fixture.agent("w9:p1", adopter, name="patrol-s1")])
            self.assertNotIn("unfinished s1", proc.stdout)
            self.assertEqual(fixture.reports(work), [])
            self.assertNotIn("pane close", calls)

    def test_legacy_expiry_uses_recorded_limit_not_controller_default(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "s1", [("a1", "assistant", "stop", 60)])
            adopter = fixture.transcript(work, "adopter", [("a1", "assistant", "stop", 60)])
            fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1",
                           "--lifetime-hours", "1")
            ledger = work / "ledger.jsonl"
            rows = [json.loads(line) for line in ledger.read_text().splitlines()]
            rows[0]["started"] = time.time() - 2 * 3600
            ledger.write_text("".join(json.dumps(row) + "\n" for row in rows))
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target),
                                                  fixture.agent("w9:p1", adopter, name="patrol-s1")])
            self.assertIn("unfinished s1", proc.stdout)
            self.assertIn("lifetime 1h", proc.stdout)
            self.assertEqual(len(fixture.reports(work)), 1)
            self.assertEqual(len(fixture.state(work)["open"]), 1)
            self.assertNotIn("pane close", calls)


if __name__ == "__main__":
    unittest.main(verbosity=2)
