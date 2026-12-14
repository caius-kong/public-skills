#!/usr/bin/env python3
"""Operator hand-back applies only to the inspected adopter transcript state."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Handback(unittest.TestCase):
    def test_changed_adopter_transcript_requires_new_handback_before_reuse(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            adopter = fixture.transcript(work, "pi-1", [("u1", "user", None, 60),
                                                        ("a1", "assistant", "stop", 30)])
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "m1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "m1",
                                            "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-s1", "--adopter-session", str(adopter),
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1", "--adopter-session", str(adopter),
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", "--session", "s1", "--message", "m1",
                                            "--reason", "done").returncode, 0)
            reuse = ("reserve", "--session", "s1", "--message", "m2", "--pane", "w1:p1", "--reuse",
                     "--adopter-session", str(adopter), "--adopter-id", "pi-1")
            self.assertNotEqual(fixture.ledger(work, *reuse).returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            with adopter.open("a", encoding="utf-8") as handle:
                handle.write('{"type":"message","id":"u2","message":{"role":"user"}}\n')
            self.assertNotEqual(fixture.ledger(work, *reuse).returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            reserved = fixture.ledger(work, *reuse)
            self.assertEqual(reserved.returncode, 0, reserved.stderr)
            self.assertNotEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "m2").returncode, 0)
            abandoned = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                       "--adopter-pane", "w9:p1", "--adopter-session", str(adopter),
                                       "--adopter-id", "pi-1")
            self.assertNotEqual(abandoned.returncode, 0)
            later = ("reserve", "--session", "s1", "--message", "m3", "--pane", "w1:p1", "--reuse",
                     "--adopter-session", str(adopter), "--adopter-id", "pi-1")
            self.assertNotEqual(fixture.ledger(work, *later).returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            self.assertEqual(fixture.ledger(work, *later).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
