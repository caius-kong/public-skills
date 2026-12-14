#!/usr/bin/env python3
"""Competing scans cannot start adopters for different rows of one target."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Concurrency(unittest.TestCase):
    def test_overlapping_scans_of_different_rows_create_one_adopter(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            old = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
            newer_dir = fixture.case_dir(work, "new")
            new = fixture.transcript(newer_dir, "target1", [("a2", "assistant", "stop", 20)])
            lists = [work / "list1.json", work / "list2.json"]
            for listing, path in zip(lists, (old, new)):
                listing.write_text(json.dumps([fixture.agent("w1:p1", path)]))
            env = {**os.environ, "PATH": f"{fixture.FIXTURES}:{os.environ['PATH']}",
                   "PATROL_FAKE_CALLS": str(work / "calls.log"), "PATROL_FAKE_PANE": "w9:p99",
                   "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(work / "identity.json"),
                   "PATROL_FAKE_REQUIRE_BIND": str(work / "ledger.jsonl")}
            cmd = [sys.executable, str(fixture.CONTROLLER), "--herdr-session", "s", "--ledger",
                   str(work / "ledger.jsonl"), "--reports", str(work / "reports")]
            children = [subprocess.Popen(cmd, env={**env, "PATROL_FAKE_AGENTS": str(listing)},
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                        for listing in lists]
            for child in children:
                _, stderr = child.communicate(timeout=20)
                self.assertEqual(child.returncode, 0, stderr)
            calls = (work / "calls.log").read_text()
            self.assertEqual(calls.count("agent start patrol-target1"), 1, calls)
            self.assertEqual(calls.count("agent prompt patrol-target1"), 1, calls)


if __name__ == "__main__":
    unittest.main(verbosity=2)
