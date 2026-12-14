"""Deterministic regressions for the eval runner.

Both cases reproduce a defect seen on 2026-12-09: one arm hit the 900s alarm,
produced an empty transcript, and `run-evals.sh` exited 3, throwing away the
arms that had not run yet. `grade.py` then crashed on the half-built run
directory instead of reporting the gap.
"""
import json
import os
import pathlib
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
RUNNER = HERE / "run-evals.sh"
GRADER = HERE / "grade.py"


def git(repo: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


class GradeSkipsUnfinishedRun(unittest.TestCase):
    def test_a_run_without_a_repo_is_skipped_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)

            good = base / "eval-1-ticket-split" / "WITH" / "run-1"
            (good / "repo").mkdir(parents=True)
            git(good / "repo", "init", "-q")
            (good / "transcript.md").write_text("wrote a spec and tickets\n", encoding="utf-8")

            dead = base / "eval-1-ticket-split" / "WITHOUT" / "run-2"
            dead.mkdir(parents=True)
            (dead / "transcript.md").write_text("", encoding="utf-8")

            result = subprocess.run(
                ["python3", str(GRADER), str(base)],
                capture_output=True, text=True, timeout=120,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("no repo", result.stderr)
            self.assertFalse((dead / "grading.json").exists())
            self.assertTrue((good / "grading.json").exists())


class RunnerSurvivesADeadRun(unittest.TestCase):
    def test_an_empty_transcript_does_not_stop_the_wave(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = pathlib.Path(tmp)
            fake_bin = tmp_path / "bin"
            fake_bin.mkdir()
            fake_pi = fake_bin / "pi"
            fake_pi.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_pi.chmod(0o755)

            env = dict(os.environ)
            env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
            env["EVAL_WS_ROOT"] = str(tmp_path / "ws")
            env["EVAL_RUNS"] = "1"
            env["EVAL_ITERATION"] = "regression"

            result = subprocess.run(
                ["bash", str(RUNNER), "ticket-split"],
                capture_output=True, text=True, timeout=300, env=env,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("FAILED (no transcript", result.stderr)
            runs = sorted((tmp_path / "ws" / "regression" / "eval-1-ticket-split").glob("*/run-*"))
            self.assertEqual([p.parent.name for p in runs], ["NO_SKILL", "WITH", "WITHOUT"])


if __name__ == "__main__":
    unittest.main()
