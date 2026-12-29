import json
import unittest
from pathlib import Path


class BlindSemanticReviewV3Tests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.rows = [
            json.loads(line)
            for line in (root / "blind_review_packet_v3.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_packet_has_ten_unique_v3_cases(self):
        self.assertEqual(len(self.rows), 10)
        ids = [row["id"] for row in self.rows]
        self.assertEqual(ids, [f"V3-{i:02d}" for i in range(1, 11)])
        self.assertEqual(len(ids), len(set(ids)))

    def test_packet_contains_no_reference_label_or_author_rationale(self):
        forbidden = {"category", "evidence", "expected_label", "rationale"}
        required = {"id", "claim", "source_turns", "reviewer_label", "reviewer_rationale", "reviewer_evidence_refs"}
        for row in self.rows:
            self.assertEqual(set(row), required)
            self.assertTrue(forbidden.isdisjoint(row))
            self.assertIsNone(row["reviewer_label"])
            self.assertEqual(row["reviewer_rationale"], "")
            self.assertEqual(row["reviewer_evidence_refs"], [])

    def test_source_turns_have_valid_roles_and_nonempty_content(self):
        for row in self.rows:
            self.assertIsInstance(row["claim"], str)
            self.assertTrue(row["claim"].strip())
            self.assertIsInstance(row["source_turns"], list)
            self.assertTrue(row["source_turns"])
            for turn in row["source_turns"]:
                self.assertEqual(set(turn), {"role", "content"})
                self.assertIn(turn["role"], {"user", "assistant", "tool", "system"})
                self.assertIsInstance(turn["content"], str)

    def test_packet_retains_all_role_attribution(self):
        roles = {turn["role"] for row in self.rows for turn in row["source_turns"]}
        self.assertTrue({"user", "assistant", "tool"}.issubset(roles))


if __name__ == "__main__":
    unittest.main()
