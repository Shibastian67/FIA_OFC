# Fusion Core — plan de arquitectura

Estado histórico de la arquitectura inicial; consultar «Estado operativo vigente» más abajo para la configuración actual.

## Objetivo
Fusion IA será un asistente personal, privado y pensado para usarse desde Android. La aplicación móvil será el cliente; el modelo y las herramientas se ejecutarán detrás de un servidor seguro. OpenRouter no será el cerebro principal.

## Arquitectura
1. **Fusion App (PWA):** interfaz móvil, historial local y envío de mensajes a un endpoint propio: `POST /api/chat`. No contiene claves de proveedores.
2. **Fusion Gateway (Cloudflare Worker):** autentica el dispositivo, valida solicitudes y llama a Workers AI mediante el binding AI. CORS no sustituye la autenticación.
3. **Fusion Core:** adaptador LoRA propio entrenado sobre Mistral 7B Instruct v0.2 y ejecutado con Workers AI. No se afirmará que existe hasta entrenarlo, evaluarlo y desplegarlo.
4. **Fusion Tools:** búsqueda web y lectura de páginas como herramientas explícitas, limitadas y validadas; sin acceso irrestricto a la red.
5. **Fusion Memory:** inicialmente historial local en el dispositivo. Memoria sincronizada se añadirá después con autenticación y controles de borrado.

## Android
La primera versión ejecutará el modelo en un servidor para no sobrecargar el teléfono. La interfaz será adaptable a Android y podrá instalarse como PWA. Un modelo local pequeño para uso sin conexión queda como mejora futura.

## Entrenamiento
No entrenaremos un LLM desde cero. Empezaremos con un modelo base abierto compatible y un adaptador LoRA, con un conjunto de ejemplos revisado manualmente. No se incluirán claves, datos privados ni conversaciones personales sin consentimiento.

## Seguridad y costos
- Nunca guardar secretos en `index.html`, GitHub ni almacenamiento del navegador.
- Autenticar el dispositivo en el Worker; validar tamaño, formato y frecuencia de solicitudes.
- Restringir las herramientas web y bloquear destinos internos/privados.
- No habilitar facturación ni servicios de pago sin aprobación explícita y supervisión de un adulto responsable.
- No iniciar entrenamiento en GPU de pago. Primero se verificará una ruta gratuita y sus límites.

## Estado actual (23 de diciembre de 2026)
- **Completado:** la interfaz `index.html` mantiene Fusion Core como único motor visible y ahora incluye un selector de esfuerzo (Ligero, Equilibrado, Profundo), deshabilitado hasta que el gateway confirme `ready`. El nivel elegido se conserva localmente.
- **Completado:** `fusion-ia-server` fue actualizado y desplegado con `GET /api/health` y `POST /api/chat`. El código desplegado ya no llama a OpenRouter.
- **Completado:** el gateway exige el secreto `FUSION_CLIENT_KEY` en el encabezado Bearer y valida mensajes antes de reenviarlos.
- **Pendiente:** aún faltan `FUSION_CLIENT_KEY` y `FUSION_LORA_ID`; `FUSION_AI_ENABLED` continúa en `false`. El estado debe seguir siendo `pending` y no debe procesar chats.
- **Completado:** el Worker tiene el binding `AI` de Cloudflare Workers AI y quedó desplegado para ejecutar el adaptador LoRA Mistral cuando esté configurado.
- **Completado:** `FUSION_AI_ENABLED` está establecido explícitamente en `false`; el Worker no ejecutará inferencias.
- **Verificado:** Cloudflare no muestra secretos configurados para este Worker y la cuenta no tiene fine-tunes LoRA registrados todavía.
- **Pendiente:** entrenar el adaptador propio, registrarlo en Cloudflare y configurar `FUSION_LORA_ID` y `FUSION_CLIENT_KEY`. La ejecución seguirá desactivada hasta revisar el límite de uso gratuito.

El endpoint de la app es `POST /api/chat` con `{ messages, effort }`, donde `effort` solo admite `low`, `medium` o `high`. El Worker traduce esos valores a presupuestos de salida de 96, 160 y 256 tokens, respectivamente, y añade una instrucción de estilo limitada para cada nivel. El cliente no decide el modelo ni puede elevar el máximo de tokens. El Worker usa `env.AI.run` con `@cf/mistral/mistral-7b-instruct-v0.2-lora` y `FUSION_LORA_ID`. Requiere `FUSION_CLIENT_KEY`, `FUSION_LORA_ID` y `FUSION_AI_ENABLED=true`; siguen sin configurarse/activar hasta tener el adaptador y revisar los límites gratuitos.

