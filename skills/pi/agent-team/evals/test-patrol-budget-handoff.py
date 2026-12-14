#!/usr/bin/env python3
"""The controller's budget reaches the takeover record the adopter opens."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class BudgetHandoff(unittest.TestCase):
    def test_open_inherits_the_reserved_budget(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1", "--budget", "3").returncode, 0)
            opened = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                    "--adopter-pane", "w9:p1")
            self.assertEqual(opened.returncode, 0, opened.stderr)
            self.assertEqual(fixture.state(work)["open"][0]["budget"], 3)
            for message in ("a1", "a2", "a3"):
                self.assertEqual(fixture.ledger(work, "answer", "--session", "s1", "--message", message,
                                                "--text", "x").returncode, 0)
            over = fixture.ledger(work, "answer", "--session", "s1", "--message", "a4", "--text", "x")
            self.assertEqual(over.returncode, 5, over.stderr)

    def test_open_cannot_override_the_reserved_budget(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1", "--budget", "3").returncode, 0)
            raised = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                    "--adopter-pane", "w9:p1", "--budget", "100")
            self.assertNotEqual(raised.returncode, 0, "a caller must not raise the cap")
            self.assertEqual(fixture.state(work)["open"], [])
            matched = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                     "--adopter-pane", "w9:p1", "--budget", "3")
            self.assertEqual(matched.returncode, 0, matched.stderr)
            self.assertEqual(fixture.state(work)["open"][0]["budget"], 3)

    def test_an_explicit_zero_budget_stays_zero(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1", "--budget", "0").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1").returncode, 0)
            self.assertEqual(fixture.state(work)["open"][0]["budget"], 0)
            self.assertEqual(fixture.ledger(work, "check", "--session", "s1").returncode, 5)

    def test_open_without_a_reservation_still_defaults_to_ten(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "open", "--session", "s2", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1").returncode, 0)
            self.assertEqual(fixture.state(work)["open"][0]["budget"], 10)

    def test_controller_reserves_with_its_own_budget(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)], "--budget", "3")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("/skill:agent-team patrol target1 --budget 3", calls)
            rows = [json.loads(line) for line in (work / "ledger.jsonl").read_text().splitlines()
                    if line.strip()]
            reserved = next(row for row in rows if row["kind"] == "reserve")
            self.assertEqual(reserved["budget"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
