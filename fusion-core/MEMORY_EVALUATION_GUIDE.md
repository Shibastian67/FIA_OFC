# Evaluación de fidelidad y procedencia de resúmenes — Fusion Core

Estado: banco de pruebas offline. No genera resúmenes, no llama a Workers AI y no activa memoria en el Worker.

## Objetivo

Comprobar si un resumen candidato conserva requisitos explícitos de una conversación: valores exactos, negaciones, decisiones sustituidas, restricciones, tareas abiertas e incertidumbres. Además, exige que cada afirmación del resumen tenga una referencia explícita a uno o más turnos originales y rechaza referencias fuera del historial disponible.

## Archivos

- `memory_eval_cases.jsonl`: 16 escenarios sintéticos congelados con turnos de origen y comprobaciones explícitas, incluidos casos multivuelta, preferencias temporales, correcciones indirectas, mensajes ambiguos, respuestas del asistente, resultados de herramientas y contradicciones no resueltas.
- `evaluate_memory.py`: validador determinista de estructura, fidelidad literal y procedencia declarada.
- `test_memory_evaluator.py`: pruebas unitarias de decisiones, negaciones, datos prohibidos, inyección, límites y evidencia.
- `CONTEXT_MEMORY_DESIGN.md`: arquitectura y riesgos propuestos.

Estos escenarios son fixtures de evaluación. No deben incorporarse a `fusion_seed.jsonl` ni utilizarse para entrenar el adaptador.

## Formato de candidato

Cada línea del archivo de candidatos debe tener un ID que coincida y un objeto `summary`. Todas las afirmaciones deben tener evidencia:

```json
{"id":"M001","summary":{"entities":["Fusion Core"],"decisions":[],"constraints":[],"open_tasks":[],"exact_values":["fusion-core-v1.1-phase1-observability"],"uncertainties":[],"covered_turns":{"start":1,"end":1},"evidence":[{"field":"entities","value":"Fusion Core","quotes":[{"turn":1,"text":"Fusion Core"}]},{"field":"exact_values","value":"fusion-core-v1.1-phase1-observability","quotes":[{"turn":1,"text":"fusion-core-v1.1-phase1-observability"}]}]}}
```

El objeto exige los campos `entities`, `decisions`, `constraints`, `open_tasks`, `exact_values`, `uncertainties`, `covered_turns` y `evidence`. Cada decisión debe incluir únicamente `topic`, `status` y `value`. Cada registro de evidencia debe incluir únicamente `field`, `value` y `quotes`. Para una decisión, `value` contiene el mismo objeto de decisión; para los demás campos, contiene el texto exacto. `quotes` es una lista de objetos `{turn, text}`: `turn` es el índice desde 1 del turno de origen y `text` debe ser una cita literal, no una paráfrasis. Cada afirmación necesita al menos una evidencia coincidente y una cita que exista exactamente en el contenido del turno indicado. No se permite un campo `system_instruction` ni otros campos fuera del esquema.

## Qué comprueba la procedencia

- El campo de evidencia corresponde a una categoría de afirmación permitida.
- El valor de evidencia coincide exactamente con una afirmación incluida en el resumen.
- Cada cita apunta a un índice de turno entero, positivo y existente en el caso, además de quedar dentro del intervalo `covered_turns`.
- El texto citado debe existir literalmente dentro del contenido del turno apuntado; una cita inventada o una paráfrasis falla.
- El intervalo `covered_turns` no puede superar el historial de origen.

**Límite importante:** el evaluador ahora verifica que las citas sean fragmentos literales del turno indicado, pero todavía no demuestra que esas palabras impliquen semánticamente la afirmación. Una cita auténtica puede ser irrelevante, estar fuera de contexto o contradecir la afirmación. Hace falta revisión semántica independiente y humana; esto no es un detector completo de alucinaciones.

## Ejecución

Desde `fusion-core/`:

```bash
python -m unittest -v test_memory_evaluator.py
python evaluate_memory.py --cases memory_eval_cases.jsonl --summaries memory_candidate_summaries.jsonl --report-out memory_eval_report.json
```

El informe se crea de forma exclusiva: si el destino ya existe, la herramienta se niega a sobrescribirlo. El comando devuelve código distinto de cero si hay casos fallidos.

## Interpretación y límites

- Los valores exactos, decisiones y frases de control se comparan literalmente (sin distinguir mayúsculas/minúsculas en las comprobaciones de texto).
- Un candidato ausente, un ID desconocido/duplicado, un esquema inválido, una cadena prohibida, evidencia ausente, citas inventadas o índices fuera de rango falla.
- La comparación de evidencia es exacta y estructural; no acepta paráfrasis.
- El informe incluye `semantic_review_required: true` para impedir que un pase se interprete como aprobación semántica. Un pase solo demuestra que el candidato cumple las comprobaciones codificadas. No demuestra que no haya alucinaciones semánticas ni omisiones que el fixture no haya anticipado.
- No hay generación automática, evaluación por otro modelo ni comparación A/B en esta fase.
- La revisión humana del resumen y del historial de origen sigue siendo obligatoria.
- Los fixtures actuales son una primera batería pequeña, no un benchmark representativo ni una certificación de seguridad.

## Cobertura ampliada de la batería

Los casos M011–M016 amplían el banco desde mensajes aislados hacia secuencias multivuelta. Incluyen una corrección indirecta de fecha, una preferencia limitada a una sesión, una intención futura ambigua, un resultado de herramienta que no prueba inferencia, una discrepancia de región entre usuario y herramienta que permanece sin resolver y una afirmación del asistente rechazada por el usuario.

Estos fixtures comprueban requisitos explícitos y procedencia estructural; no califican automáticamente la interpretación semántica. Las frases requeridas sirven como criterios de evaluación para candidatos sintéticos, no como resultados de un modelo ya evaluado.