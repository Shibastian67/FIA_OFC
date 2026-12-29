# Fusion Core V1.1 — Fase 1: observabilidad

## Alcance de esta rama

Esta rama añade medición por solicitud sin desplegar cambios al Worker de producción ni ejecutar inferencias reales durante CI.

## Datos expuestos por el endpoint autenticado /api/chat

- `request_id`: UUID generado por el Worker para correlacionar una solicitud y su respuesta.
- `timing_ms.inference`: duración de la llamada a `env.AI.run`, medida dentro del Worker.
- `timing_ms.total`: duración del procesamiento medida desde justo antes de la inferencia hasta inmediatamente antes de construir la respuesta HTTP; no incluye serialización ni transferencia de red.
- `usage`: contadores `prompt_tokens`, `completion_tokens` y `total_tokens`, únicamente cuando el contrato del modelo los devuelve como números finitos no negativos. El Worker filtra cualquier otro campo y no calcula contadores ausentes.
- `X-Fusion-Request-Id`: el mismo identificador en el encabezado HTTP.
- `Server-Timing`: métricas `inference` y `total` para herramientas de diagnóstico compatibles. Los encabezados quedan expuestos explícitamente mediante CORS para el origen autorizado.

La interfaz muestra además el tiempo de ida y vuelta observado por el navegador. Este valor incluye red, Worker y transferencia de respuesta; no debe etiquetarse como latencia de red pura.

## Privacidad y límites

- No se registran prompts, respuestas, claves, encabezados Authorization ni identificadores de usuario.
- No se expone el mensaje interno de excepción del proveedor.
- No se inventan contadores ausentes ni un motivo de finalización. El esquema síncrono documentado para el modelo Mistral LoRA devuelve `response` y `usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`), pero no define `finish_reason`; el Worker conserva solo los tres contadores permitidos cuando llegan válidos.
- La duración `inference` representa el tiempo de espera de `AI.run`, no necesariamente tiempo puro de cómputo del modelo.
- El endpoint `/api/health` no ejecuta inferencia ni cambia su comportamiento.

## Validación

Las pruebas automatizadas verifican formato del ID, consistencia de encabezados y cuerpo, presencia de tiempos en éxito, correlación en error y ausencia de filtración del texto interno del proveedor. El mock de CI no demuestra calidad del modelo ni latencia real.

## Fuera de alcance

No se despliega esta rama, no se modifica Cloudflare, no se rota ni se consulta ninguna clave y no se envían solicitudes reales a Workers AI. La integración de métricas en producción requiere revisión y autorización de despliegue.


## Fase 2: presupuesto de contexto (implementación inicial)

- El Worker acepta hasta 20 mensajes de entrada, con un máximo de 10.000 caracteres por mensaje y 200.000 caracteres sumados; el cuerpo JSON se limita a 1.300.000 bytes reales, incluso cuando no llega Content-Length.
- Antes de llamar a Workers AI, construye turnos: cada mensaje `user` inicia un turno y los mensajes `assistant` siguientes pertenecen a ese turno.
- Mantiene un sufijo cronológico de turnos completos dentro de un presupuesto de 18.000 caracteres, incluyendo el prompt de sistema y la instrucción de esfuerzo inyectados.
- Si el historial excede ese presupuesto, descarta turnos antiguos completos. No corta mensajes ni crea resúmenes automáticos.
- El mensaje final de la solicitud debe ser `user`; se rechazan historiales terminados en `assistant` para evitar ejecutar una conversación que no contiene una petición actual.
- El límite de entrada de 200.000 caracteres permite recibir el historial antes de compactarlo; el Worker también mide el flujo real del cuerpo y lo detiene al superar 1.300.000 bytes, sin depender de Content-Length. El límite de 18.000 es el presupuesto del contexto que se envía al modelo. Es un presupuesto de caracteres del contenido, no un límite de tokens. No incluye el overhead de serialización ni los tokens especiales del formato de chat.
- El turno actual queda protegido por el máximo individual de 10.000 caracteres y el presupuesto total. No se realiza truncamiento silencioso del mensaje actual.

Las pruebas cubren descarte de turnos antiguos completos, conservación del turno actual, rechazo de historiales con rol final incorrecto y aceptación del límite individual. Estas pruebas verifican la preparación de contexto con mocks; no prueban la ventana de contexto efectiva ni la calidad de la respuesta del modelo.

## Límites conocidos y siguiente trabajo

Esta fase no implementa tokenización real ni resumen semántico. Antes de adoptar un presupuesto por tokens debe verificarse la compatibilidad y disponibilidad de un tokenizador para el modelo exacto en el entorno de ejecución. Un futuro resumen de conversación deberá ser explícito, verificable y probado contra pérdida de entidades, instrucciones, restricciones y decisiones importantes.

La interfaz limita también el campo de entrada a 10.000 caracteres, alineado con la validación individual del Worker.


La lectura del cuerpo JSON se realiza mediante streaming con un máximo de 1.300.000 bytes; esto evita depender únicamente de Content-Length y limita cuerpos sin esa cabecera. Se añadieron pruebas para exceso de bytes y contenido Unicode multibyte.

La arquitectura de resumen futuro, sus riesgos, el esquema de datos y los criterios de evaluación están documentados en CONTEXT_MEMORY_DESIGN.md. No se activa resumen automático ni memoria persistente en esta fase.


## Telemetría de compactación del contexto

La respuesta exitosa de `/api/chat` incluye un objeto `context` con:
- `input_messages`: cantidad de mensajes recibidos y validados.
- `retained_messages`: cantidad de mensajes enviados a Workers AI después de compactar.
- `dropped_messages`: cantidad de mensajes descartados por selección del sufijo reciente.
- `content_characters`: caracteres de contenido contabilizados, incluido el prompt y la instrucción de esfuerzo inyectados.
- `character_budget`: presupuesto máximo configurado (18.000).

La interfaz muestra estos contadores junto a las métricas de tiempo. Son contadores de volumen, no una medida de tokens ni una evaluación semántica de la información perdida. No se envía contenido del historial en los metadatos ni se registra en logs. La telemetría permite observar cuándo hubo descarte, pero no demuestra que el contexto retenido sea suficiente para responder correctamente.


La interfaz muestra los contadores de tokens proporcionados por el servidor, separados en entrada, salida y total. Si el proveedor omite `usage` o los campos no son válidos, no se muestra una estimación. El mock de CI verifica el filtrado; solo una inferencia real podrá confirmar qué contadores devuelve el adaptador registrado.
## Métricas de uso del modelo

El contrato síncrono documentado para `@cf/mistral/mistral-7b-instruct-v0.2-lora` incluye `usage.prompt_tokens`, `usage.completion_tokens` y `usage.total_tokens`. El Worker conserva únicamente esos campos cuando son números finitos y no negativos; los omite cuando no se reciben o son inválidos. La interfaz los muestra como contadores suministrados por el proveedor, no como estimaciones. El esquema documentado no define `finish_reason`, por lo que el Worker ya no devuelve un valor fijo para ese campo.

Referencia: https://developers.cloudflare.com/workers-ai/models/mistral-7b-instruct-v0.2-lora/ (esquema de salida síncrona consultado el 27 de diciembre de 2026).