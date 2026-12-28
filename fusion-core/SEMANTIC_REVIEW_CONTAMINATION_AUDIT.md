# Auditoría de integridad de la revisión semántica

Fecha: 27 de diciembre de 2026

## Resultado

**G1 continúa BLOQUEADA.** El paquete `blind_review_packet.jsonl` conserva el formato ciego, pero su uso en esta conversación quedó contaminado por exposición previa de las etiquetas y por retroalimentación del implementador. No debe contabilizarse como una revisión independiente válida.

## Exposición identificada

- SR01: la persona revisora vio accidentalmente la etiqueta esperada en el archivo original.
- SR02, SR03, SR05 y SR08–SR10: sus etiquetas o interpretaciones fueron discutidas y confirmadas durante la conversación.
- SR04: se propuso inicialmente una etiqueta incorrecta y después se explicó la interpretación de referencia.
- SR06: se explicó por qué la evidencia condicional no prueba el estado actual y se confirmó la etiqueta propuesta.
- SR07: se orientó a la persona revisora hacia `supported`, pero la etiqueta de referencia del fixture es `ambiguous`. Esta retroalimentación es un sesgo directo y el caso no puede contar como ciego.

Por tanto, **ninguno de los diez casos actuales debe utilizarse para calcular acuerdo independiente en esta revisión**. Aunque el JSONL de salida no contenga las etiquetas, el conocimiento adquirido por la persona revisora no se elimina al regenerar el paquete.

## Corrección del proceso

1. Conservar los diez fixtures originales y el paquete actual como artefactos históricos; no reescribir respuestas ni alterar el origen.
2. Preparar un conjunto nuevo de casos semánticos que no se haya mostrado ni discutido con la persona revisora.
3. Congelar las etiquetas de referencia antes de entregar el paquete ciego.
4. Entregar el nuevo paquete a una segunda persona que no haya visto las etiquetas, racionales ni pistas.
5. Registrar las respuestas y citas de esa persona sin darle retroalimentación hasta cerrar la revisión.
6. Adjudicar desacuerdos con una tercera revisión o un procedimiento previamente definido; documentar cambios de etiqueta con historial.
7. No convertir una coincidencia perfecta en prueba de generalización: ampliar la muestra y reportar limitaciones.

## Aclaración sobre SR07

El fixture actual tiene como etiqueta de referencia `ambiguous`. La evidencia expresa interés, pero también incertidumbre explícita. La frase no permite concluir de manera inequívoca que exista una inclinación estable a permitir el guardado. La respuesta previa del asistente que orientó a `supported` fue incorrecta y debe tratarse como contaminación, no como evidencia a favor de la etiqueta.

## Estado de puertas

- G1: **BLOQUEADA** — requiere una revisión humana verdaderamente independiente con casos no expuestos.
- G2: **PARCIAL** — el banco de evaluación de memoria contiene 16 fixtures, pero eso no equivale a 16 fixtures semánticos ni a cobertura validada por humanos.
- G3–G5: **NO EJECUTADAS / NO MEDIDAS**.
- G6: **PARCIAL** — coordinador y validador probados offline; falta integración real y cancelación del proveedor.
- G7: **PARCIAL**.
- G8: **NO AUTORIZADA**.

## Límite de seguridad

No activar resúmenes automáticos, memoria persistente ni despliegues basándose en esta revisión. La CI verde valida las pruebas automatizadas del repositorio, no sustituye la revisión humana independiente.
