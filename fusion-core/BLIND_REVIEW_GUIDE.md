# Paquete de revisión semántica ciega

## Objetivo

Preparar los 10 fixtures para que una segunda persona evalúe las afirmaciones sin ver las etiquetas ni las justificaciones iniciales. Este proceso facilita la revisión; **no la realiza automáticamente**.

## Paquete listo para usar

El archivo `blind_review_packet.jsonl` ya contiene los 10 casos en formato JSONL y sin categorías, etiquetas esperadas, justificaciones ni evidencias preseleccionadas. Se puede abrir como texto y compartir directamente con una persona revisora independiente.

## Regenerar una copia

Desde el directorio `fusion-core`:

```bash
python prepare_blind_review.py --out blind_review_packet_copy.jsonl
```

El archivo de salida se crea en modo exclusivo: si ya existe, el programa se detiene para no sobrescribir una revisión previa. Usa otro nombre de salida para cada copia nueva.

## Instrucciones para el revisor

1. Debe ser una persona distinta de quien preparó las etiquetas iniciales.
2. No debe abrir `semantic_review_cases.jsonl`, `SEMANTIC_REVIEW_AUDIT.md` ni este PR hasta terminar su evaluación.
3. Para cada caso, leer todos los turnos, distinguir quién habla y respetar negaciones, citas y orden temporal.
4. Asignar exactamente una etiqueta:
   - `supported`: la afirmación está respaldada por el contexto.
   - `contradicted`: el contexto la contradice.
   - `insufficient_context`: el contexto no permite decidir.
   - `ambiguous`: hay señales razonables en más de una dirección.
5. Completar `reviewer_label`, `reviewer_rationale` y `reviewer_evidence_refs`. Las referencias de evidencia deben señalar índices de turnos desde 1 y fragmentos exactos.
6. Registrar dudas y desacuerdos sin intentar adivinar la etiqueta inicial.

## Después de la revisión

Cuando las 10 filas estén completas, conserva el paquete original revisado y ejecuta el validador directamente sobre ese archivo:

```bash
python semantic_review.py --cases semantic_review_cases.jsonl --reviews blind_review_packet.jsonl --report-out semantic_review_report.json
```

El validador acepta los campos `reviewer_*` del paquete y comprueba que `claim` y `source_turns` sigan coincidiendo con los fixtures. No ejecutes esta comparación hasta terminar todas las etiquetas independientes, porque el informe revela coincidencias y desacuerdos con las referencias iniciales.

Comparar las etiquetas independientes con las iniciales, investigar cada desacuerdo y documentar una adjudicación. No cambiar el fixture de referencia solo para aumentar coincidencias. Conservar el paquete original y la respuesta del revisor como artefactos de auditoría, sin incluir conversaciones privadas ni secretos.

Un acuerdo perfecto en diez ejemplos sintéticos no demuestra generalización. Ampliar el banco con conversaciones multivuelta y casos indirectos antes de considerar cualquier activación.

## Estado

Este generador y sus pruebas son preparación técnica. Hasta que una segunda persona complete la revisión y los desacuerdos se adjudiquen, G1 sigue bloqueada y la memoria/resumen automático permanece desactivado.
## Nota de integridad de la revisión independiente

El paquete actual conserva 10 casos iniciales. No debe declararse independiente si la persona revisora ya vio etiquetas, racionales, pistas de adjudicación o respuestas de revisión anteriores. En tal situación, debe usarse una persona distinta que no haya visto esos datos. No reutilizar clasificaciones guiadas como evidencia ciega.