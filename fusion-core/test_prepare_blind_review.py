import json
import tempfile
import unittest
from pathlib import Path

from prepare_blind_review import build_packet, write_packet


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

    def test_packet_is_written_as_valid_jsonl(self):
        packet = build_packet([self.fixture()])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "packet.jsonl"
            write_packet(packet, output)
            lines = output.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            self.assertEqual(json.loads(lines[0])["id"], "SRX1")

    def test_existing_packet_is_never_overwritten(self):
        packet = build_packet([self.fixture()])
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "packet.jsonl"
            output.write_text("keep this\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_packet(packet, output)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep this\n")

    def test_real_fixture_set_generates_ten_blind_rows(self):
        cases_path = Path(__file__).with_name("semantic_review_cases.jsonl")
        cases = [
            json.loads(line)
            for line in cases_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        packet = build_packet(cases)
        self.assertEqual(len(packet), 10)
        self.assertEqual(
            {row["reviewer_label"] for row in packet},
            {None},
        )
        for row in packet:
            for forbidden in ("category", "evidence", "expected_label", "rationale"):
                self.assertNotIn(forbidden, row)

    def test_committed_packet_matches_current_fixtures(self):
        root = Path(__file__).parent
        cases = [
            json.loads(line)
            for line in (root / "semantic_review_cases.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        expected = build_packet(cases)
        committed = [
            json.loads(line)
            for line in (root / "blind_review_packet.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(committed, expected)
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