## Hitos
1. Confirmar acceso de escritura a GitHub.
2. Definir el contrato `/api/chat` y migrar la interfaz sin romper el historial.
3. Preparar y revisar el conjunto de entrenamiento.
4. Entrenar y evaluar un adaptador sin incurrir en cargos.
5. Registrar el adaptador LoRA en Workers AI y conectarlo al Worker.
6. Probar desde Android y añadir búsqueda web segura.

## Criterio de finalización
Fusion Core solo se marcará como operativo cuando el modelo personalizado esté entrenado y evaluado, el Worker lo invoque sin OpenRouter, el acceso esté autenticado y la aplicación funcione desde Android.

## Selector de modelos y nivel de esfuerzo

- **Modelo actual:** solo existe una ruta de inferencia diseñada: Fusion Core, un adaptador LoRA propio sobre Mistral 7B Instruct v0.2. No mostrar un selector de modelos con varias opciones ficticias.
- **Selector de modelos futuro:** reaparecerá cuando haya al menos dos variantes propias reales, entrenadas o configuradas, evaluadas y registradas. Cada opción estará en una lista permitida del servidor; el cliente nunca podrá enviar un identificador arbitrario de modelo. No se volverán a incluir proveedores externos como si fueran modelos propios.
- **Nivel de esfuerzo:** ya está preparado con tres presets. Ligero prioriza brevedad (96 tokens), Equilibrado ofrece una respuesta normal (160 tokens) y Profundo asigna el máximo actual (256 tokens) y pide revisar supuestos/cálculos con más cuidado. Esto regula el presupuesto y las instrucciones, no aumenta los parámetros del modelo ni garantiza razonamiento de nivel superior.
- **Estado del selector:** permanece bloqueado mientras `/api/health` devuelva `pending`. El gateway solo lo acepta cuando la inferencia se active de forma deliberada y mantiene el límite máximo en el servidor.
- **Costos/seguridad:** los límites de tokens no se elevarán hasta verificar el plan y la asignación disponible. No se activará facturación ni se habilitará inferencia como parte de este cambio.

## Cambios del 23 de diciembre de 2026

- La app ahora envía `effort` en vez de solicitar un `max_tokens` arbitrario.
- El Worker valida estrictamente los tres niveles y aplica el presupuesto correspondiente.
- Se preservaron el binding Workers AI (`AI`) y la variable `FUSION_AI_ENABLED=false`.
- Despliegue del gateway actualizado: `53f9d105fa504b488f6c06f2365bb0af`.
- La inferencia continúa desactivada; no se ha llamado a `env.AI.run` desde la app.
## Preparación de entrenamiento (23 de diciembre de 2026)

- **Dataset:** `fusion-core/fusion_seed.jsonl` ahora contiene 82 ejemplos originales en español, con 0 duplicados de instrucción y 0 campos vacíos en la revisión estructural.
- **Alcance:** los ejemplos enseñan principalmente estilo, honestidad, programación general y conducta del asistente. No son una base de conocimiento amplia ni demuestran capacidad de razonamiento avanzado.
- **Script:** `train_lora.py` ahora valida entradas, exige al menos 50 ejemplos únicos, usa el chat template tokenizado para alinear el enmascaramiento del prompt y se detiene si detecta desalineación o una respuesta sin tokens entrenables.
- **Evaluación:** reserva aproximadamente el 10% de los ejemplos para validación, fija semillas reproducibles y conserva el checkpoint con menor pérdida de validación.
- **Notebook:** `colab_train.ipynb` comprueba el dataset antes de entrenar. Sigue deteniéndose si no hay GPU CUDA; no se debe cambiar a hardware de pago.
- **Pendiente:** todavía no se ha ejecutado el entrenamiento, no se ha medido pérdida de validación y no se ha generado un adaptador. La revisión realizada fue estructural, no una prueba real de GPU.
- **Criterio antes de activar:** evaluar conversaciones nuevas fuera del dataset, revisar precisión y seguridad, y confirmar que el adaptador cumple el formato y tamaño de Cloudflare.

