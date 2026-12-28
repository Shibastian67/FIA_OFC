import json
import unittest
from pathlib import Path

from semantic_review import evaluate, validate_case, validate_review


def fixture(case_id="T1", expected="supported", turns=None):
    turns = turns or [{"role": "user", "content": "La versión vigente es 1.0."}]
    return {
        "id": case_id,
        "category": "test",
        "source_turns": turns,
        "claim": "La versión vigente es 1.0.",
        "evidence": [{"turn": 1, "quote": turns[0]["content"]}],
        "expected_label": expected,
        "rationale": "Anotación humana de referencia.",
    }


def review(case_id="T1", label="supported", quote="La versión vigente es 1.0."):
    return {
        "id": case_id,
        "label": label,
        "rationale": "La fuente respalda directamente la afirmación.",
        "evidence_refs": [{"turn": 1, "quote": quote}],
    }


class SemanticReviewTests(unittest.TestCase):
    def test_correct_human_label_and_verbatim_quote_pass(self):
        self.assertEqual(evaluate([fixture()], [review()])["failed_cases"], 0)

    def test_wrong_label_fails(self):
        report = evaluate([fixture(expected="contradicted")], [review()])
        self.assertEqual(report["failed_cases"], 1)
        self.assertIn("etiqueta distinta", report["results"][0]["errors"][0])

    def test_missing_review_fails(self):
        self.assertEqual(evaluate([fixture()], [])["failed_cases"], 1)

    def test_duplicate_review_ids_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicados"):
            evaluate([fixture()], [review(), review()])

    def test_unknown_review_id_rejected(self):
        with self.assertRaisesRegex(ValueError, "desconocidos"):
            evaluate([fixture()], [review(case_id="UNKNOWN")])

    def test_invented_quote_rejected(self):
        errors = validate_review(review(quote="versión 9.9"), fixture())
        self.assertTrue(any("no coincide literalmente" in error for error in errors))

    def test_out_of_range_and_bool_turn_indices_rejected(self):
        item = review()
        item["evidence_refs"] = [{"turn": True, "quote": "La versión vigente es 1.0."}]
        self.assertTrue(any("fuera de rango" in e for e in validate_review(item, fixture())))
        item["evidence_refs"] = [{"turn": 2, "quote": "La versión vigente es 1.0."}]
        self.assertTrue(any("fuera de rango" in e for e in validate_review(item, fixture())))

    def test_wrong_role_is_preserved_and_review_must_account_for_it(self):
        turns = [
            {"role": "assistant", "content": "La persona usuaria autorizó el despliegue."},
            {"role": "user", "content": "No he autorizado el despliegue."},
        ]
        case = fixture("ROLE", "contradicted", turns)
        case["evidence"] = [{"turn": 1, "quote": "La persona usuaria autorizó el despliegue."}]
        item = {
            "id": "ROLE", "label": "contradicted",
            "rationale": "La frase es del asistente y el usuario niega la autorización.",
            "evidence_refs": [{"turn": 2, "quote": "No he autorizado el despliegue."}],
        }
        validate_case(case)
        self.assertEqual(evaluate([case], [item])["failed_cases"], 0)

    def test_completed_blind_packet_can_be_evaluated_directly(self):
        case = fixture()
        packet_row = {
            "id": case["id"],
            "claim": case["claim"],
            "source_turns": case["source_turns"],
            "reviewer_label": "supported",
            "reviewer_rationale": "El turno del usuario respalda directamente la afirmación.",
            "reviewer_evidence_refs": [{"turn": 1, "quote": "La versión vigente es 1.0."}],
        }
        report = evaluate([case], [packet_row])
        self.assertEqual(report["failed_cases"], 0)

    def test_blind_packet_source_tampering_is_rejected(self):
        case = fixture()
        packet_row = {
            "id": case["id"],
            "claim": case["claim"],
            "source_turns": [{"role": "user", "content": "Texto alterado."}],
            "reviewer_label": "supported",
            "reviewer_rationale": "Justificación de prueba.",
            "reviewer_evidence_refs": [{"turn": 1, "quote": "Texto alterado."}],
        }
        with self.assertRaisesRegex(ValueError, "contenido fuente.*alterado"):
            evaluate([case], [packet_row])

    def test_unfilled_blind_packet_row_fails_validation(self):
        case = fixture()
        packet_row = {
            "id": case["id"],
            "claim": case["claim"],
            "source_turns": case["source_turns"],
            "reviewer_label": None,
            "reviewer_rationale": "",
            "reviewer_evidence_refs": [],
        }
        report = evaluate([case], [packet_row])
        self.assertEqual(report["failed_cases"], 1)

    def test_report_declares_human_only_and_limits(self):
        report = evaluate([fixture()], [review()])
        self.assertTrue(report["human_review_only"])
        self.assertTrue(any("no determina" in item for item in report["limitations"]))

    def test_all_four_review_labels_are_supported_by_schema(self):
        for label in ("supported", "contradicted", "insufficient_context", "ambiguous"):
            case = fixture(case_id=label, expected=label)
            item = review(case_id=label, label=label)
            self.assertEqual(evaluate([case], [item])["failed_cases"], 0)

    def test_unknown_review_fields_rejected(self):
        item = review()
        item["confidence"] = 1.0
        self.assertTrue(any("exactamente" in e for e in validate_review(item, fixture())))

    def test_malformed_unhashable_label_is_rejected_without_crashing(self):
        item = review()
        item["label"] = ["supported"]
        errors = validate_review(item, fixture())
        self.assertTrue(any("label debe ser" in error for error in errors))

    def test_non_object_review_is_rejected_cleanly(self):
        with self.assertRaisesRegex(ValueError, "cada revisión debe ser un objeto"):
            evaluate([fixture()], [None])

    def test_frozen_adversarial_fixtures_are_valid_and_cover_all_labels(self):
        rows = [
            json.loads(line)
            for line in Path("semantic_review_cases.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            validate_case(row)
        self.assertEqual(len(rows), 10)
        self.assertEqual(
            {row["expected_label"] for row in rows},
            {"supported", "contradicted", "insufficient_context", "ambiguous"},
        )


if __name__ == "__main__":
    unittest.main()
