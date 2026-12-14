#!/usr/bin/env python3
"""A historical adopter without verifiable identity is not silently replaced."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class LegacyPairing(unittest.TestCase):
    def test_closed_legacy_takeover_does_not_imply_adopter_absence(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("u1", "user", None, 90),
                                                           ("a1", "assistant", "stop", 80),
                                                           ("u2", "user", None, 60),
                                                           ("a2", "assistant", "stop", 40)])
            self.assertEqual(fixture.ledger(work, "open", "--session", "target1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "target1", "--message", "a1",
                                            "--reason", "done").returncode, 0)
            reserve = fixture.ledger(work, "reserve", "--session", "target1", "--message", "a2",
                                     "--pane", "w1:p1")
            self.assertNotEqual(reserve.returncode, 0, reserve.stderr)
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("pane split", calls)
            self.assertNotIn("agent start", calls)
            self.assertNotIn("agent prompt", calls)
            self.assertIn("target1", proc.stdout)


    def test_historical_reservation_after_close_cannot_be_released_by_unrelated_close(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "open", "--session", "target1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "launch", "--session", "target1", "--message", "a2",
                                            "--pane", "w9:p2").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "target1", "--message", "a1",
                                            "--reason", "done").returncode, 0)
            self.assertIn(["target1", "a2"], fixture.state(work)["reserved"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