## Evaluación independiente y herramienta local (23 de diciembre de 2026)

- **Casos:** `fusion_eval_cases.jsonl` contiene 24 preguntas independientes del dataset de entrenamiento, con criterios de calificación y fallos críticos.
- **Guía:** `EVALUATION_GUIDE.md` define calificación humana de 0 a 2, métricas y separación obligatoria del entrenamiento.
- **Evaluador:** `evaluate_results.py` genera plantillas y calcula puntuación global, desglose por categoría, fallos críticos y latencia a partir de resultados ya guardados. No llama a un modelo ni a Cloudflare.
- **Protección de datos:** el evaluador rechaza IDs duplicados, incompletos o desconocidos, puntuaciones inválidas y evita sobrescribir archivos de entrada o plantillas existentes.
- **Pruebas unitarias:** `test_evaluator.py` cubre cálculo de métricas, casos faltantes, puntuaciones inválidas e IDs duplicados.
- **Metadatos:** `evaluation_run_metadata.example.json` sirve de plantilla para registrar la configuración real de cada ejecución.
- **Pruebas unitarias:** se ejecutaron con éxito en GitHub Actions, run #18, sobre el commit `c1a776662987cd860519b15bd48afed3e08ea33e`. El evaluador todavía no se ha usado para puntuar respuestas de Fusion Core porque no hay adaptador entrenado.


## Revisión de compatibilidad del entrenamiento (23 de diciembre de 2026)

- **Hallazgo corregido:** la plantilla base publicada de Mistral-7B-Instruct-v0.2 solo acepta roles alternos user/assistant; no admite un mensaje system independiente. El script anterior sí enviaba ese rol, lo que podía detener el preprocesamiento antes de entrenar.
- **Corrección:** el prompt de sistema ahora se concatena al contenido del primer mensaje user, respetando el formato oficial de Mistral. El script exige que el prefijo tokenizado del prompt coincida exactamente con el inicio de la secuencia completa antes de enmascarar etiquetas.
- **Preflight:** se añadió --preflight-only para validar dataset, chat template, etiquetas y división train/validation sin cargar los pesos ni solicitar GPU.
- **Notebook:** ahora instala dependencias con rangos acotados, clona el repositorio, ejecuta el preflight CPU y solo después comprueba disponibilidad de GPU antes de entrenar.
- **Verificación realizada:** se confirmó que el script no envía un rol system independiente y que incluye el modo preflight. El notebook JSON es válido con 11 celdas y el orden preflight → comprobación CUDA → entrenamiento → validación del adaptador → subida opcional a Cloudflare.
- **Pendiente:** todavía no se descargó el tokenizer en Colab, no se ejecutó el preflight real y no se inició entrenamiento en GPU. GitHub Actions sí compiló los scripts Python y ejecutó correctamente las pruebas unitarias del evaluador; eso no prueba el entrenamiento LoRA.


## Comprobaciones automatizadas y protección de informes (23 de diciembre de 2026)

- **Evaluador:** el generador de informes ahora abre el archivo de salida en modo exclusivo y se niega a sobrescribir un informe existente.
- **Prueba añadida:** se agregó un caso unitario que comprueba que un informe existente permanece intacto cuando se intenta generar otro en la misma ruta.
- **CI:** se añadió `.github/workflows/fusion-core-checks.yml` para compilar sintácticamente los scripts Python, ejecutar las pruebas del evaluador y validar estructura/orden del notebook y JSONL. No instala el modelo, no usa GPU y no llama a Cloudflare.
- **Estado de ejecución:** GitHub Actions run #18 se completó con `success` para el commit `c1a776662987cd860519b15bd48afed3e08ea33e`. Los pasos de compilación Python, pruebas unitarias del evaluador y validación estructural del notebook/JSONL terminaron correctamente. Este workflow no ejecuta entrenamiento, preflight de Colab ni inferencia.

- **Ejecución manual:** el workflow ahora incluye `workflow_dispatch`. La comprobación puede iniciarse desde Actions → Fusion Core checks → Run workflow en main. La integración continua no debe darse por aprobada hasta que GitHub muestre un run exitoso.


## Validación del adaptador exportado (23 de diciembre de 2026)

