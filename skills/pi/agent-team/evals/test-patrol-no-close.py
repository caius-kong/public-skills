#!/usr/bin/env python3
"""The patrol controller never closes a pane after an uncertain failure."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class NoAutomaticClose(unittest.TestCase):
    def test_failed_adoption_leaves_panes_for_the_operator(self):
        for failed, env in (
            ("split", {"PATROL_FAKE_FAIL_PANE": "w1:p1"}),
            ("start", {"PATROL_FAKE_FAIL_START": "patrol-target1"}),
            ("prompt", {"PATROL_FAKE_FAIL_PROMPT": "patrol-target1"}),
        ):
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as root:
                work = fixture.case_dir(root, "case")
                path = fixture.transcript(work, "target1", [("u1", "user", None, 90),
                                                            ("a1", "assistant", "stop", 60)])
                proc, calls = fixture.control(work, [fixture.agent("w1:p1", path)], env_extra=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("failed to adopt target1", proc.stdout)
                self.assertNotIn("pane close", calls, calls)


if __name__ == "__main__":
    unittest.main(verbosity=2)
