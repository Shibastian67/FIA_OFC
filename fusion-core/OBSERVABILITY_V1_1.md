# Fusion Core V1.1 — Fase 1: observabilidad

## Alcance de esta rama

Esta rama añade medición por solicitud sin desplegar cambios al Worker de producción ni ejecutar inferencias reales durante CI.

## Datos expuestos por el endpoint autenticado /api/chat

- `request_id`: UUID generado por el Worker para correlacionar una solicitud y su respuesta.
- `timing_ms.inference`: duración de la llamada a `env.AI.run`, medida dentro del Worker.
- `timing_ms.total`: duración del procesamiento medida desde justo antes de la inferencia hasta inmediatamente antes de construir la respuesta HTTP; no incluye serialización ni transferencia de red.
- `X-Fusion-Request-Id`: el mismo identificador en el encabezado HTTP.
- `Server-Timing`: métricas `inference` y `total` para herramientas de diagnóstico compatibles. Los encabezados quedan expuestos explícitamente mediante CORS para el origen autorizado.

La interfaz muestra además el tiempo de ida y vuelta observado por el navegador. Este valor incluye red, Worker y transferencia de respuesta; no debe etiquetarse como latencia de red pura.

## Privacidad y límites

- No se registran prompts, respuestas, claves, encabezados Authorization ni identificadores de usuario.
- No se expone el mensaje interno de excepción del proveedor.
- No se inventa uso de tokens ni motivo de finalización: Workers AI no entrega esos campos de forma uniforme en el contrato que consume este Worker.
- La duración `inference` representa el tiempo de espera de `AI.run`, no necesariamente tiempo puro de cómputo del modelo.
- El endpoint `/api/health` no ejecuta inferencia ni cambia su comportamiento.

## Validación

Las pruebas automatizadas verifican formato del ID, consistencia de encabezados y cuerpo, presencia de tiempos en éxito, correlación en error y ausencia de filtración del texto interno del proveedor. El mock de CI no demuestra calidad del modelo ni latencia real.

## Fuera de alcance

No se despliega esta rama, no se modifica Cloudflare, no se rota ni se consulta ninguna clave y no se envían solicitudes reales a Workers AI. La integración de métricas en producción requiere revisión y autorización de despliegue.
