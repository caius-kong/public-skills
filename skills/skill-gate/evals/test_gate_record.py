"""Gate-record trailer enforcement; real Git, temporary fixtures only."""
import subprocess
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parents[1]
SCRIPT = GATE / "scripts" / "check-gate-record.py"

RECORD = (
    "Gate-record: target=skills/foo/SKILL.md; baseline=abc1234; "
    "arms=WITHOUT+WITH model=test runs=1; verdict=ACCEPT"
)


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


class GateRecord(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "gate@example.invalid")
        git(self.root, "config", "user.name", "gate")

    def commit(self, rel, text, message):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(self.root, "add", rel)
        git(self.root, "commit", "-q", "-m", message)
        return git(self.root, "rev-parse", "HEAD").stdout.strip()

    def check(self, sha):
        return subprocess.run(
            ["python3", str(SCRIPT), "--root", str(self.root), sha],
            capture_output=True, text=True,
        )

    def test_skill_change_without_record_fails(self):
        sha = self.commit("skills/foo/SKILL.md", "x", "tighten description")
        result = self.check(sha)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("MISSING gate record", result.stderr)
        self.assertIn("skills/foo/SKILL.md", result.stderr)

    def test_skill_change_with_record_passes(self):
        sha = self.commit("skills/foo/SKILL.md", "x", f"tighten description\n\n{RECORD}")
        self.assertEqual(self.check(sha).returncode, 0)

    def test_non_instruction_path_is_ignored(self):
        sha = self.commit("src/app.py", "x", "add feature")
        self.assertEqual(self.check(sha).returncode, 0)

    def test_iterate_verdict_fails(self):
        message = RECORD.replace("verdict=ACCEPT", "verdict=ITERATE")
        sha = self.commit("agent/prompts/foo.md", "x", f"edit\n\n{message}")
        self.assertEqual(self.check(sha).returncode, 1)

    def test_reference_with_record_passes(self):
        sha = self.commit("skills/foo/references/bar.md", "x", f"edit\n\n{RECORD}")
        self.assertEqual(self.check(sha).returncode, 0)

    def test_eval_fixture_is_ignored(self):
        sha = self.commit("skills/skill-gate/evals/demo/fixture/skills/foo/SKILL.md", "x", "add fixture")
        self.assertEqual(self.check(sha).returncode, 0)

    def test_record_missing_target_fails(self):
        message = "Gate-record: baseline=abc1234; arms=WITH; verdict=ACCEPT"
        sha = self.commit("AGENTS.md", "x", f"edit\n\n{message}")
        self.assertEqual(self.check(sha).returncode, 1)


if __name__ == "__main__":
    unittest.main()
