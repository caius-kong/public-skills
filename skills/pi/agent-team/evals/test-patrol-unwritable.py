#!/usr/bin/env python3
"""An unwritable ledger must prevent repeated creation across scans."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class LedgerFailure(unittest.TestCase):
    def test_unwritable_ledger_prevents_creating_adopters(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            path = fixture.transcript(work, "target1", [("u1", "user", None, 90),
                                                        ("a1", "assistant", "stop", 60)])
            ledger = work / "ledger.jsonl"
            ledger.write_text("")
            ledger.chmod(0o444)
            try:
                for _ in range(3):
                    proc, calls = fixture.control(work, [fixture.agent("w1:p1", path)])
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotIn("agent start patrol-target1", calls, calls)
            finally:
                ledger.chmod(0o644)
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", path)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(calls.count("agent start patrol-target1"), 1, calls)


if __name__ == "__main__":
    unittest.main(verbosity=2)
