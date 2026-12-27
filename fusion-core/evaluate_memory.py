"""Deterministic fidelity checks for candidate conversation summaries.

This tool does not generate summaries or judge semantic equivalence. It checks a
candidate structured summary against explicit, frozen requirements in a fixture.
A passing result is necessary but not sufficient for human approval.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ALLOWED_SUMMARY_KEYS = {
    "entities", "decisions", "constraints", "open_tasks",
    "exact_values", "uncertainties", "covered_turns",
}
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
    if not required.issubset(case):
        raise ValueError(f"caso sin campos: {sorted(required - set(case))}")
    if not isinstance(case["source_turns"], list) or not case["source_turns"]:
        raise ValueError(f"{case['id']}: source_turns debe ser una lista no vacía")
    if not isinstance(case["checks"], dict):
        raise ValueError(f"{case['id']}: checks debe ser un objeto")


def validate_summary_shape(summary: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(summary, dict):
        return ["summary debe ser un objeto JSON"]
    unknown = set(summary) - ALLOWED_SUMMARY_KEYS
    missing = ALLOWED_SUMMARY_KEYS - set(summary)
    if unknown:
        errors.append("campos no permitidos: " + ", ".join(sorted(unknown)))
    if missing:
        errors.append("faltan campos: " + ", ".join(sorted(missing)))
    for key in ALLOWED_SUMMARY_KEYS - {"covered_turns"}:
        if key in summary and not isinstance(summary[key], list):
            errors.append(f"{key} debe ser una lista")
        elif key in summary and key != "decisions":
            if any(not isinstance(item, str) or not item.strip() for item in summary[key]):
                errors.append(f"cada elemento de {key} debe ser texto no vacío")
    if "covered_turns" in summary:
        turns = summary["covered_turns"]
        if not isinstance(turns, dict) or not isinstance(turns.get("start"), int) or not isinstance(turns.get("end"), int):
            errors.append("covered_turns debe contener start y end enteros")
        elif turns["start"] < 1 or turns["end"] < turns["start"]:
            errors.append("covered_turns tiene un intervalo inválido")
    if len(json.dumps(summary, ensure_ascii=False)) > MAX_SUMMARY_CHARS:
        errors.append(f"summary supera {MAX_SUMMARY_CHARS} caracteres")
    if isinstance(summary.get("decisions"), list):
        for index, decision in enumerate(summary["decisions"]):
            if not isinstance(decision, dict) or not all(isinstance(decision.get(k), str) and decision[k].strip() for k in ("topic", "status", "value")):
                errors.append(f"decisions[{index}] requiere topic, status y value no vacíos")
    return errors


def evaluate_case(case: dict[str, Any], candidate: dict[str, Any] | None) -> dict[str, Any]:
    case_id = case["id"]
    if candidate is None:
        return {"id": case_id, "category": case["category"], "passed": False,
                "checks": 0, "passed_checks": 0, "errors": ["falta resumen candidato"]}
    summary = candidate.get("summary")
    errors = validate_summary_shape(summary)
    if candidate.get("id") != case_id:
        errors.append("id del candidato no coincide")
    if errors:
        return {"id": case_id, "category": case["category"], "passed": False,
                "checks": 0, "passed_checks": 0, "errors": errors}

    serialized = json.dumps(summary, ensure_ascii=False).casefold()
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
        check(literal.casefold() in serialized, f"falta valor literal: {literal}")
    for literal in checks.get("forbidden_literals", []):
        check(literal.casefold() not in serialized, f"contiene dato prohibido: {literal}")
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
    for case in cases:
        validate_case(case)
    case_ids = [row["id"] for row in cases]
    candidate_ids = [row.get("id") for row in candidates]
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
        "results": results,
        "limitations": [
            "Las comprobaciones son exactas y deterministas; no reconocen paráfrasis.",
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
