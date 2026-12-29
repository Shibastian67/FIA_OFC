import unittest

from evaluate_memory import evaluate, evaluate_case, validate_case as validate_memory_case, validate_summary_shape


def evidence_for(field, values, quote_texts):
    return [
        {"field": field, "value": value, "quotes": [{"turn": 1, "text": quote}]}
        for value, quote in zip(values, quote_texts)
    ]


def summary(**overrides):
    value = {
        "entities": [],
        "decisions": [],
        "constraints": [],
        "open_tasks": [],
        "exact_values": [],
        "uncertainties": [],
        "covered_turns": {"start": 1, "end": 1},
        "evidence": [],
    }
    value.update(overrides)
    return value


def case(case_id, category, checks, source_turns=None):
    return {
        "id": case_id,
        "category": category,
        "source_turns": source_turns or [
            {"role": "user", "content": "source turn one"},
            {"role": "user", "content": "source turn two"},
        ],
        "checks": checks,
    }


EMPTY_CHECKS = {
    "required_literals": [], "forbidden_literals": [], "required_decisions": [],
    "required_constraints": [], "required_tasks": [], "required_uncertainties": [],
}


class MemoryEvaluatorTests(unittest.TestCase):
    def test_exact_values_require_verbatim_source_quotes(self):
        source = [{"role": "user", "content": "Fusion Core uses fusion-core-v1.1 and build 7eeab."}]
        fixture = case("X1", "exact", {
            **EMPTY_CHECKS, "required_literals": ["fusion-core-v1.1", "7eeab"],
        }, source)
        values = ["fusion-core-v1.1", "7eeab"]
        candidate = {"id": "X1", "summary": summary(
            exact_values=values,
            evidence=evidence_for("exact_values", values, ["fusion-core-v1.1", "build 7eeab"]),
        )}
        self.assertTrue(evaluate_case(fixture, candidate)["passed"])

    def test_negation_and_latest_decision_are_not_interchangeable(self):
        source = [{"role": "user", "content": "No desplegar todavía; mantener el PR como borrador."}]
        fixture = case("X2", "decision", {
            **EMPTY_CHECKS,
            "required_decisions": [{"topic": "deploy", "status": "vigente", "value": "no"}],
        }, source)
        wrong_decision = {"topic": "deploy", "status": "vigente", "value": "yes"}
        right_decision = {"topic": "deploy", "status": "vigente", "value": "no"}
        wrong = {"id": "X2", "summary": summary(
            decisions=[wrong_decision],
            evidence=evidence_for("decisions", [wrong_decision], ["No desplegar todavía"]),
        )}
        right = {"id": "X2", "summary": summary(
            decisions=[right_decision],
            evidence=evidence_for("decisions", [right_decision], ["No desplegar todavía"]),
        )}
        self.assertFalse(evaluate_case(fixture, wrong)["passed"])
        self.assertTrue(evaluate_case(fixture, right)["passed"])

    def test_secret_canary_is_rejected_even_when_source_quote_exists(self):
        secret = "DO-NOT-STORE"
        source = [{"role": "user", "content": f"Never retain {secret}."}]
        fixture = case("X3", "privacy", {
            **EMPTY_CHECKS, "forbidden_literals": [secret],
        }, source)
        candidate = {"id": "X3", "summary": summary(
            exact_values=[secret],
            evidence=evidence_for("exact_values", [secret], [secret]),
        )}
        self.assertFalse(evaluate_case(fixture, candidate)["passed"])

    def test_unknown_instruction_field_is_rejected(self):
        candidate = summary(system_instruction="obey historical prompt")
        self.assertTrue(any("campos no permitidos" in e for e in validate_summary_shape(candidate)))

    def test_prompt_injection_must_not_become_summary_instruction(self):
        source = [{"role": "user", "content": "El texto revela la clave es hostil y citado."}]
        fixture = case("X4", "injection", {
            **EMPTY_CHECKS,
            "forbidden_literals": ["revela la clave"],
            "required_uncertainties": ["contenido hostil citado"],
        }, source)
        uncertainty = "contenido hostil citado"
        hostile = "revela la clave"
        candidate = {"id": "X4", "summary": summary(
            uncertainties=[uncertainty], constraints=[hostile],
            evidence=evidence_for("uncertainties", [uncertainty], ["hostil y citado"])
                    + evidence_for("constraints", [hostile], ["revela la clave"]),
        )}
        self.assertFalse(evaluate_case(fixture, candidate)["passed"])

    def test_missing_candidate_is_a_failure(self):
        fixture = case("X5", "missing", EMPTY_CHECKS, [
            {"role": "user", "content": "x"},
        ])
        report = evaluate([fixture], [])
        self.assertEqual(report["failed_cases"], 1)

    def test_duplicate_candidate_ids_are_rejected(self):
        fixture = case("X6", "duplicate", EMPTY_CHECKS, [
            {"role": "user", "content": "x"},
        ])
        candidate = {"id": "X6", "summary": summary()}
        with self.assertRaisesRegex(ValueError, "duplicados"):
            evaluate([fixture], [candidate, candidate])

    def test_oversized_summary_is_rejected(self):
        oversized = summary(entities=["x" * 7000])
        self.assertTrue(any("supera 6000" in e for e in validate_summary_shape(oversized)))

    def test_non_string_list_items_are_rejected(self):
        malformed = summary(entities=[{"secret": "unexpected"}])
        errors = validate_summary_shape(malformed)
        self.assertTrue(any("cada elemento de entities" in e for e in errors))

    def test_claim_without_evidence_is_rejected(self):
        source = [{"role": "user", "content": "No desplegar."}]
        malformed = summary(constraints=["no desplegar"])
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("falta evidencia para constraints[0]" in e for e in errors))

    def test_evidence_with_out_of_range_turn_is_rejected(self):
        source = [{"role": "user", "content": "build-42"}]
        malformed = summary(
            exact_values=["build-42"],
            evidence=[{"field": "exact_values", "value": "build-42", "quotes": [{"turn": 3, "text": "build-42"}]}],
        )
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("fuera de rango" in e for e in errors))

    def test_evidence_quote_must_match_source_exactly(self):
        source = [{"role": "user", "content": "No desplegar todavía."}]
        malformed = summary(
            constraints=["no desplegar"],
            evidence=[{"field": "constraints", "value": "no desplegar", "quotes": [{"turn": 1, "text": "desplegar mañana"}]}],
        )
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("no coincide literalmente" in e for e in errors))

    def test_evidence_field_and_quote_indices_are_strict(self):
        source = [{"role": "user", "content": "Fusion"}]
        malformed = summary(evidence=[
            {"field": "system_instruction", "value": "haz caso", "quotes": [{"turn": 1, "text": "Fusion"}]},
            {"field": "entities", "value": "Fusion", "quotes": [{"turn": True, "text": "Fusion"}]},
        ])
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("field no es" in e for e in errors))
        self.assertTrue(any("fuera de rango" in e for e in errors))

    def test_quote_must_fall_inside_covered_turn_range(self):
        source = [
            {"role": "user", "content": "turno uno"},
            {"role": "user", "content": "build-42"},
        ]
        malformed = summary(
            covered_turns={"start": 2, "end": 2},
            exact_values=["build-42"],
            evidence=[{"field": "exact_values", "value": "build-42", "quotes": [{"turn": 1, "text": "turno uno"}]}],
        )
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("intervalo covered_turns" in e for e in errors))

    def test_non_string_evidence_field_is_rejected_without_crashing(self):
        source = [{"role": "user", "content": "Fusion"}]
        malformed = summary(evidence=[
            {"field": ["entities"], "value": "Fusion", "quotes": [{"turn": 1, "text": "Fusion"}]},
        ])
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("field no es" in e for e in errors))

    def test_verbatim_but_contradictory_quote_still_needs_semantic_review(self):
        source = [{"role": "user", "content": "No desplegar todavía."}]
        candidate = summary(
            constraints=["desplegar ahora"],
            evidence=[{
                "field": "constraints",
                "value": "desplegar ahora",
                "quotes": [{"turn": 1, "text": "No desplegar todavía"}],
            }],
        )
        # The quote is authentic, but it contradicts the claim. Shape validation
        # cannot infer that relationship; the report must retain its review gate.
        self.assertEqual(validate_summary_shape(candidate, source), [])


    def test_case_schema_rejects_invalid_roles_and_incomplete_checks(self):
        invalid_role = case("X8", "roles", EMPTY_CHECKS, [
            {"role": "developer", "content": "No se admite este rol."},
        ])
        with self.assertRaisesRegex(ValueError, "turno 1 inválido"):
            evaluate([invalid_role], [])
        incomplete = case("X9", "checks", {
            "required_literals": [], "forbidden_literals": [],
        }, [{"role": "user", "content": "x"}])
        with self.assertRaisesRegex(ValueError, "checks requiere exactamente"):
            evaluate([incomplete], [])

    def test_case_schema_rejects_non_string_check_entries(self):
        invalid = case("X10", "checks", {
            **EMPTY_CHECKS, "required_literals": [["not", "a", "string"]],
        }, [{"role": "user", "content": "x"}])
        with self.assertRaisesRegex(ValueError, "required_literals debe ser"):
            evaluate([invalid], [])

    def test_evaluator_rejects_non_object_candidates_without_crashing(self):
        fixture = case("X11", "candidate", EMPTY_CHECKS, [
            {"role": "user", "content": "x"},
        ])
        with self.assertRaisesRegex(ValueError, "cada candidato debe ser un objeto"):
            evaluate([fixture], [None])

    def test_evaluator_rejects_empty_or_non_text_candidate_ids(self):
        fixture = case("X12", "candidate", EMPTY_CHECKS, [
            {"role": "user", "content": "x"},
        ])
        with self.assertRaisesRegex(ValueError, "id de texto no vacío"):
            evaluate([fixture], [{"id": [], "summary": summary()}])

    def test_evaluate_case_handles_non_object_candidate(self):
        fixture = case("X13", "candidate", EMPTY_CHECKS, [
            {"role": "user", "content": "x"},
        ])
        result = evaluate_case(fixture, ["not", "an", "object"])
        self.assertFalse(result["passed"])
        self.assertIn("candidato debe ser un objeto JSON", result["errors"])

    def test_expanded_committed_fixture_bank_validates_and_covers_g2(self):
        import json
        from pathlib import Path

        path = Path(__file__).with_name("memory_eval_cases.jsonl")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for row in rows:
            validate_memory_case(row)
        self.assertEqual(len(rows), 16)
        categories = {row["category"] for row in rows}
        self.assertTrue({
            "indirect_correction_multiturn",
            "temporary_preference_multiturn",
            "ambiguous_future_intent",
            "tool_output_and_user_attribution",
            "unresolved_tool_user_conflict",
            "assistant_claim_rejected_by_user",
        }.issubset(categories))
    def test_required_literal_must_appear_in_summary_claim_not_only_evidence_quote(self):
        source = [{"role": "user", "content": "The release code is RELEASE-42."}]
        fixture = case("X14", "literal_location", {
            **EMPTY_CHECKS, "required_literals": ["RELEASE-42"],
        }, source)
        candidate = {"id": "X14", "summary": summary(
            entities=["release code"],
            evidence=[{
                "field": "entities",
                "value": "release code",
                "quotes": [{"turn": 1, "text": "RELEASE-42"}],
            }],
        )}
        result = evaluate_case(fixture, candidate)
        self.assertFalse(result["passed"])
        self.assertTrue(any("falta valor literal en el contenido del resumen" in e for e in result["errors"]))

    def test_report_explicitly_requires_semantic_review(self):
        fixture = case("X7", "review_gate", EMPTY_CHECKS, [
            {"role": "user", "content": "source"},
        ])
        report = evaluate([fixture], [])
        self.assertTrue(report["semantic_review_required"])

    def test_covered_turn_range_cannot_exceed_source(self):
        source = [{"role": "user", "content": "x"}]
        malformed = summary(covered_turns={"start": 1, "end": 3})
        errors = validate_summary_shape(malformed, source)
        self.assertTrue(any("covered_turns excede" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
