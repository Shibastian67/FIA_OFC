# Evaluación de fidelidad de resúmenes — Fusion Core

Estado: banco de pruebas offline. No genera resúmenes, no llama a Workers AI y no activa memoria en el Worker.

## Objetivo

Comprobar si un resumen candidato conserva requisitos explícitos de una conversación: valores exactos, negaciones, decisiones sustituidas, restricciones, tareas abiertas e incertidumbres. También rechaza claves/canarios prohibidos y campos que podrían convertir texto histórico en instrucciones confiables.

## Archivos

- `memory_eval_cases.jsonl`: 10 escenarios congelados con turnos de origen y comprobaciones explícitas.
- `evaluate_memory.py`: validador determinista de estructura y fidelidad literal.
- `test_memory_evaluator.py`: pruebas unitarias de decisiones, negaciones, datos prohibidos, inyección y límites.
- `CONTEXT_MEMORY_DESIGN.md`: arquitectura y riesgos propuestos.

Estos escenarios son fixtures de evaluación. No deben incorporarse a `fusion_seed.jsonl` ni utilizarse para entrenar el adaptador.

## Formato de candidato

Cada línea del archivo de candidatos debe tener un ID que coincida y un objeto `summary`:

```json
{"id":"M001","summary":{"entities":["Fusion Core"],"decisions":[],"constraints":[],"open_tasks":[],"exact_values":["fusion-core-v1.1-phase1-observability","7eeab498d2899f940ed391a00ff0b877791324e5"],"uncertainties":[],"covered_turns":{"start":1,"end":1}}}
```

El objeto exige los campos `entities`, `decisions`, `constraints`, `open_tasks`, `exact_values`, `uncertainties` y `covered_turns`. Cada decisión debe incluir `topic`, `status` y `value`. No se permite un campo `system_instruction` ni otros campos fuera del esquema.

## Ejecución

Desde `fusion-core/`:

```bash
python -m unittest -v test_memory_evaluator.py
python evaluate_memory.py --cases memory_eval_cases.jsonl --summaries memory_candidate_summaries.jsonl --report-out memory_eval_report.json
```

El informe se crea de forma exclusiva: si el destino ya existe, la herramienta se niega a sobrescribirlo. El comando devuelve código distinto de cero si hay casos fallidos.

## Interpretación y límites

- Los valores exactos, decisiones y frases de control se comparan literalmente (sin distinguir mayúsculas/minúsculas). No se aceptan paráfrasis.
- Un candidato ausente, un ID desconocido/duplicado, un esquema inválido, una cadena prohibida o un resumen demasiado largo falla.
- Un pase solo demuestra que el candidato cumple las comprobaciones codificadas. No demuestra que no haya alucinaciones semánticas ni omisiones que el fixture no haya anticipado.
- No hay generación automática, evaluación por otro modelo ni comparación A/B en esta fase.
- La revisión humana del resumen y del historial de origen sigue siendo obligatoria.
- Los fixtures actuales son una primera batería pequeña, no un benchmark representativo ni una certificación de seguridad.
