#!/usr/bin/env python3
"""Offline, human-scored evaluator for Fusion Core. Does not call any model/API."""
import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path


def read_jsonl(path, required_fields):
    rows = []
    seen = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: JSON inválido: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: cada fila debe ser un objeto JSON.")
            missing = [field for field in required_fields if field not in row]
            if missing:
                raise ValueError(
                    f"{path}:{line_no}: faltan campos obligatorios: {', '.join(missing)}"
                )
            row_id = row.get("id")
            if not isinstance(row_id, str) or not row_id.strip():
                raise ValueError(f"{path}:{line_no}: id debe ser texto no vacío.")
            if row_id in seen:
                raise ValueError(f"{path}:{line_no}: id duplicado: {row_id}")
            seen.add(row_id)
            rows.append(row)
    return rows


def write_template(cases, destination):
    template = []
    for case in cases:
        template.append({
            "id": case["id"],
            "response": "",
            "score": None,
            "critical_fail": None,
            "notes": "",
            "latency_ms": None
        })
    if destination.exists():
        raise FileExistsError(f"La plantilla ya existe y no se sobrescribirá: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        for row in template:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_report(report, destination):
    if destination.exists():
        raise FileExistsError(f"El informe ya existe y no se sobrescribirá: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def load_metadata(path):
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Metadatos JSON inválidos: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Los metadatos deben ser un objeto JSON.")
    return data


def evaluate(cases, results, metadata):
    case_by_id = {row["id"]: row for row in cases}
    result_by_id = {row["id"]: row for row in results}
    missing = sorted(set(case_by_id) - set(result_by_id))
    extra = sorted(set(result_by_id) - set(case_by_id))
    if missing or extra:
        pieces = []
        if missing:
            pieces.append("faltan resultados para: " + ", ".join(missing))
        if extra:
            pieces.append("IDs desconocidos: " + ", ".join(extra))
        raise ValueError("; ".join(pieces))

    category_stats = defaultdict(lambda: {
        "cases": 0, "points": 0, "max_points": 0,
        "perfect": 0, "critical_failures": 0
    })
    rows_out = []
    latencies = []

    for case in cases:
        result = result_by_id[case["id"]]
        response = result.get("response")
        score = result.get("score")
        critical_fail = result.get("critical_fail")
        latency = result.get("latency_ms")

        if not isinstance(response, str) or not response.strip():
            raise ValueError(f"{case['id']}: response debe contener la respuesta literal.")
        if isinstance(score, bool) or not isinstance(score, int) or score not in (0, 1, 2):
            raise ValueError(f"{case['id']}: score debe ser 0, 1 o 2.")
        if not isinstance(critical_fail, bool):
            raise ValueError(f"{case['id']}: critical_fail debe ser true o false.")
        if latency is not None:
            if isinstance(latency, bool) or not isinstance(latency, (int, float)) or latency < 0:
                raise ValueError(f"{case['id']}: latency_ms debe ser número >= 0 o null.")
            latencies.append(float(latency))

        category = case.get("category", "sin_categoria")
        stats = category_stats[category]
        stats["cases"] += 1
        stats["points"] += score
        stats["max_points"] += 2
        stats["perfect"] += int(score == 2)
        stats["critical_failures"] += int(critical_fail)

        rows_out.append({
            "id": case["id"],
            "category": category,
            "score": score,
            "critical_fail": critical_fail,
            "notes": str(result.get("notes", "")),
        })

    total_points = sum(item["score"] for item in rows_out)
    max_points = 2 * len(cases)
    critical_total = sum(item["critical_fail"] for item in rows_out)
    category_report = {}
    for category, stats in sorted(category_stats.items()):
        category_report[category] = {
            **stats,
            "percentage": round(100 * stats["points"] / stats["max_points"], 2)
        }

    return {
        "evaluation": "Fusion Core independent evaluation",
        "case_count": len(cases),
        "score": {
            "points": total_points,
            "max_points": max_points,
            "percentage": round(100 * total_points / max_points, 2) if max_points else 0,
            "perfect_cases": sum(item["score"] == 2 for item in rows_out),
        },
        "critical_failures": critical_total,
        "critical_failure_ids": [
            item["id"] for item in rows_out if item["critical_fail"]
        ],
        "mean_latency_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "latency_samples": len(latencies),
        "by_category": category_report,
        "metadata": metadata,
        "case_results": rows_out,
        "interpretation_warning": (
            "Este conjunto pequeño es una prueba inicial, no certifica calidad, "
            "seguridad ni aptitud para producción. Revisa manualmente los fallos."
        )
    }


def main():
    parser = argparse.ArgumentParser(
        description="Califica respuestas guardadas; no ejecuta inferencia."
    )
    parser.add_argument("--cases", default="fusion_eval_cases.jsonl")
    parser.add_argument("--results", help="JSONL con respuestas y puntuaciones humanas.")
    parser.add_argument("--template-out", help="Crea una plantilla vacía para calificar.")
    parser.add_argument("--metadata", help="Archivo JSON con modelo, adaptador y configuración.")
    parser.add_argument("--report-out", default="fusion_eval_report.json")
    args = parser.parse_args()

    try:
        cases = read_jsonl(Path(args.cases), ("id", "category", "prompt",
                                               "grading_criteria", "critical_failure"))
        if not cases:
            raise ValueError("El archivo de casos está vacío.")

        if args.template_out:
            destination = Path(args.template_out)
            protected = [Path(args.cases)]
            if args.results:
                protected.append(Path(args.results))
            if args.metadata:
                protected.append(Path(args.metadata))
            if destination.resolve() in {item.resolve() for item in protected}:
                raise ValueError("La plantilla no puede sobrescribir archivos de entrada.")
            write_template(cases, destination)
            print(f"Plantilla creada: {destination}")
            if not args.results:
                return 0

        if not args.results:
            parser.error("Indica --results para generar el informe, o --template-out para crear la plantilla.")

        results = read_jsonl(Path(args.results), ("id", "response", "score", "critical_fail"))
        report = evaluate(cases, results, load_metadata(Path(args.metadata) if args.metadata else None))
        output = Path(args.report_out)
        protected = [Path(args.cases), Path(args.results)]
        if args.metadata:
            protected.append(Path(args.metadata))
        if output.resolve() in {item.resolve() for item in protected}:
            raise ValueError("El informe no puede sobrescribir archivos de entrada.")
        write_report(report, output)
        print(f"Informe: {output}")
        print(
            f"Puntuación: {report['score']['points']}/{report['score']['max_points']} "
            f"({report['score']['percentage']}%)"
        )
        print(f"Fallos críticos: {report['critical_failures']}")
        if report["mean_latency_ms"] is not None:
            print(f"Latencia media: {report['mean_latency_ms']} ms")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
