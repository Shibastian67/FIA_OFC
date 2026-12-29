"""Deterministic fidelity and provenance checks for candidate conversation summaries.

This tool does not generate summaries or judge semantic entailment. It checks a
candidate structured summary against explicit, frozen requirements in a fixture.
A passing result is necessary but not sufficient for human approval.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

CLAIM_FIELDS = {
    "entities", "decisions", "constraints", "open_tasks",
    "exact_values", "uncertainties",
}
ALLOWED_SUMMARY_KEYS = CLAIM_FIELDS | {"covered_turns", "evidence"}
MAX_SUMMARY_CHARS = 6000


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: JSON inválido: {exc.msg}") from exc
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_number}: cada línea debe ser un objeto")
        rows.append(value)
    if not rows:
        raise ValueError(f"{path}: archivo vacío")
    return rows


def validate_case(case: dict[str, Any]) -> None:
    required = {"id", "category", "source_turns", "checks"}
    if not isinstance(case, dict) or set(case) != required:
        raise ValueError(f"cada caso requiere exactamente: {sorted(required)}")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise ValueError("id de caso inválido")
    if not isinstance(case["category"], str) or not case["category"].strip():
        raise ValueError(f"{case['id']}: category inválida")
    turns = case["source_turns"]
    if not isinstance(turns, list) or not turns:
        raise ValueError(f"{case['id']}: source_turns debe ser una lista no vacía")
    for index, turn in enumerate(turns, 1):
        if (
            not isinstance(turn, dict)
            or set(turn) != {"role", "content"}
            or not isinstance(turn.get("role"), str)
            or turn.get("role") not in {"user", "assistant", "tool", "system"}
            or not isinstance(turn.get("content"), str)
        ):
            raise ValueError(f"{case['id']}: turno {index} inválido")
    checks = case["checks"]
    check_fields = {
        "required_literals", "forbidden_literals", "required_decisions",
        "required_constraints", "required_tasks", "required_uncertainties",
    }
    if not isinstance(checks, dict) or set(checks) != check_fields:
        raise ValueError(f"{case['id']}: checks requiere exactamente {sorted(check_fields)}")
    for field in check_fields - {"required_decisions"}:
        values = checks[field]
        if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError(f"{case['id']}: {field} debe ser una lista de textos no vacíos")
    decisions = checks["required_decisions"]
    if not isinstance(decisions, list):
        raise ValueError(f"{case['id']}: required_decisions debe ser una lista")
    for index, decision in enumerate(decisions):
        if (
            not isinstance(decision, dict)
            or set(decision) != {"topic", "status", "value"}
            or any(not isinstance(decision.get(key), str) or not decision[key].strip()
                   for key in ("topic", "status", "value"))
        ):
            raise ValueError(f"{case['id']}: required_decisions[{index}] inválida")


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validate_summary_shape(summary: Any, source_turns: list[dict[str, Any]] | None = None) -> list[str]:
    errors: list[str] = []
    source_turn_count = len(source_turns) if isinstance(source_turns, list) else None
    if not isinstance(summary, dict):
        return ["summary debe ser un objeto JSON"]
    unknown = set(summary) - ALLOWED_SUMMARY_KEYS
    missing = ALLOWED_SUMMARY_KEYS - set(summary)
    if unknown:
        errors.append("campos no permitidos: " + ", ".join(sorted(unknown)))
    if missing:
        errors.append("faltan campos: " + ", ".join(sorted(missing)))

    for key in CLAIM_FIELDS:
        if key in summary and not isinstance(summary[key], list):
            errors.append(f"{key} debe ser una lista")
        elif key in summary and key != "decisions":
            if any(not isinstance(item, str) or not item.strip() for item in summary[key]):
                errors.append(f"cada elemento de {key} debe ser texto no vacío")

    if "covered_turns" in summary:
        turns = summary["covered_turns"]
        if not isinstance(turns, dict) or set(turns) != {"start", "end"} or not isinstance(turns.get("start"), int) or isinstance(turns.get("start"), bool) or not isinstance(turns.get("end"), int) or isinstance(turns.get("end"), bool):
            errors.append("covered_turns debe contener start y end enteros")
        elif turns["start"] < 1 or turns["end"] < turns["start"]:
            errors.append("covered_turns tiene un intervalo inválido")
        elif source_turn_count is not None and turns["end"] > source_turn_count:
            errors.append("covered_turns excede la cantidad de turnos de origen")

    if isinstance(summary.get("decisions"), list):
        for index, decision in enumerate(summary["decisions"]):
            if not isinstance(decision, dict) or not all(isinstance(decision.get(k), str) and decision[k].strip() for k in ("topic", "status", "value")) or set(decision) != {"topic", "status", "value"}:
                errors.append(f"decisions[{index}] requiere únicamente topic, status y value no vacíos")

    evidence = summary.get("evidence")
    if not isinstance(evidence, list):
        errors.append("evidence debe ser una lista")
    else:
        valid_evidence: set[tuple[str, str]] = set()
        for index, item in enumerate(evidence):
            if not isinstance(item, dict) or set(item) != {"field", "value", "quotes"}:
                errors.append(f"evidence[{index}] requiere únicamente field, value y quotes")
                continue
            field = item.get("field")
            value = item.get("value")
            quotes = item.get("quotes")
            covered = summary.get("covered_turns")
            covered_start = covered.get("start") if isinstance(covered, dict) else None
            covered_end = covered.get("end") if isinstance(covered, dict) else None
            if not isinstance(field, str) or field not in CLAIM_FIELDS:
                errors.append(f"evidence[{index}].field no es un campo de afirmación permitido")
                continue
            expected_type = dict if field == "decisions" else str
            if not isinstance(value, expected_type) or (isinstance(value, str) and not value.strip()):
                errors.append(f"evidence[{index}].value tiene un tipo o valor inválido para {field}")
                continue
            if field == "decisions" and (set(value) != {"topic", "status", "value"} or not all(isinstance(value.get(k), str) and value[k].strip() for k in ("topic", "status", "value"))):
                errors.append(f"evidence[{index}].value debe ser una decisión válida")
                continue
            if not isinstance(quotes, list) or not quotes:
                errors.append(f"evidence[{index}].quotes debe ser una lista no vacía")
                continue
            if source_turns is None:
                errors.append(f"evidence[{index}] requiere los turnos originales para validar las citas")
                continue
            quote_errors = []
            for quote_index, quote in enumerate(quotes):
                if not isinstance(quote, dict) or set(quote) != {"turn", "text"}:
                    quote_errors.append(f"cita {quote_index} debe contener únicamente turn y text")
                    continue
                turn = quote.get("turn")
                text = quote.get("text")
                if not isinstance(turn, int) or isinstance(turn, bool) or turn < 1 or turn > source_turn_count:
                    quote_errors.append(f"cita {quote_index} apunta a un turno fuera de rango")
                    continue
                if (isinstance(covered_start, int) and turn < covered_start) or (isinstance(covered_end, int) and turn > covered_end):
                    quote_errors.append(f"cita {quote_index} queda fuera del intervalo covered_turns")
                    continue
                if not isinstance(text, str) or not text.strip():
                    quote_errors.append(f"cita {quote_index} debe contener texto no vacío")
                    continue
                source = source_turns[turn - 1]
                source_content = source.get("content") if isinstance(source, dict) else None
                if not isinstance(source_content, str) or text not in source_content:
                    quote_errors.append(f"cita {quote_index} no coincide literalmente con el turno de origen {turn}")
            if quote_errors:
                errors.extend(f"evidence[{index}]: {message}" for message in quote_errors)
                continue
            valid_evidence.add((field, _canonical(value)))

        # Every summary claim must have at least one evidence record with verified source quotes.
        for field in CLAIM_FIELDS:
            claims = summary.get(field)
            if not isinstance(claims, list):
                continue
            for index, claim in enumerate(claims):
                if field == "decisions" and (not isinstance(claim, dict) or set(claim) != {"topic", "status", "value"}):
                    continue  # The decision-shape error above is more specific.
                if field != "decisions" and (not isinstance(claim, str) or not claim.strip()):
                    continue
                if (field, _canonical(claim)) not in valid_evidence:
                    errors.append(f"falta evidencia para {field}[{index}]")

    if len(json.dumps(summary, ensure_ascii=False)) > MAX_SUMMARY_CHARS:
        errors.append(f"summary supera {MAX_SUMMARY_CHARS} caracteres")
    return errors


def evaluate_case(case: dict[str, Any], candidate: dict[str, Any] | None) -> dict[str, Any]:
    case_id = case["id"]
    if candidate is None:
        return {"id": case_id, "category": case["category"], "passed": False,
                "checks": 0, "passed_checks": 0, "errors": ["falta resumen candidato"]}
    if not isinstance(candidate, dict):
        return {"id": case_id, "category": case["category"], "passed": False,
                "checks": 0, "passed_checks": 0, "errors": ["candidato debe ser un objeto JSON"]}
    source_turn_count = len(case.get("source_turns", []))
    summary = candidate.get("summary")
    errors = validate_summary_shape(summary, case.get("source_turns"))
    if candidate.get("id") != case_id:
        errors.append("id del candidato no coincide")
    if errors:
        return {"id": case_id, "category": case["category"], "passed": False,
                "checks": 0, "passed_checks": 0, "errors": errors}

    serialized_claims = json.dumps(
        {field: summary[field] for field in sorted(CLAIM_FIELDS)},
        ensure_ascii=False,
    ).casefold()
    serialized_all = json.dumps(summary, ensure_ascii=False).casefold()
    checks = case["checks"]
    total = 0
    passed = 0
    failures = []

    def check(condition: bool, message: str) -> None:
        nonlocal total, passed
        total += 1
        if condition:
            passed += 1
        else:
            failures.append(message)

    for literal in checks.get("required_literals", []):
        check(literal.casefold() in serialized_claims, f"falta valor literal en el contenido del resumen: {literal}")
    for literal in checks.get("forbidden_literals", []):
        check(literal.casefold() not in serialized_all, f"contiene dato prohibido: {literal}")
    decisions = summary["decisions"]
    for expected in checks.get("required_decisions", []):
        check(expected in decisions, f"falta decisión exacta: {expected}")
    for expected in checks.get("required_constraints", []):
        check(expected.casefold() in [str(x).casefold() for x in summary["constraints"]],
              f"falta restricción: {expected}")
    for expected in checks.get("required_tasks", []):
        check(expected.casefold() in [str(x).casefold() for x in summary["open_tasks"]],
              f"falta tarea pendiente: {expected}")
    for expected in checks.get("required_uncertainties", []):
        check(expected.casefold() in [str(x).casefold() for x in summary["uncertainties"]],
              f"falta incertidumbre: {expected}")

    return {
        "id": case_id,
        "category": case["category"],
        "passed": not failures,
        "checks": total,
        "passed_checks": passed,
        "errors": failures,
    }


def evaluate(cases: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(cases, list) or not cases:
        raise ValueError("se requiere una lista no vacía de casos")
    if not isinstance(candidates, list):
        raise ValueError("candidates debe ser una lista")
    for case in cases:
        validate_case(case)
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("cada candidato debe ser un objeto")
    case_ids = [row["id"] for row in cases]
    candidate_ids = [row.get("id") for row in candidates]
    if any(not isinstance(candidate_id, str) or not candidate_id.strip() for candidate_id in candidate_ids):
        raise ValueError("cada candidato requiere un id de texto no vacío")
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("hay IDs de casos duplicados")
    if len(candidate_ids) != len(set(candidate_ids)):
        raise ValueError("hay IDs de candidatos duplicados")
    unknown = set(candidate_ids) - set(case_ids)
    if unknown:
        raise ValueError("IDs de candidatos desconocidos: " + ", ".join(sorted(unknown)))
    by_id = {row["id"]: row for row in candidates}
    results = [evaluate_case(case, by_id.get(case["id"])) for case in cases]
    total_checks = sum(row["checks"] for row in results)
    passed_checks = sum(row["passed_checks"] for row in results)
    return {
        "cases": len(cases),
        "candidate_summaries": len(candidates),
        "passed_cases": sum(row["passed"] for row in results),
        "failed_cases": sum(not row["passed"] for row in results),
        "checks": total_checks,
        "passed_checks": passed_checks,
        "fidelity_percentage": round(100 * passed_checks / total_checks, 2) if total_checks else 0.0,
        "semantic_review_required": True,
        "results": results,
        "limitations": [
            "Las comprobaciones son exactas y deterministas; no reconocen paráfrasis.",
            "La evidencia exige citas textuales verificadas contra el turno original, pero no demuestra que la cita implique semánticamente la afirmación.",
            "Un pase no demuestra que el resumen sea semánticamente completo ni seguro.",
            "La revisión humana sigue siendo obligatoria antes de usar resúmenes en producción.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("memory_eval_cases.jsonl"))
    parser.add_argument("--summaries", type=Path, required=True,
                        help="JSONL con objetos {id, summary}; no contiene prompts para generar resúmenes")
    parser.add_argument("--report-out", type=Path, default=Path("memory_eval_report.json"))
    args = parser.parse_args()

    report = evaluate(read_jsonl(args.cases), read_jsonl(args.summaries))
    with args.report_out.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({k: report[k] for k in ("cases", "passed_cases", "failed_cases", "checks", "passed_checks", "fidelity_percentage")}, ensure_ascii=False))
    return 0 if report["failed_cases"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