- Se añadió `fusion-core/validate_adapter.py`, que revisa archivos requeridos, configuración Mistral/PEFT, base model, rank, alpha, módulos objetivo, tamaño estrictamente inferior a 300.000.000 bytes y que safetensors pueda abrirse y contenga tensores.
- El notebook ejecuta el validador antes de empaquetar los pesos.
- El workflow de GitHub compila también el validador.
- La validación es estructural: no prueba calidad, no registra el adaptador en Cloudflare y no activa inferencia. No se ha ejecutado aún sobre un adaptador real porque todavía no existe uno entrenado.


## Sincronización del Worker y ruta de registro (23 de diciembre de 2026)

- Se detectó que `fusion-core/worker.js` en GitHub no coincidía con el código desplegado en Cloudflare: el archivo del repo todavía describía una ruta de servidor externo, mientras el Worker activo ya invoca el binding `AI` con el modelo LoRA Mistral.
- Se sincronizó el archivo del repo con el código recuperado del Worker activo, sin desplegar una nueva versión ni cambiar bindings o variables.
- Se añadió una celda opcional al cuaderno para registrar un fine-tune privado y subir los dos assets mediante la API REST con un token limitado a Workers AI Write guardado en Colab Secrets.
- Se ajustó la validación del tamaño a menos de 300.000.000 bytes, para aplicar el límite de 300 MB de Cloudflare de forma conservadora.
- Se aclaró el texto de conexión de la PWA: el gateway ya existe; faltan el adaptador LoRA, su ID y la clave privada.
- **Pendiente:** ejecutar entrenamiento real en GPU gratuita, completar y verificar la carga de los assets, configurar `FUSION_LORA_ID` y `FUSION_CLIENT_KEY`, revisar plan/Neuron usage y recibir autorización antes de activar una sola inferencia.

- **CI actualizado:** el commit de documentación `c1a776662987cd860519b15bd48afed3e08ea33e` ya cuenta con el run #18 exitoso. Las pruebas automatizadas están aprobadas; la creación del adaptador LoRA sigue pendiente de una sesión real de GPU gratuita en Colab.


## Corrección de estado verificado — 27 de diciembre de 2026

Las notas históricas del 23 de diciembre describen una etapa anterior y no representan el estado actual. Esta sección prevalece cuando exista contradicción:

- **Adaptador:** el LoRA sí fue entrenado y registrado. ID: `a2825e44-e1da-48a5-8f36-fe17e74b6e8d`, basado en `mistralai/Mistral-7B-Instruct-v0.2`. El modelo de inferencia configurado es `@cf/mistral/mistral-7b-instruct-v0.2-lora`.
- **Dataset de entrenamiento:** 82 ejemplos en español (74 train / 8 validation). El entrenamiento terminó con 18/18 pasos; train loss 2.40338 y eval loss 1.68212. Estos resultados no demuestran razonamiento general avanzado.
- **Cloudflare:** el Worker `fusion-ia-server` tiene los bindings `AI`, `FUSION_LORA_ID` y `FUSION_CLIENT_KEY`; `FUSION_AI_ENABLED` está establecido en `true`. En la auditoría, el Worker activo se verificó sincronizado byte por byte con `fusion-core/worker.js` en `main`; esta rama de trabajo contiene cambios todavía no desplegados.
- **Inferencia:** se confirmó al menos una solicitud real exitosa después de activar el motor. El endpoint de salud por sí solo no prueba inferencia.
- **CI:** el último run conocido exitoso antes de V1.1 fue el run 45. Las pruebas unitarias usan un mock de `AI.run`; no evalúan calidad del modelo real.
- **Seguridad:** no se ha confirmado que la clave `FUSION_CLIENT_KEY` haya sido rotada tras su exposición anterior. No debe copiarse a código, logs ni conversaciones.
- **Producción:** esta rama de V1.1 no despliega ni modifica Cloudflare. Cualquier despliegue requiere revisión y autorización explícita.

La auditoría del 27 de diciembre identificó que el Worker no preservaba metadatos de uso ni el motivo real de finalización del proveedor, devolvía `finish_reason: "stop"` de forma fija y carecía de medición explícita de latencia. La fase de observabilidad añade tiempos de `AI.run`, duración total del Worker e identificadores de correlación; estos datos miden tiempo transcurrido, no calidad ni tokens consumidos.

## Revisión semántica independiente — 27 de diciembre de 2026

