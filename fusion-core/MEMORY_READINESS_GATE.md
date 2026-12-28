# Puerta de preparación para resúmenes temporales — Fusion Core V1.1

Estado: **NO APTO PARA ACTIVACIÓN**. Este documento define los criterios de salida; no habilita una función ni modifica el Worker.

## Decisión actual

Fusion Core puede conservar el historial reciente y descartar turnos antiguos completos bajo el presupuesto actual. Todavía no debe generar resúmenes automáticamente ni insertarlos en el contexto de inferencia. El diseño técnico y los filtros deterministas están preparados como prototipo, pero no hay evidencia suficiente de fidelidad semántica en resúmenes reales.

## Bloqueadores obligatorios

| Puerta | Requisito para aprobar | Estado |
|---|---|---|
| G1 — Etiquetas | Los 10 casos semánticos revisados a ciegas por una segunda persona independiente; desacuerdos adjudicados. | BLOQUEADO |
| G2 — Cobertura | Ampliar el banco con conversaciones multivuelta, correcciones indirectas, preferencias temporales, mensajes ambiguos, respuestas del asistente, tool outputs y contradicciones no resueltas. | PARCIAL: 16 fixtures; cobertura añadida, revisión de contenido pendiente |
| G3 — Candidatos | Evaluar resúmenes candidatos creados a partir de fixtures sintéticos; no usar chats reales ni secretos. | NO EJECUTADO |
| G4 — Fidelidad | Cero errores críticos en IDs, versiones, negaciones, decisiones vigentes, restricciones, atribución de rol y contenido citado. | NO MEDIDO |
| G5 — Comparación | Evaluación A/B contra el historial reciente sin resumen; revisión humana ciega y registro de omisiones/alucinaciones. | NO EJECUTADO |
| G6 — Fallback | Pruebas de timeout, salida inválida, resumen excesivo, cita inválida y error del proveedor; siempre responder con historial reciente sin resumen. | PARCIAL: coordinador + validador de citas + pruebas offline; falta integración/cancelación real del proveedor |
| G7 — Operación | Una sola llamada acotada únicamente cuando el contexto antiguo vaya a descartarse; límite de latencia/salida; sin reintentos ni persistencia. | DISEÑO PARCIAL |
| G8 — Autorización | Aprobación explícita antes de habilitar cualquier llamada real de resumen o despliegue. | NO SOLICITADA |

## Umbrales mínimos propuestos

- Cero fallos críticos en información exacta, negaciones, permisos, seguridad y decisiones reemplazadas.
- Cero citas inventadas o citas que apunten a un turno/rol incorrecto.
- Todo campo del resumen debe tener evidencia trazable y pasar revisión semántica humana.
- Si existe duda razonable, la afirmación se omite o se marca como incierta; nunca se transforma en hecho.
- Si cualquier validación falla, el resumen completo se descarta y se usa el historial reciente original.
- La latencia adicional y el presupuesto de tokens deben medirse por separado de la inferencia de respuesta.
- No se guarda resumen en KV, D1, R2, Durable Objects, localStorage ni GitHub en la primera prueba.
- No incluir credenciales, claves, tokens, datos sensibles ni información que no sea necesaria para la continuidad.

## Experimento seguro futuro

Solo después de aprobar G1–G7 y recibir autorización:
1. Usar fixtures sintéticos congelados y no conversaciones privadas.
2. Generar candidatos fuera de la ruta de producción o en un entorno aislado y explícitamente aprobado.
3. Comparar candidatos con fuentes completas mediante evaluador estructural y revisión humana ciega.
4. Probar fallos y confirmar fallback determinista.
5. Publicar informe con tamaño de muestra, configuración, latencia, fallos críticos, desacuerdos y limitaciones.
6. Mantener la función desactivada hasta una decisión explícita posterior.

## Lo que no constituye aprobación

- CI verde solo valida el código y los fixtures automatizados.
- Una cita literal no prueba que la cita respalde la afirmación.
- Una etiqueta creada por quien implementó el caso no es una etiqueta independiente.
- Un resultado perfecto en diez casos sintéticos no demuestra generalización.
- Una llamada exitosa al modelo no demuestra fidelidad ni seguridad.

**Decisión técnica actual: continuar con historial reciente; no activar resúmenes automáticos ni memoria persistente.**

## Preparación de revisión ciega — 27 de diciembre de 2026

- Se añadió `prepare_blind_review.py` para producir un paquete que conserva IDs, afirmaciones y turnos originales, pero elimina categorías, etiquetas esperadas, justificaciones y citas preseleccionadas.
- Se añadió `test_prepare_blind_review.py` para comprobar que el paquete no filtre respuestas, rechace IDs duplicados y valide afirmaciones/roles.
- Se añadió `BLIND_REVIEW_GUIDE.md` con instrucciones para una persona revisora distinta y el procedimiento de adjudicación.
- El generador es una herramienta de preparación, no una revisión externa. **G1 continúa BLOQUEADA** hasta recibir las anotaciones de una segunda persona y resolver desacuerdos.

## Avance técnico offline — 27 de diciembre de 2026

- El banco de evaluación de memoria creció de 10 a 16 fixtures; se añadieron seis secuencias multivuelta para los huecos descritos en G2. G2 queda **parcial**, no aprobada: cada escenario todavía necesita candidatos y revisión de su interpretación.
- Se endureció el esquema de fixtures y candidatos para validar roles, estructura exacta de comprobaciones, tipos de criterios e IDs antes de evaluar. Esto reduce fallos del propio evaluador, pero no prueba resúmenes.
- Se añadió `summary_fallback.mjs`, un coordinador aislado que devuelve el historial reciente original cuando la generación falla, excede tiempo/tamaño, produce una forma inválida o no supera una función de validación. Tiene timeout, AbortSignal, sin reintentos ni persistencia, y pruebas offline.
- El coordinador no está importado por `worker.js`, no llama a Cloudflare Workers AI y no forma parte de la ruta de inferencia. AbortSignal solo puede cancelar el trabajo del proveedor si el adaptador futuro lo respeta; la compatibilidad/cancelación de Workers AI no se ha demostrado aquí.
- G6 queda **parcial**: falta probar la integración real del proveedor, cita inválida dentro del contrato final y confirmación de cancelación/latencia. G3–G5 siguen sin ejecutarse; G7 permanece parcial y G8 no está autorizada.
## Verificación de procedencia para candidatos — 27 de diciembre de 2026

- Se añadió `summary_fidelity.mjs`, validador JS de forma del resumen, cobertura de turnos, valores permitidos y citas literales contra la fuente. Rechaza campos desconocidos, citas inventadas, índices fuera de rango, evidencia desligada de una afirmación y resúmenes excesivos.
- Se conectó este validador al test del coordinador de fallback: una cita que no aparece en el historial hace que se descarte el candidato y se devuelva el historial reciente original.
- El validador demuestra estructura y procedencia literal; no demuestra que una cita implique semánticamente la afirmación ni resuelve atribución temporal/rol. Esa comprobación sigue siendo humana.
- G6 continúa parcial: la capa de proveedor no está conectada y no se ha demostrado cancelación real de `env.AI.run` al vencer un timeout.