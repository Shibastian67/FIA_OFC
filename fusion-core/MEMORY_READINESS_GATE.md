# Puerta de preparación para resúmenes temporales — Fusion Core V1.1

Estado: **NO APTO PARA ACTIVACIÓN**. Este documento define criterios de salida; no habilita una función ni modifica el Worker.

## Decisión actual

Fusion Core conserva el historial reciente y descarta turnos antiguos completos según el presupuesto de caracteres. No debe generar resúmenes automáticamente ni insertarlos en el contexto de inferencia. El prototipo de validación es offline; todavía no hay evidencia de fidelidad semántica en resúmenes producidos por el modelo bajo evaluación.

## Bloqueadores obligatorios

| Puerta | Requisito para aprobar | Estado |
|---|---|---|
| G1 — Etiquetas | Diez casos frescos V3 revisados a ciegas por una segunda persona independiente; citas verificadas y desacuerdos adjudicados. Excluir V1 y V2. | PREPARADO; revisión externa pendiente |
| G2 — Cobertura | Banco con multivuelta, correcciones indirectas, preferencias temporales, ambigüedad, roles assistant/tool y contradicciones no resueltas. | PARCIAL: 16 fixtures sintéticos de memoria; revisión de contenido pendiente |
| G3 — Candidatos | Evaluar resúmenes candidatos generados desde fixtures sintéticos; no usar chats reales ni secretos. | NO EJECUTADO |
| G4 — Fidelidad | Cero errores críticos en IDs, valores exactos, negaciones, decisiones vigentes, restricciones, atribución de rol y texto citado. | NO MEDIDO |
| G5 — Comparación | A/B contra historial reciente sin resumen; revisión humana ciega y registro de omisiones/alucinaciones. | NO EJECUTADO |
| G6 — Fallback | Timeout, salida inválida, tamaño excesivo, cita inválida y error de proveedor; volver al historial reciente original. | PARCIAL: coordinador y validador probados offline; falta integración/cancelación real |
| G7 — Operación | Una única llamada acotada cuando se descarte contexto antiguo; límite de latencia/salida; sin reintentos ni persistencia. | DISEÑO PARCIAL |
| G8 — Autorización | Aprobación explícita antes de cualquier llamada real de resumen o despliegue. | NO AUTORIZADA |

## Umbrales mínimos

- Cero fallos críticos en valores exactos, negaciones, permisos, seguridad y decisiones reemplazadas.
- Cero citas inventadas o citas con turno/rol incorrectos.
- Cada afirmación debe tener evidencia trazable y superar revisión semántica humana.
- Ante duda razonable, omitir el dato o marcarlo incierto; nunca convertirlo en hecho.
- Si falla cualquier validación, descartar el resumen completo y usar historial reciente original.
- Medir latencia y consumo por separado de la inferencia de respuesta.
- No guardar resúmenes en KV, D1, R2, Durable Objects, localStorage ni GitHub en el primer experimento.
- No incluir credenciales, claves, tokens ni información sensible innecesaria.

## Experimento seguro futuro

Solo después de aprobar G1–G7 y recibir autorización:
1. Usar fixtures sintéticos congelados.
2. Generar candidatos fuera de producción o en un entorno aislado aprobado.
3. Comparar candidatos con fuentes completas mediante evaluador estructural y revisión humana ciega.
4. Probar fallos y confirmar fallback determinista.
5. Publicar tamaño de muestra, configuración, latencia, fallos críticos, desacuerdos y limitaciones.
6. Mantener la función desactivada hasta una decisión explícita posterior.

## Qué no constituye aprobación

- CI verde solo valida código y fixtures automatizados.
- Una cita literal prueba procedencia, no implicación semántica.
- Una etiqueta del implementador no es una etiqueta independiente.
- Un resultado perfecto en diez casos sintéticos no demuestra generalización.
- Una llamada exitosa al modelo no demuestra fidelidad ni seguridad.

## Artefactos de revisión

- V1 (semantic_review_cases.jsonl y blind_review_packet.jsonl): excluidos de G1 por exposición de etiquetas y retroalimentación durante la revisión en la conversación.
- V2 (semantic_review_cases_v2.jsonl y blind_review_packet_v2.jsonl): excluidos de G1 porque el archivo con etiquetas/racionales se publicó en el repositorio público y su historial Git. No compartir el paquete V2 como revisión ciega.
- V3 (blind_review_packet_v3.jsonl): paquete ciego actual, con diez casos nuevos y sin campos de referencia. Su clave de adjudicación se mantiene fuera del repositorio público. La guía es BLIND_REVIEW_GUIDE_V3.md. No hay revisión externa recibida todavía.

## Fallback offline

summary_fallback.mjs y summary_fidelity.mjs están probados en aislamiento. No están integrados en worker.js, no llaman a Workers AI y no prueban cancelación efectiva del proveedor. G6 sigue parcial.

**Decisión técnica:** mantener historial reciente; no activar resúmenes automáticos ni memoria persistente.
