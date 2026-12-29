"""Validador de revisiones semánticas humanas contra fixtures congelados.

No clasifica afirmaciones ni infiere implicación semántica. Comprueba que una
revisión humana tenga estructura válida, citas textuales verificables y una
etiqueta coincidente con la anotación de referencia del fixture.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

LABELS = {"supported", "contradicted", "insufficient_context", "ambiguous"}
CASE_KEYS = {"id", "category", "source_turns", "claim", "evidence", "expected_label", "rationale"}
REVIEW_KEYS = {"id", "label", "rationale", "evidence_refs"}
BLIND_PACKET_KEYS = {"id", "claim", "source_turns", "reviewer_label", "reviewer_rationale", "reviewer_evidence_refs"}
MAX_RATIONALE_CHARS = 1000


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: JSON inválido: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_number}: cada línea debe ser un objeto")
        rows.append(row)
    if not rows:
        raise ValueError(f"{path}: archivo vacío")
    return rows


def validate_case(case: dict[str, Any]) -> None:
    if set(case) != CASE_KEYS:
        raise ValueError(f"fixture requiere exactamente: {', '.join(sorted(CASE_KEYS))}")
    if not isinstance(case["id"], str) or not case["id"].strip():
        raise ValueError("fixture con id inválido")
    if not isinstance(case["category"], str) or not case["category"].strip():
        raise ValueError(f"{case['id']}: category inválida")
    if not isinstance(case["claim"], str) or not case["claim"].strip():
        raise ValueError(f"{case['id']}: claim inválido")
    if not isinstance(case["rationale"], str) or not case["rationale"].strip():
        raise ValueError(f"{case['id']}: rationale inválido")
    if not isinstance(case["expected_label"], str) or case["expected_label"] not in LABELS:
        raise ValueError(f"{case['id']}: expected_label desconocida")
    turns = case["source_turns"]
    if not isinstance(turns, list) or not turns:
        raise ValueError(f"{case['id']}: source_turns debe ser una lista no vacía")
    for index, turn in enumerate(turns, 1):
        if not isinstance(turn, dict) or set(turn) != {"role", "content"}:
            raise ValueError(f"{case['id']}: turno {index} requiere role y content")
        if not isinstance(turn["role"], str) or turn["role"] not in {"user", "assistant", "system", "tool"}:
            raise ValueError(f"{case['id']}: rol inválido en turno {index}")
        if not isinstance(turn["content"], str):
            raise ValueError(f"{case['id']}: contenido inválido en turno {index}")
    if not isinstance(case["evidence"], list) or not case["evidence"]:
        raise ValueError(f"{case['id']}: evidence debe ser una lista no vacía")
    for item in case["evidence"]:
        if not isinstance(item, dict) or set(item) != {"turn", "quote"}:
            raise ValueError(f"{case['id']}: evidencia requiere turn y quote")
        turn = item["turn"]
        if not isinstance(turn, int) or isinstance(turn, bool) or not 1 <= turn <= len(turns):
            raise ValueError(f"{case['id']}: evidencia fuera de rango")
        if not isinstance(item["quote"], str) or not item["quote"].strip():
            raise ValueError(f"{case['id']}: cita vacía")
        if item["quote"] not in turns[turn - 1]["content"]:
            raise ValueError(f"{case['id']}: cita de fixture no coincide con el origen")


def validate_review(review: Any, case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(review, dict):
        return ["review debe ser un objeto"]
    if set(review) != REVIEW_KEYS:
        errors.append("review requiere exactamente id, label, rationale y evidence_refs")
    if review.get("id") != case["id"]:
        errors.append("id de revisión no coincide")
    if not isinstance(review.get("label"), str) or review["label"] not in LABELS:
        errors.append("label debe ser supported, contradicted, insufficient_context o ambiguous")
    rationale = review.get("rationale")
    if not isinstance(rationale, str) or not rationale.strip() or len(rationale) > MAX_RATIONALE_CHARS:
        errors.append(f"rationale debe tener entre 1 y {MAX_RATIONALE_CHARS} caracteres")
    refs = review.get("evidence_refs")
    if not isinstance(refs, list) or not refs:
        errors.append("evidence_refs debe ser una lista no vacía")
    else:
        for index, ref in enumerate(refs):
            if not isinstance(ref, dict) or set(ref) != {"turn", "quote"}:
                errors.append(f"evidence_refs[{index}] requiere turn y quote")
                continue
            turn = ref.get("turn")
            quote = ref.get("quote")
            if not isinstance(turn, int) or isinstance(turn, bool) or not 1 <= turn <= len(case["source_turns"]):
                errors.append(f"evidence_refs[{index}] apunta fuera de rango")
                continue
            if not isinstance(quote, str) or not quote.strip():
                errors.append(f"evidence_refs[{index}] tiene una cita vacía")
                continue
            if quote not in case["source_turns"][turn - 1]["content"]:
                errors.append(f"evidence_refs[{index}] no coincide literalmente con el turno {turn}")
    return errors


def normalize_review_rows(
    reviews: list[dict[str, Any]], cases: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Accept either normalized reviews or completed rows from blind_review_packet.jsonl."""
    cases_by_id = {case["id"]: case for case in cases}
    normalized = []
    for review in reviews:
        if not isinstance(review, dict) or set(review) != BLIND_PACKET_KEYS:
            normalized.append(review)
            continue
        case = cases_by_id.get(review.get("id"))
        if case is None:
            normalized.append(review)
            continue
        if review.get("claim") != case["claim"] or review.get("source_turns") != case["source_turns"]:
            raise ValueError(f"{review['id']}: el contenido fuente del paquete ciego fue alterado")
        normalized.append({
            "id": review["id"],
            "label": review["reviewer_label"],
            "rationale": review["reviewer_rationale"],
            "evidence_refs": review["reviewer_evidence_refs"],
        })
    return normalized


