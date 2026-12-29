import json
import unittest
from pathlib import Path

from prepare_blind_review import build_packet
from semantic_review import validate_case


class FreshSemanticReviewV2Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).parent
        self.cases = [
            json.loads(line)
            for line in (self.root / "semantic_review_cases_v2.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.packet = [
            json.loads(line)
            for line in (self.root / "blind_review_packet_v2.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_v2_cases_have_valid_schema_unique_ids_and_four_labels(self):
        self.assertEqual(len(self.cases), 10)
        ids = [case["id"] for case in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {f"SR{i:02d}" for i in range(11, 21)})
        for case in self.cases:
            validate_case(case)
        self.assertEqual(
            {case["expected_label"] for case in self.cases},
            {"supported", "contradicted", "insufficient_context", "ambiguous"},
        )

    def test_v2_cases_are_new_and_do_not_reuse_legacy_ids(self):
        legacy_ids = {f"SR{i:02d}" for i in range(1, 11)}
        self.assertTrue(legacy_ids.isdisjoint({case["id"] for case in self.cases}))

    def test_v2_blind_packet_matches_fresh_cases_without_answer_leaks(self):
        self.assertEqual(self.packet, build_packet(self.cases))
        self.assertEqual(len(self.packet), 10)
        for row in self.packet:
            self.assertIsNone(row["reviewer_label"])
            self.assertEqual(row["reviewer_rationale"], "")
            self.assertEqual(row["reviewer_evidence_refs"], [])
            for forbidden in ("category", "evidence", "expected_label", "rationale"):
                self.assertNotIn(forbidden, row)

    def test_v2_blind_packet_preserves_source_roles_and_full_turns(self):
        by_id = {case["id"]: case for case in self.cases}
        for row in self.packet:
            self.assertEqual(row["claim"], by_id[row["id"]]["claim"])
            self.assertEqual(row["source_turns"], by_id[row["id"]]["source_turns"])


if __name__ == "__main__":
    unittest.main()
