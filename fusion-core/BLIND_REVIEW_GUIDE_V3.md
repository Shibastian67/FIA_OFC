# Paquete V3 — revisión semántica ciega

Este archivo acompaña a `blind_review_packet_v3.jsonl`. El paquete contiene diez casos sintéticos nuevos. Las etiquetas y racionales de referencia no están incluidos en el repositorio ni en el paquete.

## Requisito de independencia

La revisión debe hacerla una segunda persona que no haya creado los casos y que no haya visto sus etiquetas o racionales. No debe consultar ni usar los paquetes V1/V2. La persona revisora debe recibir únicamente este paquete ciego y esta guía; no debe consultar los otros archivos de casos del repositorio.

La persona revisora debe clasificar los diez casos sin recibir pistas ni correcciones. No se debe discutir ninguna respuesta hasta haber recibido el paquete completo.

## Etiquetas permitidas

- `supported`: los turnos respaldan la afirmación.
- `contradicted`: los turnos contradicen la afirmación.
- `insufficient_context`: faltan datos para decidir.
- `ambiguous`: existe más de una interpretación razonable.

## Procedimiento

1. Lee todos los turnos y respeta su rol: `user`, `assistant` o `tool`.
2. Para cada ID, elige una etiqueta.
3. Explica en una o dos frases por qué el contexto respalda, contradice o no permite decidir la afirmación.
4. Añade citas textuales exactas y el índice de turno (comenzando en 1).
5. Rellena únicamente `reviewer_label`, `reviewer_rationale` y `reviewer_evidence_refs`.
6. No alteres los IDs, las afirmaciones ni los turnos originales.

Formato de cada referencia: `{"turn": 2, "quote": "cita textual exacta"}`.

## Adjudicación

Entrega el archivo JSONL completado a la persona responsable de Fusion Core. La adjudicación compara las respuestas con una clave de referencia mantenida fuera del repositorio público. Registra desacuerdos y sus razones; no sustituyas silenciosamente etiquetas originales.

## Límites

Son diez casos sintéticos y no representan conversaciones reales ni prueban generalización. El acuerdo de etiquetas no demuestra que Fusion Core produzca resúmenes de alta fidelidad. G1 seguirá bloqueada hasta completar esta revisión y adjudicar cualquier desacuerdo.
