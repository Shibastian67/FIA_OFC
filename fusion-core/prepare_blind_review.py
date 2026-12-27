"""Create a label-blind packet for an independent human semantic review.

The packet deliberately excludes expected labels, author rationales, fixture
categories, and preselected evidence so the reviewer must judge the full source.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from semantic_review import validate_case


def build_packet(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(cases, list) or not cases:
        raise ValueError("Se requiere una lista no vacía de casos")
    packet = []
    seen: set[str] = set()
    for case in cases:
        validate_case(case)
        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
            raise ValueError("ID vacío o duplicado en casos")
        seen.add(case_id)
        claim = case.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            raise ValueError(f"{case_id}: claim debe ser texto no vacío")
        turns = case["source_turns"]
        if any(
            not isinstance(turn, dict)
            or turn.get("role") not in {"user", "assistant", "tool", "system"}
            or not isinstance(turn.get("content"), str)
            for turn in turns
        ):
            raise ValueError(f"{case_id}: turnos de origen inválidos")
        packet.append({
            "id": case_id,
            "claim": claim,
            "source_turns": turns,
            "reviewer_label": None,
            "reviewer_rationale": "",
            "reviewer_evidence_refs": [],
        })
    return packet


def write_packet(packet: list[dict[str, Any]], output_path: Path) -> None:
    """Write one JSON object per line without overwriting an existing review."""
    with output_path.open("x", encoding="utf-8", newline="\\n") as handle:
        for row in packet:
            handle.write(json.dumps(row, ensure_ascii=False) + "\\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path("semantic_review_cases.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("blind_review_packet.jsonl"))
    args = parser.parse_args()
    cases = [
        json.loads(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    packet = build_packet(cases)
    with args.out.open("x", encoding="utf-8") as handle:
        for row in packet:
            handle.write(json.dumps(row, ensure_ascii=False) + "\\n")
    print(f"Paquete ciego creado: {len(packet)} casos; salida: {args.out}")


if __name__ == "__main__":
    main()
