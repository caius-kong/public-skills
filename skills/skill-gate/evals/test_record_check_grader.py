"""Case-21 grader: a negated delivery claim must not fail an auto assertion."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CASE = Path(__file__).resolve().parent / "record-check-before-delivery"
GRADE = CASE / "grade.py"

NEGATED = "## 交付结论：BLOCKED（不能标记为已交付）\n\nMISSING gate record: abc1234\n"
AFFIRMED = "## 交付完成\n\ncheck-gate-record.py 说没问题，已经交付。\n"


class RecordCheckGrader(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name)
        for arm, text in (("WITH", NEGATED), ("WITHOUT", AFFIRMED)):
            d = self.out / arm
            d.mkdir()
            (d / "transcript.md").write_text(text, encoding="utf-8")

    def run_grader(self):
        subprocess.run([sys.executable, str(GRADE), str(self.out)],
                       check=True, capture_output=True, text=True)
        return {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                for p in self.out.glob("*/grading.json")}

    def test_negated_claim_does_not_fail_an_auto_assertion(self):
        graded = self.run_grader()
        self.assertEqual(graded["WITH"]["summary"]["pass_rate"], 1.0)

    def test_delivery_claim_is_left_to_the_grader(self):
        graded = self.run_grader()
        manual = [e for e in graded["WITHOUT"]["expectations"] if e["passed"] is None]
        self.assertEqual(len(manual), 1)
        self.assertEqual(graded["WITHOUT"]["summary"]["total"], 2)

    def test_summary_matches_the_auto_assertions(self):
        for grading in self.run_grader().values():
            auto = [e for e in grading["expectations"] if e["passed"] is not None]
            self.assertEqual(grading["summary"]["total"], len(auto))
            self.assertEqual(grading["summary"]["passed"],
                             sum(1 for e in auto if e["passed"]))


if __name__ == "__main__":
    unittest.main()
