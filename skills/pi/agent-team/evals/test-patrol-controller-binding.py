#!/usr/bin/env python3
"""Controller does not activate a fresh adopter without a verified Pi identity."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class ControllerBinding(unittest.TestCase):
    def test_verified_prebound_adopter_is_paired_before_prompt(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("u1", "user", None, 90),
                                                           ("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)], env_extra={
                "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(work / "identity.json"),
                "PATROL_FAKE_REQUIRE_BIND": str(work / "ledger.jsonl")})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("adopted target1", proc.stdout)
            self.assertEqual(calls.count("agent start patrol-target1"), 1, calls)
            self.assertEqual(calls.count("agent get patrol-target1"), 1, calls)
            self.assertEqual(calls.count("agent prompt patrol-target1"), 1, calls)
            pair = fixture.state(work)["paired"]
            self.assertEqual(len(pair), 1)
            self.assertEqual(pair[0]["adopter_id"], "fake-adopter-id")
            self.assertEqual(pair[0]["adopter_pane"], "w9:p99")
            self.assertTrue(Path(pair[0]["adopter_session"]).is_file())
            self.assertIn("--session " + pair[0]["adopter_session"], calls)

    def test_mismatched_live_identity_stays_unconfirmed_without_prompt(self):
        for bad in ("name", "pane", "path", "busy", "agent", "header", "partial", "prior-user"):
            with self.subTest(bad=bad), tempfile.TemporaryDirectory() as root:
                work = fixture.case_dir(root, "case")
                target = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
                proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)], env_extra={
                    "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_BAD_IDENTITY": bad,
                    "PATROL_FAKE_IDENTITY_FILE": str(work / "identity.json")})
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotIn("agent prompt", calls)
                self.assertNotIn("pane close", calls)
                self.assertIn(["target1", "a1"], fixture.state(work)["reserved"])
                self.assertEqual(fixture.state(work)["paired"], [])

    def test_unreadable_identity_does_not_block_other_targets(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            first = fixture.transcript(work, "first1", [("a1", "assistant", "stop", 60)])
            second = fixture.transcript(work, "second1", [("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", first), fixture.agent("w1:p2", second)],
                                          env_extra={"PATROL_FAKE_IDENTITY": "verified",
                                                     "PATROL_FAKE_BAD_IDENTITY": "unreadable-first",
                                                     "PATROL_FAKE_IDENTITY_FILE": str(work / "identity.json"),
                                                     "PATROL_FAKE_REQUIRE_BIND": str(work / "ledger.jsonl")})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("failed to adopt first1", proc.stdout)
            self.assertNotIn("agent prompt patrol-first1", calls)
            self.assertIn("agent prompt patrol-second1", calls)

    def test_explicit_handback_reuses_same_verified_adopter(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("a2", "assistant", "stop", 60)])
            adopter = fixture.transcript(work, "pi-1", [("u1", "user", None, 90),
                                                         ("a1", "assistant", "stop", 80)])
            old = ("--session", "target1", "--message", "a1")
            self.assertEqual(fixture.ledger(work, "reserve", *old, "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", *old, "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-target1", "--adopter-session", str(adopter),
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "target1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1", "--adopter-session", str(adopter),
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", *old, "--reason", "done").returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "target1").returncode, 0)
            live = fixture.agent("w9:p1", adopter, name="patrol-target1")
            identity = work / "identity.json"
            identity.write_text(json.dumps(live))
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target), live], env_extra={
                "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(identity),
                "PATROL_FAKE_REQUIRE_BIND": str(work / "ledger.jsonl")})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("pane split", calls)
            self.assertNotIn("agent start", calls)
            self.assertEqual(calls.count("agent prompt patrol-target1"), 1, calls)
            self.assertIn(["target1", "a2"], fixture.state(work)["reserved"])
            rows = [json.loads(line) for line in (work / "ledger.jsonl").read_text().splitlines()
                    if line.strip()]
            reuse_row = [row for row in rows if row["kind"] == "reserve" and row["message"] == "a2"]
            self.assertEqual(len(reuse_row), 1, rows)
            self.assertEqual(reuse_row[0].get("adopter_digest") is not None, True, reuse_row[0])
            (work / "calls.log").unlink()
            again, second = fixture.control(work, [fixture.agent("w1:p1", target), live], env_extra={
                "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(identity)})
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertNotIn("agent prompt", second)
            self.assertNotIn("agent start", second)

    def test_reuse_requires_current_handback_and_matching_live_identity(self):
        for variant in ("no-handback", "changed", "after-reserve", "name", "pane", "path", "busy", "unknown", "agent"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as root:
                work = fixture.case_dir(root, "case")
                target = fixture.transcript(work, "target1", [("a2", "assistant", "stop", 60)])
                adopter = fixture.transcript(work, "pi-1", [("u1", "user", None, 90)])
                old = ("--session", "target1", "--message", "a1")
                self.assertEqual(fixture.ledger(work, "reserve", *old, "--pane", "w1:p1").returncode, 0)
                self.assertEqual(fixture.ledger(work, "bind", *old, "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                                "--adopter-name", "patrol-target1", "--adopter-session", str(adopter),
                                                "--adopter-id", "pi-1").returncode, 0)
                self.assertEqual(fixture.ledger(work, "recover", *old).returncode, 0)
                if variant != "no-handback":
                    self.assertEqual(fixture.ledger(work, "handback", "--session", "target1").returncode, 0)
                if variant == "changed":
                    with adopter.open("a", encoding="utf-8") as handle:
                        handle.write('{"type":"message","id":"u2","message":{"role":"user"}}\n')
                live = fixture.agent("w9:p1", adopter, name="patrol-target1")
                identity = work / "identity.json"
                identity.write_text(json.dumps(live))
                env = {"PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(identity)}
                if variant not in ("no-handback", "changed"):
                    env["PATROL_FAKE_BAD_IDENTITY"] = variant
                proc, calls = fixture.control(work, [fixture.agent("w1:p1", target), live], env_extra=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertNotIn("agent start", calls)
                self.assertNotIn("agent prompt", calls)
                self.assertNotIn("pane close", calls)

    def test_adopter_arguments_reach_the_started_agent(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)],
                                          "--adopter-arg=--model", "--adopter-arg=x/y")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            start = next(line for line in calls.splitlines() if "agent start" in line)
            self.assertIn("--session ", start)
            pinned = str(fixture.CONTROLLER.parent.parent / "SKILL.md")
            self.assertIn("--skill " + pinned, start)
            self.assertTrue(start.endswith("--model x/y"), start)

    def test_an_adopter_argument_cannot_add_a_second_skill(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)],
                                          "--adopter-arg=--skill", "--adopter-arg=/other/SKILL.md")
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn("agent start", calls)


    def test_budget_paused_target_is_named_not_reused(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("a2", "assistant", "stop", 60)])
            adopter = fixture.transcript(work, "pi-1", [("u1", "user", None, 90)])
            old = ("--session", "target1", "--message", "a1")
            self.assertEqual(fixture.ledger(work, "reserve", *old, "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", *old, "--herdr-session", "s",
                                            "--adopter-pane", "w9:p1", "--adopter-name", "patrol-target1",
                                            "--adopter-session", str(adopter), "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "target1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p1", "--adopter-session", str(adopter),
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "close", *old, "--reason", "budget").returncode, 0)
            live = fixture.agent("w9:p1", adopter, name="patrol-target1")
            identity = work / "identity.json"
            identity.write_text(json.dumps(live))
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target), live], env_extra={
                "PATROL_FAKE_IDENTITY": "verified", "PATROL_FAKE_IDENTITY_FILE": str(identity)})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("paused target1", proc.stdout)
            self.assertNotIn("agent prompt", calls)
            self.assertNotIn("agent start", calls)

    def test_missing_adopter_session_ref_stays_unconfirmed_without_prompt(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "target1", [("u1", "user", None, 90),
                                                           ("a1", "assistant", "stop", 60)])
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)],
                                          env_extra={"PATROL_FAKE_IDENTITY": "none"})
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("agent start patrol-target1", calls)
            self.assertIn("agent get patrol-target1", calls)
            self.assertNotIn("agent prompt", calls)
            self.assertNotIn("pane close", calls)
            self.assertIn(["target1", "a1"], fixture.state(work)["reserved"])
            self.assertEqual(fixture.state(work)["paired"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