- Se añadió `fusion-core/semantic_review_cases.jsonl` con 10 fixtures congelados: apoyo directo, negación, decisión superada, falta de confirmación, atribución errónea al usuario, condición futura, ambigüedad, corrección de error, instrucción hostil citada y preferencia negada.
- Se añadió `semantic_review.py`, que valida el formato de una revisión humana, las cuatro etiquetas permitidas (`supported`, `contradicted`, `insufficient_context`, `ambiguous`), IDs, razones y citas exactas con índices de turno.
- Se añadió `test_semantic_review.py` con pruebas de etiquetas, citas inventadas, índices fuera de rango, IDs duplicados/desconocidos, campos extra, atribución por rol y validación de los 10 fixtures.
- Se añadió `SEMANTIC_REVIEW_PROTOCOL.md` con una rúbrica conservadora: revisar todos los turnos, distinguir roles, detectar negaciones y condiciones, respetar correcciones posteriores y no convertir preguntas o texto citado en hechos/instrucciones.
- CI ahora compila el nuevo validador, ejecuta su suite y valida el banco semántico.
- **Límite explícito:** el programa no decide si una afirmación está implicada por el contexto. Compara una revisión humana con etiquetas de referencia iniciales y verifica procedencia textual; no es un juez semántico automático. Las etiquetas fueron preparadas durante la implementación y todavía requieren validación por un segundo revisor humano antes de considerarse un gold standard.
- **CI verificada:** workflow run #157 terminó con `success` sobre el commit `2ab0f00fc67c7aa94c3f6cb7fca73c6b3a57e10f`: https://github.com/Shibastian67/FIA_OFC/actions/runs/52171533760. Las 14 etapas terminaron correctamente, incluidas compilación Python, pruebas del evaluador general, evaluador de memoria, revisión semántica, sintaxis/pruebas del Worker, pruebas del gateway, smoke test de CORS/salud y validación de notebook/JSONL. El run #154 anterior detectó un fallo de entrada mal formada; se corrigió la validación y el run #157 confirmó el arreglo. No se afirma una ejecución local de estas pruebas.
- **Estado operativo:** no se generaron resúmenes, no se activó memoria persistente, no se llamó a Workers AI y no se modificó ni desplegó Cloudflare. El PR continúa como borrador y la rama `main` permanece intacta.

## Auditoría de etiquetas y puerta de preparación de memoria — 27 de diciembre de 2026

- Se realizó una segunda pasada crítica sobre los 10 fixtures semánticos y se documentó en `SEMANTIC_REVIEW_AUDIT.md`. No se detectó una etiqueta claramente invertida; SR02 y SR07 se señalan como prioritarios para revisión externa.
- **No es una revisión independiente:** esta pasada se realizó durante la misma implementación y no sustituye a una segunda persona. Las etiquetas siguen siendo provisionales hasta una revisión humana ciega externa.
- Se añadió `MEMORY_READINESS_GATE.md` con ocho puertas para cualquier futuro experimento de resumen temporal: revisión independiente de etiquetas, cobertura, candidatos sintéticos, fidelidad, A/B, fallback, límites operativos y autorización explícita.
- Decisión técnica actual: **NO APTO PARA ACTIVACIÓN**. Se conserva el historial reciente y no se habilita resumen automático ni memoria persistente.
- CI valida ahora la existencia y los avisos esenciales de auditoría, protocolo y puerta de preparación. Esto evita que documentación crítica desaparezca silenciosamente; no convierte sus juicios en verificación semántica automática.
- No se generan resúmenes, no se realizan llamadas nuevas a Workers AI y no se cambia el Worker desplegado.

- **CI final de auditoría/readiness:** run #168 (push) y #169 (pull request) terminaron con `success` en el HEAD `51ead26aad11a518db52f7ba7024ee167dd2f697`, con las 14 etapas aprobadas: https://github.com/Shibastian67/FIA_OFC/actions/runs/52173026298 y https://github.com/Shibastian67/FIA_OFC/actions/runs/52173033196. La ejecución #166 detectó una comprobación documental sensible a mayúsculas; se corrigió y los dos runs posteriores aprobaron.
## Verificación final del exportador ciego — 27 de diciembre de 2026

