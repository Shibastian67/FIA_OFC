# Auditoría de integridad de la revisión semántica

Fecha: 28 de diciembre de 2026

## Resultado

**G1 sigue pendiente.** No existe todavía una revisión semántica humana independiente válida que pueda usarse para aprobar etiquetas.

## Historial de paquetes

### V1 — contaminado por la conversación

Los IDs SR01–SR10 fueron expuestos o discutidos durante la revisión en la conversación:
- SR01: se vio accidentalmente la etiqueta esperada.
- SR02, SR03, SR05 y SR08–SR10: etiquetas o interpretaciones fueron comentadas y confirmadas.
- SR04: se ofreció una primera clasificación incorrecta y luego una explicación orientada.
- SR06: se explicó la distinción entre condición futura y estado actual.
- SR07: se orientó incorrectamente hacia supported, aunque la etiqueta de referencia del fixture es ambiguous.

Ninguno de esos diez casos cuenta como revisión ciega independiente.

### V2 — invalidado por exposición de la clave

Se prepararon diez casos nuevos SR11–SR20 y un paquete ciego V2. Sin embargo, el archivo semantic_review_cases_v2.jsonl, que contiene etiquetas esperadas y racionales, se publicó en el repositorio público. Aunque el archivo ciego no incluía las respuestas, cualquier revisor con acceso al repositorio podía consultar el archivo de referencia y el historial Git.

**Conclusión:** V2 tampoco debe utilizarse como evaluación ciega. Se conserva como artefacto de auditoría, no como resultado válido de G1. No se debe entregar el enlace del repositorio ni el paquete V2 a la persona revisora.

## Paquete vigente V3

Se generó blind_review_packet_v3.jsonl con diez casos sintéticos nuevos. El paquete contiene solamente ID, afirmación, turnos de origen y campos vacíos para la persona revisora. No incluye categorías, etiquetas esperadas, racionales ni evidencia preseleccionada.

La clave para adjudicación se mantiene fuera del repositorio público. La guía BLIND_REVIEW_GUIDE_V3.md indica que la persona revisora debe recibir únicamente el paquete V3 y la guía, y no debe consultar V1/V2 ni recibir retroalimentación hasta entregar todas las respuestas.

**Estado V3:** preparado y estructuralmente probado; aún no recibido de un segundo revisor independiente. Por tanto G1 sigue bloqueada.

## Reglas para cerrar G1

1. Entregar únicamente el paquete ciego V3 y su guía a una persona distinta del implementador.
2. No compartir etiquetas, racionales, archivos de referencia ni enlaces que revelen respuestas.
3. Recibir las diez respuestas con justificaciones y citas exactas.
4. Validar que IDs, afirmaciones y turnos originales no fueron alterados.
5. Adjudicar toda diferencia y documentar quién la resolvió y por qué.
6. Reportar acuerdo, desacuerdos y limitaciones; no describir diez fixtures sintéticos como prueba de generalización.

## Estado de puertas

- G1: **BLOQUEADA** — V3 preparado; revisión externa y adjudicación pendientes.
- G2: **PARCIAL** — 16 fixtures sintéticos de evaluación de memoria; no son 16 casos semánticos revisados.
- G3–G5: **NO EJECUTADAS / NO MEDIDAS**.
- G6: **PARCIAL** — coordinador/validador offline; falta integración real y cancelación del proveedor.
- G7: **PARCIAL**.
- G8: **NO AUTORIZADA**.

## Límite

No activar resúmenes automáticos, memoria persistente ni despliegues basándose en estos paquetes. CI verde valida pruebas automatizadas, no reemplaza una revisión humana independiente.
