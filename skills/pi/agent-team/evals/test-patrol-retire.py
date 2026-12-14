#!/usr/bin/env python3
"""A paired or unproven target can be released, but only by an explicit operator act."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)

BIND = ("--herdr-session", "h", "--adopter-pane", "w9:p1", "--adopter-name", "patrol-s1",
        "--adopter-session", "/sessions/adopter.jsonl", "--adopter-id", "pi-1")


class Retire(unittest.TestCase):
    def test_retire_needs_the_operator_assertion(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            *BIND).returncode, 0)
            pending = fixture.ledger(work, "retire", "--session", "s1", "--absent")
            self.assertNotEqual(pending.returncode, 0, "a pending reservation must block retiring")
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            unasserted = fixture.ledger(work, "retire", "--session", "s1")
            self.assertNotEqual(unasserted.returncode, 0, "retiring needs the operator's --absent")
            self.assertEqual(len(fixture.state(work)["paired"]), 1)
            self.assertEqual(fixture.ledger(work, "retire", "--session", "s1", "--absent").returncode, 0)
            self.assertEqual(fixture.state(work)["paired"], [])
            self.assertNotEqual(fixture.ledger(work, "retire", "--session", "s1", "--absent").returncode, 0)

    def test_retired_target_accepts_a_new_adopter(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            *BIND).returncode, 0)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "retire", "--session", "s1", "--absent").returncode, 0)
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2",
                                            "--pane", "w1:p1").returncode, 0)
            second = ("--herdr-session", "h", "--adopter-pane", "w9:p7", "--adopter-name", "patrol-s1b",
                      "--adopter-session", "/sessions/other.jsonl", "--adopter-id", "pi-2")
            bound = fixture.ledger(work, "bind", "--session", "s1", "--message", "a2", *second)
            self.assertEqual(bound.returncode, 0, bound.stderr)

    def test_legacy_mark_can_be_released(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "s1", "--message", "a1",
                                            "--reason", "done").returncode, 0)
            self.assertIn("s1", fixture.state(work)["legacy_sessions"])
            self.assertNotEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2",
                                               "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "retire", "--session", "s1", "--absent").returncode, 0)
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2",
                                            "--pane", "w1:p1").returncode, 0)

    def test_retire_refuses_while_a_takeover_or_reservation_is_open(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            *BIND).returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1", "--adopter-session",
                                            "/sessions/adopter.jsonl", "--adopter-id", "pi-1").returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "retire", "--session", "s1", "--absent").returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