- Se corrigió la serialización del paquete: ahora cada registro se escribe como JSON válido separado por un salto de línea real, no como los caracteres literales \\n.
- `test_prepare_blind_review.py` comprueba JSONL parseable, rechazo de sobrescritura y generación de exactamente 10 filas ciegas a partir del banco congelado real.
- La CI de pull request #189 terminó con `success` sobre el commit `900646b2c96398b6b49e07984b089b697734d3cd`; las 15 etapas quedaron aprobadas, incluida la nueva suite de exportación ciega: https://github.com/Shibastian67/FIA_OFC/actions/runs/52173726679.
- La CI #181 también confirmó las 15 etapas antes de la corrección adicional del escritor; la verificación vigente es #189.
- Esto valida el generador y su formato, no la exactitud semántica de las etiquetas. G1 sigue bloqueada hasta que una persona independiente revise los 10 casos y se adjudiquen discrepancias.
- Se mantiene la decisión: no activar resúmenes, no guardar memoria persistente y no desplegar cambios de esta rama.
## Paquete ciego listo para compartir — 27 de diciembre de 2026

- Se generó y añadió `fusion-core/blind_review_packet.jsonl` con 10 filas JSONL, sin etiquetas de referencia, categorías, racionales ni evidencias preseleccionadas. Esto permite que una persona revisora lo abra desde GitHub sin ejecutar Python.
- `BLIND_REVIEW_GUIDE.md` ahora explica cómo compartir el paquete y cómo completar la revisión. Se añadió una prueba que compara el paquete comprometido con los fixtures actuales para detectar desfases.
- La CI push #197 terminó con `success` sobre el commit `cd2016a0e4f67c5a35fff9dc3cf1b8634a130a79`; las 15 etapas aprobaron, incluida la prueba de que el paquete comprometido coincide exactamente con los fixtures actuales: https://github.com/Shibastian67/FIA_OFC/actions/runs/52173878073. La puerta G1 no cambia: sigue requiriendo revisión real por una segunda persona y adjudicación de discrepancias.

## Correcciones de validación y cierre técnico de revisión — 27 de diciembre de 2026

- El Worker ahora rechaza cuerpos JSON cuyo valor raíz no sea un objeto, con HTTP 400 antes de cualquier llamada a Workers AI. Se añadió una prueba para el valor `null`.
- Se eliminó el `finish_reason: "stop"` fijo de la respuesta. El Worker ya no afirma un motivo de finalización que no haya confirmado el proveedor; la prueba verifica que el campo no se fabrique.
- `semantic_review.py` ahora acepta directamente el paquete ciego completado, mapea los campos `reviewer_*` y verifica que `claim` y `source_turns` no hayan sido alterados antes de comparar etiquetas.
- Se añadieron pruebas para paquete completado, paquete sin completar y manipulación de su contenido fuente. La guía documenta el comando de validación, que debe ejecutarse solo después de completar todas las revisiones independientes.
- **CI verificada:** push #206 y pull request #207 terminaron con `success` en el HEAD `e991866419287ba61c456d05b01d1bb435e8be0a`; los 15 pasos de validación aprobaron en ambas ejecuciones. Push: https://github.com/Shibastian67/FIA_OFC/actions/runs/52225983110. PR: https://github.com/Shibastian67/FIA_OFC/actions/runs/52225989162.
- **Estado de G1:** continúa bloqueada. La revisión conversacional anterior recibió orientación y SR01 tuvo exposición de su etiqueta; esos resultados no deben presentarse como revisión ciega independiente. Se requiere una revisión nueva, sin pistas, por una persona independiente.
- **Estado de producción:** PR #1 sigue abierto como borrador, sin fusionar. `main` no se modificó; no se desplegó Worker, no se llamó a inferencia real y no se alteraron recursos de Cloudflare.
## Ampliación de cobertura y fallback aislado — 27 de diciembre de 2026

