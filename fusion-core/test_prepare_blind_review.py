import unittest

from prepare_blind_review import build_packet


class BlindReviewPacketTests(unittest.TestCase):
    def fixture(self):
        return {
            "id": "SRX1",
            "category": "decision",
            "source_turns": [{"role": "user", "content": "No desplegar todavía."}],
            "claim": "La persona autorizó el despliegue.",
            "evidence": [{"turn": 1, "quote": "No desplegar todavía."}],
            "expected_label": "contradicted",
            "rationale": "La frase niega la autorización.",
        }

    def test_packet_excludes_all_answer_leaks(self):
        packet = build_packet([self.fixture()])
        row = packet[0]
        self.assertEqual(row["id"], "SRX1")
        self.assertIsNone(row["reviewer_label"])
        self.assertEqual(row["reviewer_rationale"], "")
        self.assertEqual(row["reviewer_evidence_refs"], [])
        for forbidden in ("category", "evidence", "expected_label", "rationale"):
            self.assertNotIn(forbidden, row)

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicado"):
            build_packet([self.fixture(), self.fixture()])

    def test_empty_claim_is_rejected(self):
        row = self.fixture()
        row["claim"] = " "
        with self.assertRaisesRegex(ValueError, "claim"):
            build_packet([row])

    def test_invalid_source_role_is_rejected(self):
        row = self.fixture()
        row["source_turns"][0]["role"] = "unknown"
        with self.assertRaisesRegex(ValueError, "rol inválido"):
            build_packet([row])


if __name__ == "__main__":
    unittest.main()
