#!/usr/bin/env python3
"""A single target message has at most one in-flight activation."""
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Reservation(unittest.TestCase):
    def test_competing_reservations_have_one_winner(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            command = [sys.executable, str(fixture.LEDGER), "reserve", "--ledger", str(work / "ledger.jsonl"),
                       "--session", "target1", "--message", "a1", "--pane", "w9:p1"]
            children = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                        for _ in range(6)]
            for child in children:
                child.communicate(timeout=20)
            self.assertEqual(sum(child.returncode == 0 for child in children), 1,
                             f"exit codes: {[child.returncode for child in children]}")
            self.assertEqual(fixture.state(work)["reserved"], [["target1", "a1"]])


if __name__ == "__main__":
    unittest.main(verbosity=2)