def evaluate(cases: list[dict[str, Any]], reviews: list[dict[str, Any]]) -> dict[str, Any]:
    for case in cases:
        validate_case(case)
    reviews = normalize_review_rows(reviews, cases)
    case_ids = [case["id"] for case in cases]
    if any(not isinstance(review, dict) for review in reviews):
        raise ValueError("cada revisión debe ser un objeto")
    review_ids = [review.get("id") for review in reviews]
    if any(not isinstance(review_id, str) or not review_id.strip() for review_id in review_ids):
        raise ValueError("cada revisión requiere un id de texto no vacío")
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("hay IDs de fixtures duplicados")
    if len(review_ids) != len(set(review_ids)):
        raise ValueError("hay IDs de revisiones duplicados")
    unknown = set(review_ids) - set(case_ids)
    if unknown:
        raise ValueError("revisiones para IDs desconocidos: " + ", ".join(sorted(str(x) for x in unknown)))
    by_id = {review["id"]: review for review in reviews}
    results = []
    for case in cases:
        review = by_id.get(case["id"])
        if review is None:
            results.append({"id": case["id"], "passed": False, "errors": ["falta revisión humana"]})
            continue
        errors = validate_review(review, case)
        if not errors and review["label"] != case["expected_label"]:
            errors.append(f"etiqueta distinta de la referencia: se esperaba {case['expected_label']}")
        results.append({"id": case["id"], "passed": not errors, "errors": errors})
    counts = Counter(row["label"] for row in reviews if isinstance(row.get("label"), str) and row["label"] in LABELS)
    return {
        "cases": len(cases),
        "reviews": len(reviews),
        "passed_cases": sum(row["passed"] for row in results),
        "failed_cases": sum(not row["passed"] for row in results),
        "label_counts": {label: counts.get(label, 0) for label in sorted(LABELS)},
        "human_review_only": True,
        "results": results,
        "limitations": [
            "Este programa no determina si una afirmación está implicada por el contexto.",
            "Las etiquetas de referencia son anotaciones iniciales preparadas durante la implementación; todavía requieren validación por un revisor humano independiente y no son un gold standard aprobado.",
            "Una coincidencia de etiqueta no demuestra calidad en conversaciones reales ni generalización.",
            "Las citas exactas verifican procedencia textual, no relevancia ni interpretación correcta.",
            "No usar este evaluador para aprobar memoria automática o despliegues en producción."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("semantic_review_cases.jsonl"))
    parser.add_argument("--reviews", type=Path, required=True,
                        help="JSONL de revisiones humanas: id, label, rationale, evidence_refs")
    parser.add_argument("--report-out", type=Path, default=Path("semantic_review_report.json"))
    args = parser.parse_args()
    report = evaluate(read_jsonl(args.cases), read_jsonl(args.reviews))
    with args.report_out.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({key: report[key] for key in (
        "cases", "reviews", "passed_cases", "failed_cases", "label_counts"
    )}, ensure_ascii=False))
    return 0 if report["failed_cases"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
