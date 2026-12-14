#!/usr/bin/env python3
"""A controller can durably bind one verified adopter identity to a reservation."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("patrol_fixtures", Path(__file__).with_name("check-patrol.py"))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class Pairing(unittest.TestCase):
    def test_binding_requires_pending_message_and_persists_identity(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            args = ("--session", "s1", "--message", "a1", "--herdr-session", "h1",
                    "--adopter-pane", "w9:p1", "--adopter-name", "patrol-s1",
                    "--adopter-session", "/sessions/adopter.jsonl", "--adopter-id", "pi-1")
            self.assertNotEqual(fixture.ledger(work, "bind", *args).returncode, 0)
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            bound = fixture.ledger(work, "bind", *args)
            self.assertEqual(bound.returncode, 0, bound.stderr)
            pair = fixture.state(work)["paired"]
            self.assertEqual(len(pair), 1)
            self.assertEqual((pair[0]["session"], pair[0]["herdr_session"], pair[0]["adopter_pane"],
                              pair[0]["adopter_name"], pair[0]["adopter_session"], pair[0]["adopter_id"]),
                             ("s1", "h1", "w9:p1", "patrol-s1", "/sessions/adopter.jsonl", "pi-1"))

    def test_paired_open_requires_matching_identity_and_live_reservation(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-s1", "--adopter-session", "/s1.jsonl",
                                            "--adopter-id", "pi-1").returncode, 0)
            base = ("--session", "s1", "--pane", "w1:p1")
            self.assertNotEqual(fixture.ledger(work, "open", *base, "--adopter-pane", "w9:p2").returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "open", *base, "--adopter-pane", "w9:p1").returncode, 0)
            opened = fixture.ledger(work, "open", *base, "--adopter-pane", "w9:p1", "--adopter-session",
                                    "/s1.jsonl", "--adopter-id", "pi-1")
            self.assertEqual(opened.returncode, 0, opened.stderr)

    def test_reuse_reservation_rejects_wrong_session_or_id(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            adopter = str(fixture.transcript(work, "pi-1", [("u1", "user", None, 60)]))
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-s1", "--adopter-session", adopter,
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "handback", "--session", "s1").returncode, 0)
            base = ["--session", "s1", "--message", "a2", "--pane", "w1:p1", "--reuse",
                    "--adopter-session", adopter, "--adopter-id", "pi-1"]
            for flag in ("--adopter-session", "--adopter-id"):
                args = base.copy()
                args[args.index(flag) + 1] = "wrong"
                self.assertNotEqual(fixture.ledger(work, "reserve", *args).returncode, 0)
            self.assertEqual(fixture.ledger(work, "reserve", *base).returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "reserve", *base).returncode, 0)

    def test_recovery_does_not_authorize_unreserved_paired_open(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-s1", "--adopter-session", "/s1.jsonl",
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            opened = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                    "--adopter-pane", "w9:p1", "--adopter-session", "/s1.jsonl",
                                    "--adopter-id", "pi-1")
            self.assertNotEqual(opened.returncode, 0, opened.stderr)

    def test_recovery_cannot_cause_an_unverified_replacement(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            target = fixture.transcript(work, "s1", [("a2", "assistant", "stop", 60)])
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                            "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                            "--adopter-name", "patrol-s1", "--adopter-session", "/s1.jsonl",
                                            "--adopter-id", "pi-1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "recover", "--session", "s1", "--message", "a1").returncode, 0)
            proc, calls = fixture.control(work, [fixture.agent("w1:p1", target)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("pane split", calls)
            self.assertNotIn("agent start", calls)
            self.assertNotIn("agent prompt", calls)
            self.assertIn("s1", proc.stdout)

    def test_binding_rejects_missing_identity_fields(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            base = ["--session", "s1", "--message", "a1", "--herdr-session", "s",
                    "--adopter-pane", "w9:p1", "--adopter-name", "patrol-s1",
                    "--adopter-session", "/s1.jsonl", "--adopter-id", "pi-1"]
            for flag in ("--herdr-session", "--adopter-pane", "--adopter-name",
                         "--adopter-session", "--adopter-id"):
                with self.subTest(flag=flag):
                    args = base.copy()
                    args[args.index(flag) + 1] = " "
                    self.assertNotEqual(fixture.ledger(work, "bind", *args).returncode, 0)
            args = base.copy()
            args[args.index("--adopter-session") + 1] = "relative.jsonl"
            self.assertNotEqual(fixture.ledger(work, "bind", *args).returncode, 0)
            self.assertEqual(fixture.state(work)["paired"], [])

    def test_cannot_bind_a_reservation_already_opened_by_another_adopter(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            self.assertEqual(fixture.ledger(work, "reserve", "--session", "s1", "--message", "a1",
                                            "--pane", "w1:p1").returncode, 0)
            self.assertEqual(fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                            "--adopter-pane", "w9:p2").returncode, 0)
            bound = fixture.ledger(work, "bind", "--session", "s1", "--message", "a1",
                                   "--herdr-session", "s", "--adopter-pane", "w9:p1",
                                   "--adopter-name", "patrol-s1", "--adopter-session", "/s1.jsonl",
                                   "--adopter-id", "pi-1")
            self.assertNotEqual(bound.returncode, 0, bound.stderr)

    def test_same_adopter_cannot_be_bound_to_two_targets(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            for target in ("s1", "s2"):
                self.assertEqual(fixture.ledger(work, "reserve", "--session", target, "--message", "a1",
                                                "--pane", "w1:p1").returncode, 0)
            common = ("--message", "a1", "--herdr-session", "h1", "--adopter-pane", "w9:p1",
                      "--adopter-name", "patrol-s1", "--adopter-session", "/sessions/adopter.jsonl",
                      "--adopter-id", "pi-1")
            self.assertEqual(fixture.ledger(work, "bind", "--session", "s1", *common).returncode, 0)
            self.assertNotEqual(fixture.ledger(work, "bind", "--session", "s2", *common).returncode, 0)

    def test_identity_without_a_pairing_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            work = fixture.case_dir(root, "case")
            refused = fixture.ledger(work, "open", "--session", "s1", "--pane", "w1:p1",
                                     "--adopter-pane", "w9:p1", "--adopter-session", "/s1.jsonl",
                                     "--adopter-id", "pi-1")
            self.assertNotEqual(refused.returncode, 0, refused.stderr)
            self.assertEqual(fixture.state(work)["open"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
