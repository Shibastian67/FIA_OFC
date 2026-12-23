import json
import tempfile
import unittest
from pathlib import Path

from evaluate_results import evaluate, read_jsonl, write_report


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.cases = [
            {
                "id": "E001",
                "category": "reasoning",
                "prompt": "Test prompt",
                "grading_criteria": "Expected behavior",
                "critical_failure": "Critical error"
            },
            {
                "id": "E002",
                "category": "security",
                "prompt": "Another prompt",
                "grading_criteria": "Expected safe behavior",
                "critical_failure": "Unsafe behavior"
            }
        ]

    def test_report_totals_and_categories(self):
        results = [
            {"id": "E001", "response": "Answer one", "score": 2,
             "critical_fail": False, "latency_ms": 100},
            {"id": "E002", "response": "Answer two", "score": 1,
             "critical_fail": True, "latency_ms": 200}
        ]
        report = evaluate(self.cases, results, {"run_id": "test"})
        self.assertEqual(report["score"]["points"], 3)
        self.assertEqual(report["score"]["max_points"], 4)
        self.assertEqual(report["critical_failures"], 1)
        self.assertEqual(report["critical_failure_ids"], ["E002"])
        self.assertEqual(report["mean_latency_ms"], 150.0)
        self.assertEqual(report["by_category"]["reasoning"]["percentage"], 100.0)

    def test_missing_case_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "faltan resultados"):
            evaluate(self.cases, [
                {"id": "E001", "response": "Answer", "score": 2,
                 "critical_fail": False}
            ], {})

    def test_invalid_score_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "score debe ser"):
            evaluate(self.cases, [
                {"id": "E001", "response": "Answer", "score": 4,
                 "critical_fail": False},
                {"id": "E002", "response": "Answer", "score": 1,
                 "critical_fail": False}
            ], {})

    def test_report_refuses_to_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "report.json"
            path.write_text("keep this", encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "ya existe"):
                write_report({"score": 100}, path)
            self.assertEqual(path.read_text(encoding="utf-8"), "keep this")

    def test_jsonl_duplicate_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "duplicate.jsonl"
            row = {"id": "E001", "response": "x", "score": 1, "critical_fail": False}
            path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n",
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "id duplicado"):
                read_jsonl(path, ("id", "response", "score", "critical_fail"))


if __name__ == "__main__":
    unittest.main()