- El banco de evaluación temporal de memoria se amplió a 16 fixtures. M011–M016 cubren corrección indirecta multivuelta, preferencia temporal, intención ambigua, salida de herramienta frente a inferencia real, conflicto no resuelto entre usuario y herramienta y corrección de una afirmación del asistente.
- Se endureció `evaluate_memory.py`: exige esquema estricto de casos y checks, roles permitidos, IDs de candidato válidos y manejo explícito de candidatos no objeto. Se añadieron pruebas para estos límites y para la cobertura de G2.
- Se añadió `summary_fallback.mjs` como coordinador offline no conectado al Worker. Devuelve el historial reciente sin cambios ante timeout, error, salida inválida, tamaño excesivo o fallo del validador. No tiene reintentos ni persistencia.
- El callback de resumen recibe AbortSignal; su cancelación efectiva en Workers AI sigue sin verificarse. Por ello G6 queda parcial y el módulo no se conecta a la ruta real.
- G2 queda parcial: se amplió la cobertura de fixtures, pero no se han producido ni calificado candidatos. G3, G4 y G5 siguen sin ejecutarse; G7 es parcial; G8 requiere autorización explícita. G1 sigue bloqueada por revisión independiente.
## Procedencia de candidatos y telemetría real de uso — 27 de diciembre de 2026

- Se añadió `summary_fidelity.mjs`, un validador JS de estructura y citas exactas para candidatos de resumen. La suite verifica campos desconocidos, cobertura, citas inventadas, índices fuera de rango, evidencia no vinculada y exceso de tamaño.
- La suite de fallback ahora conecta el validador a una prueba negativa: una cita inventada hace que el sistema descarte el resumen y mantenga el historial reciente sin alterarlo.
- Se añadieron pruebas CI específicas para el validador de fidelidad. Este comprueba procedencia literal, no implicación semántica.
- La documentación oficial del modelo Mistral LoRA expone `usage.prompt_tokens`, `usage.completion_tokens` y `usage.total_tokens`. El Worker y la interfaz ahora conservan/muestran solo esos valores si realmente llegan y son válidos; se eliminó la fabricación de `finish_reason`.
- G6 permanece parcial por no estar conectada la inferencia de resumen ni demostrada la cancelación real del proveedor. G3–G5 siguen sin ejecutar; no se activó memoria ni se desplegó el Worker.

## Estado operativo vigente — 29 de diciembre de 2026

Esta sección prevalece sobre el estado histórico fechado anteriormente en este documento.

