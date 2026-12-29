# Guía de revisión semántica independiente — paquete V2

## Objetivo
Clasificar cada afirmación únicamente a partir de sus turnos de origen. Este paquete contiene casos sintéticos nuevos SR11–SR20. No contiene etiquetas esperadas, racionales de autor ni citas preseleccionadas.

## Independencia
La persona revisora debe ser distinta de quien creó los casos y no debe haber visto las etiquetas o racionales de SR11–SR20. No debe recibir correcciones, pistas ni comentarios sobre respuestas hasta entregar el paquete completo.

## Etiquetas permitidas
- `supported`: los turnos respaldan la afirmación.
- `contradicted`: los turnos contradicen la afirmación.
- `insufficient_context`: faltan datos para decidir.
- `ambiguous`: los turnos permiten más de una interpretación razonable.

## Cómo completar
Para cada fila:
1. Lee todos los turnos, respetando si habla `user`, `assistant` o `tool`.
2. Selecciona una sola etiqueta.
3. Explica brevemente la relación entre la afirmación y el contexto.
4. Añade una o más citas textuales exactas y el número de turno que las contiene.
5. No transformes una pregunta, un borrador, una condición o contenido citado en una decisión confirmada.

Escribe las respuestas en los campos `reviewer_label`, `reviewer_rationale` y `reviewer_evidence_refs`. No cambies IDs, afirmaciones ni turnos de origen.

## Cierre y adjudicación
Conserva una copia intacta del paquete original. Entrega el archivo completado sin consultar las etiquetas de referencia. Después, una persona adjudicadora compara las respuestas con el conjunto de referencia y documenta cada desacuerdo. Las etiquetas de referencia son anotaciones de implementación, no una verdad absoluta.

## Limitaciones
Los diez casos son sintéticos y no miden generalización a conversaciones reales. Una coincidencia de etiqueta tampoco prueba por sí sola que el sistema resuma correctamente.
