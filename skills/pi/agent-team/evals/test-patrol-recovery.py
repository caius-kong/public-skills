#!/usr/bin/env python3
"""Unresolved reservations pause the target until an operator resolves them."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Recovery(unittest.TestCase):
    def test_failed_start_reports_and_pauses_new_target_message(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            old = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
            target = fixture.agent("w1:p1", old)
            first, calls = fixture.control(work, [target], env_extra={"PATROL_FAKE_FAIL_START": "patrol-target1"})
            self.assertIn("failed to adopt target1", first.stdout)
            self.assertNotIn("pane close", calls)
            target_path = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60),
                                                                 ("a2", "assistant", "stop", 20)])
            second, calls = fixture.control(work, [fixture.agent("w1:p1", target_path)])
            self.assertEqual(calls.count("agent start patrol-target1"), 1, calls)
            self.assertIn("target1", second.stdout, second.stdout)
            self.assertTrue("unconfirmed" in second.stdout or "pending" in second.stdout, second.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
