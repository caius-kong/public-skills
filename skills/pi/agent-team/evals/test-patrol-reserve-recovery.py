#!/usr/bin/env python3
"""A pending activation blocks the target until takeover or explicit recovery."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ReserveRecovery(unittest.TestCase):
    def test_explicit_recovery_after_unconfirmed_reservation(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            reserve = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1")
            self.assertEqual(reserve.returncode, 0, reserve.stderr)
            pending = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1")
            self.assertNotEqual(pending.returncode, 0)
            self.assertIn("s1", fixture.ledger(work, "list").stdout)
            self.assertNotEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "wrong").returncode, 0)
            recovered = fixture.ledger(work, "recover", "--session", "s1", "--message", "a1")
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            self.assertNotEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1").returncode, 0)
            later = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1")
            self.assertEqual(later.returncode, 0, later.stderr)

    def test_recovery_after_confirmed_no_delivery_allows_same_row_retry(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            args = ("--session", "s1", "--message", "a1")
            self.assertEqual(fixture.ledger(work, "reserve", *args, "--pane", "w1:p1").returncode, 0)
            recovered = fixture.ledger(work, "recover", *args, "--not-delivered")
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            retried = fixture.ledger(work, "reserve", *args, "--pane", "w1:p1")
            self.assertEqual(retried.returncode, 0, retried.stderr)

    def test_old_unconfirmed_launch_blocks_new_rows_until_recovered(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "launch", "--session", "s1", "--message", "a1", "--pane", "w9:p1").returncode, 0)
            blocked = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1")
            self.assertNotEqual(blocked.returncode, 0, blocked.stderr)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1").returncode, 0)

    def test_budget_exhaustion_requires_explicit_operator_resume(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            adopter = str(fixture.transcript(work, "pi-1", [("u1", "user", None, 60)]))
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1", "--herdr-session", "h1", "--adopter-pane", "w9:p1", "--adopter-name", "patrol-s1", "--adopter-session", adopter, "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1", "--adopter-session", adopter, "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "s1", "--message", "a1", "--reason", "budget").returncode, 0)
            pending = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1")
            self.assertNotEqual(pending.returncode, 0)
            self.assertEqual(fixture.ledger(work, "resume", "--session", "s1").returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            reuse = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1",
                                   "--reuse", "--adopter-session", adopter, "--adopter-id", "pi-1")
            self.assertEqual(reuse.returncode, 0, reuse.stderr)

    def test_budget_close_cannot_be_bypassed_by_direct_open(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1", "--budget", "1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "answer", "--session", "s1", "--message", "a1", "--text", "yes").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "s1", "--message", "a2", "--reason", "budget").returncode, 0)
            blocked = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1")
            self.assertNotEqual(blocked.returncode, 0, blocked.stderr)
            self.assertEqual(fixture.ledger(work, "resume", "--session", "s1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1").returncode, 0)

    def test_operator_recovery_cannot_release_active_takeover(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1").returncode, 0)
            refused = fixture.ledger(work, "recover", "--session", "s1", "--message", "a1")
            self.assertNotEqual(refused.returncode, 0)
            self.assertEqual(len(fixture.state(work)["open"]), 1)

    def test_normal_completion_leaves_later_message_eligible(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            adopter = str(fixture.transcript(work, "pi-1", [("u1", "user", None, 60)]))
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1", "--herdr-session", "h1", "--adopter-pane", "w9:p1", "--adopter-name", "patrol-s1", "--adopter-session", adopter, "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1", "--adopter-pane", "w9:p1", "--adopter-session", adopter, "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "s1", "--message", "a1", "--reason", "done").returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1", "--pane", "w1:p1").returncode, 0)
            later = fixture.ledger(work, "reserve", "--session", "s1", "--message", "a2", "--pane", "w1:p1",
                                   "--reuse", "--adopter-session", adopter, "--adopter-id", "pi-1")
            self.assertEqual(later.returncode, 0, "reuse reservation not implemented: " + later.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
