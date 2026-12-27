# Evaluación de fidelidad y procedencia de resúmenes — Fusion Core

Estado: banco de pruebas offline. No genera resúmenes, no llama a Workers AI y no activa memoria en el Worker.

## Objetivo

Comprobar si un resumen candidato conserva requisitos explícitos de una conversación: valores exactos, negaciones, decisiones sustituidas, restricciones, tareas abiertas e incertidumbres. Además, exige que cada afirmación del resumen tenga una referencia explícita a uno o más turnos originales y rechaza referencias fuera del historial disponible.

## Archivos

- `memory_eval_cases.jsonl`: 10 escenarios congelados con turnos de origen y comprobaciones explícitas.
- `evaluate_memory.py`: validador determinista de estructura, fidelidad literal y procedencia declarada.
- `test_memory_evaluator.py`: pruebas unitarias de decisiones, negaciones, datos prohibidos, inyección, límites y evidencia.
- `CONTEXT_MEMORY_DESIGN.md`: arquitectura y riesgos propuestos.

Estos escenarios son fixtures de evaluación. No deben incorporarse a `fusion_seed.jsonl` ni utilizarse para entrenar el adaptador.

## Formato de candidato

Cada línea del archivo de candidatos debe tener un ID que coincida y un objeto `summary`. Todas las afirmaciones deben tener evidencia:

```json
{"id":"M001","summary":{"entities":["Fusion Core"],"decisions":[],"constraints":[],"open_tasks":[],"exact_values":["fusion-core-v1.1-phase1-observability"],"uncertainties":[],"covered_turns":{"start":1,"end":1},"evidence":[{"field":"entities","value":"Fusion Core","source_turns":[1]},{"field":"exact_values","value":"fusion-core-v1.1-phase1-observability","source_turns":[1]}]}}
```

El objeto exige los campos `entities`, `decisions`, `constraints`, `open_tasks`, `exact_values`, `uncertainties`, `covered_turns` y `evidence`. Cada decisión debe incluir únicamente `topic`, `status` y `value`. Cada registro de evidencia debe incluir únicamente `field`, `value` y `source_turns`. Para una decisión, `value` contiene el mismo objeto de decisión; para los demás campos, contiene el texto exacto. `source_turns` usa índices de turno desde 1, relativos al arreglo de turnos del caso. Cada afirmación necesita al menos una evidencia coincidente. No se permite un campo `system_instruction` ni otros campos fuera del esquema.

## Qué comprueba la procedencia

- El campo de evidencia corresponde a una categoría de afirmación permitida.
- El valor de evidencia coincide exactamente con una afirmación incluida en el resumen.
- Cada referencia apunta a un índice de turno entero, positivo y existente en el caso, además de quedar dentro del intervalo `covered_turns`.
- El intervalo `covered_turns` no puede superar el historial de origen.

**Límite importante:** el evaluador verifica la estructura y la procedencia declarada, no demuestra que el turno citado implique semánticamente la afirmación. Un modelo podría citar un turno irrelevante. Para detectar eso hace falta una etapa semántica adicional y revisión humana; no se debe presentar esta fase como detector completo de alucinaciones.

## Ejecución

Desde `fusion-core/`:

```bash
python -m unittest -v test_memory_evaluator.py
python evaluate_memory.py --cases memory_eval_cases.jsonl --summaries memory_candidate_summaries.jsonl --report-out memory_eval_report.json
```

El informe se crea de forma exclusiva: si el destino ya existe, la herramienta se niega a sobrescribirlo. El comando devuelve código distinto de cero si hay casos fallidos.

## Interpretación y límites

- Los valores exactos, decisiones y frases de control se comparan literalmente (sin distinguir mayúsculas/minúsculas en las comprobaciones de texto).
- Un candidato ausente, un ID desconocido/duplicado, un esquema inválido, una cadena prohibida, evidencia ausente o un índice fuera de rango falla.
- La comparación de evidencia es exacta y estructural; no acepta paráfrasis.
- Un pase solo demuestra que el candidato cumple las comprobaciones codificadas. No demuestra que no haya alucinaciones semánticas ni omisiones que el fixture no haya anticipado.
- No hay generación automática, evaluación por otro modelo ni comparación A/B en esta fase.
- La revisión humana del resumen y del historial de origen sigue siendo obligatoria.
- Los fixtures actuales son una primera batería pequeña, no un benchmark representativo ni una certificación de seguridad.