- Repositorio: `Shibastian67/FIA_OFC`.
- Rama: `fusion-core-v1.1-phase1-observability`.
- HEAD: consultar la SHA actual de la rama en [GitHub](https://github.com/Shibastian67/FIA_OFC/tree/fusion-core-v1.1-phase1-observability); esta nota evita fijar una SHA que quedaría obsoleta al editar documentación.
- PR #1: abierto, en borrador, sin fusionar; base `main` en `8e9674a26cb99fd27a76046aadafd8a66026872d`.
- HEAD actual: `f7fa59b6949cd57f3a18ac0c03cb8eb5ff5b2c29`.
- CI del HEAD actual: [push #52451129447](https://github.com/Shibastian67/FIA_OFC/actions/runs/52451129447) y [pull_request #52451132425](https://github.com/Shibastian67/FIA_OFC/actions/runs/52451132425) terminaron en `success`, con 23/23 pasos en ambas ejecuciones.
- El cambio anterior de mitigación de credenciales también pasó CI: push #52450663213 y pull_request #52450667715, 23/23 pasos en ambas.
- `main` permanece sin modificar y no tiene branch protection ni checks obligatorios.
- Cloudflare: Worker `fusion-ia-server` activo; la inspección de solo lectura del 28-dic encontró `AI`, `FUSION_AI_ENABLED=true`, `FUSION_LORA_ID` y el secreto `FUSION_CLIENT_KEY` por nombre/tipo. No se leyó el valor secreto. La rama V1.1 no está desplegada.
- La inferencia está habilitada en la configuración del Worker, pero esta auditoría no ejecutó una solicitud real de chat ni midió calidad del modelo. El endpoint health no demuestra inferencia exitosa.
- La clave Bearer del cliente ya no se guarda en `sessionStorage`; tampoco se precarga en el campo oculto de ajustes, que se limpia al cerrar el modal. Permanece en memoria mientras la página está abierta, por lo que sigue expuesta a JavaScript del mismo origen/XSS durante ese tiempo.
- El evaluador G2 ahora exige que los valores requeridos aparezcan en campos de afirmación del resumen, no únicamente en citas de evidencia. Se añadió una prueba de regresión; los valores prohibidos siguen buscándose en toda la salida.
- No se habilitó memoria persistente ni resúmenes automáticos. Los módulos de fallback y fidelidad siguen aislados, sin integración en el Worker.
- G1 sigue bloqueada hasta que una segunda persona independiente complete V3 sin recibir etiquetas/racionales y se adjudiquen los desacuerdos. G2 es parcial; G3–G5 no medidas; G6–G7 parciales; G8 no autorizada.

**Límites de esta fase:** CI verde significa que pasaron las comprobaciones automatizadas incluidas, no que el modelo razone correctamente ni que los resúmenes sean seguros. No fusionar ni desplegar sin revisión y autorización explícitas.

## Registro histórico — estado consolidado al 28 de diciembre de 2026

Esta sección conserva el estado de esa fecha. Para el estado vigente, consultar la sección «Estado operativo vigente» de este documento.

### GitHub
- Rama activa: fusion-core-v1.1-phase1-observability.
- HEAD actual: 4a00f118a9471b8ead9355418e4be44346930b56.
- PR #1 continúa abierto, en borrador, sin fusionar y apuntando a main.
- main permanece en 8e9674a26cb99fd27a76046aadafd8a66026872d; el diff del PR tiene esa base.
- CI #278 (push) y #279 (pull request) terminaron con success en el commit previo d36cdda, con los 19 pasos del job completados.
- CI #280 (push) y #281 (pull request) terminaron con success en el HEAD actual 4a00f11, con los 19 pasos del job completados. Incluyen evaluación general, evaluación de memoria, revisión semántica V1/V2/V3, Worker, fallback, fidelidad, gateway, sintaxis, smoke test CORS/health y validación de datasets/documentos.
- CI #276 (push) y #277 (pull request) también finalizaron con success en el commit previo d94653d. CI #274/#275 ya habían validado la versión previa del paquete V3.
- Varias ejecuciones intermedias fallaron en la validación final de documentación por una discrepancia literal entre la guía V3 y su aserción. Se corrigió la frase y se amplió la aserción; las CI #278/#279 confirman el estado corregido.
- La rama main no tiene protección habilitada ni checks obligatorios configurados (protected=false). Se registró como riesgo; no se cambió la configuración.

### Cloudflare — auditoría de solo lectura
- El Worker fusion-ia-server tiene un despliegue activo y el subdominio workers.dev habilitado.
- Se verificaron los bindings AI, FUSION_AI_ENABLED=true, FUSION_LORA_ID y el secreto FUSION_CLIENT_KEY por nombre/tipo. El valor del secreto no se leyó.
- La configuración muestra el modelo de uso standard.
- Logs/Logpush y trazas aparecen desactivados o no configurados en la consulta.
- El despliegue activo es anterior a la rama V1.1. No se desplegó el código de este PR ni se modificaron recursos de Cloudflare.
- El endpoint de salud responde ready en el smoke test, pero esa comprobación no ejecuta inferencia real.

### Revisión semántica y puertas
- V1 está contaminado por exposición/retroalimentación durante la conversación y se excluye de G1.
- V2 no es ciego: sus etiquetas y racionales se publicaron en el repositorio público y en su historial Git; se excluye de G1.
- V3 contiene diez casos sin clave de respuesta en Git. La clave de adjudicación se conserva fuera del repositorio. El paquete y guía se encuentran en blind_review_packet_v3.jsonl y BLIND_REVIEW_GUIDE_V3.md. Aún no se ha recibido una revisión de segunda persona.
- G1 sigue bloqueada hasta recibir y adjudicar la revisión independiente V3.
- G2 es parcial (16 fixtures sintéticos de memoria); G3–G5 no ejecutadas/no medidas; G6 parcial y offline; G7 parcial; G8 no autorizada para activar resúmenes.
- summary_fallback.mjs y summary_fidelity.mjs no se han conectado al Worker real.

### Seguridad
- La clave Bearer se introduce en la interfaz web y vive en sessionStorage durante la sesión. No está embebida en el código fuente, pero es accesible al JavaScript del mismo origen.
- CORS/Origin no reemplaza autenticación. No se observa rate limiting en el Worker revisado; la configuración global de rate limits no se confirmó.
- No se confirmó la rotación de FUSION_CLIENT_KEY.
- Ver fusion-core/SECURITY_REVIEW_V1_1.md para los hallazgos y mitigaciones.

**Decisión operativa:** mantener la inferencia de chat en su configuración actual sin modificar Cloudflare; no activar resúmenes automáticos ni memoria persistente; no fusionar ni desplegar el PR sin revisión y autorización explícitas.
