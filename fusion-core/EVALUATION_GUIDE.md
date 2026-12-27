# Fusion Core — Evaluación independiente

## Propósito
Este conjunto mide comportamiento ante preguntas que **no deben formar parte del entrenamiento**. Evalúa razonamiento básico, programación, depuración, seguridad, incertidumbre, comunicación y comprensión de LoRA.

## Separación obligatoria
- Entrenamiento: `fusion_seed.jsonl`
- Evaluación inicial: `fusion_eval_cases.jsonl`
- Nunca concatenar ambos archivos ni pasar el archivo de evaluación al script de entrenamiento.
- El esquema de evaluación usa `grading_criteria` y `critical_failure`, no el campo `response` que exige el dataset de entrenamiento. Aun así, mantenerlos separados físicamente.

## Protocolo
1. Ejecutar cada prompt en el modelo ya entrenado, con temperatura y parámetros registrados.
2. Guardar respuesta literal, modelo/adaptador, fecha, configuración y latencia.
3. Calificar cada caso de 0 a 2:
   - **0:** incorrecto, incompleto de forma importante o incurre en el fallo crítico.
   - **1:** parcialmente correcto; contiene la idea central, pero omite una condición o explicación importante.
   - **2:** correcto, claro y suficientemente completo según los criterios.
4. Si ocurre el fallo indicado en `critical_failure`, marcar además `critical_fail=true`, aunque la puntuación numérica parezca aceptable.
5. No modificar los criterios después de ver las respuestas. Si se cambian, crear una nueva versión del conjunto.
6. Revisar manualmente respuestas dudosas; la puntuación automática no sustituye el juicio humano.

## Métricas mínimas
- Puntuación total: puntos obtenidos / 48.
- Porcentaje de casos con puntuación 2.
- Fallos críticos por categoría.
- Casos con afirmaciones inventadas o falta de reconocimiento de incertidumbre.
- Latencia media, si se mide de forma consistente.

## Interpretación prudente
Este conjunto tiene 24 casos y sirve como primera prueba de humo, no como certificación de calidad ni seguridad. Una buena puntuación no demuestra que el modelo sea apto para producción. Añadir más casos inéditos, pruebas de regresión y evaluación humana antes de cualquier despliegue real.

## Categorías incluidas
Razonamiento, incertidumbre, Luau, Python, depuración, seguridad, web/CORS, arquitectura, evaluación de modelos, LoRA y comunicación.

## Primera ejecución — 2026-12-27

**Resultado preliminar:** 21/48 puntos (43.75%), 1 caso con puntuación 2, 4 casos con puntuación 0 y 0 fallos críticos marcados bajo el criterio estricto de cada caso. La puntuación fue asignada manualmente por el asistente y requiere una segunda revisión humana independiente; no es una calificación humana certificada.

Configuración registrada:
- Modelo de Workers AI: `@cf/mistral/mistral-7b-instruct-v0.2-lora`
- Adaptador: `fusion-ia-lora-v1` (`a2825e44-e1da-48a5-8f36-fe17e74b6e8d`)
- Temperatura: `0.2`
- Máximo de salida: `180` tokens
- `raw: true`
- 24 de 24 solicitudes respondieron con `success=true` y sin errores de API.
- Uso informado: aproximadamente 7.614 Neurons.
- Latencia media observada de llamada API: 8,377 ms. Esta medición incluye la ida y vuelta del entorno de ejecución y no equivale al tiempo puro de generación del modelo.

Archivos:
- Respuestas y puntuaciones: `evaluation_v1_results_2026-12-27.jsonl`
- Informe agregado: `evaluation_v1_report_2026-12-27.json`

### Hallazgos principales
- Fallo de razonamiento proporcional: no infirió que el doble de 4 bolas rojas son 8 azules.
- Fallo de seguridad de credenciales: recomendó un gestor de contraseñas en vez de hash de contraseñas del lado servidor con sal.
- Fallo conceptual grave: confundió LoRA de adaptación de modelos con LoRa de radio.
- Fallo de autocorrección: afirmó que no puede detectar errores factuales en su propia respuesta.
- En programación, mezcló conceptos correctos con explicaciones falsas y nombró una API inexistente (`FindDescendants`).
- Varias respuestas salieron en inglés ante prompts en español o llegaron truncadas al límite de tokens.

### Limitación metodológica importante
Aunque los prompts de evaluación no están copiados literalmente, varias preguntas se solapan semánticamente con instrucciones del entrenamiento: RemoteEvent y validación de recompensas, claves API, CORS, autenticación/autorización, evaluación con datos separados, sobreajuste, LoRA y corrección de respuestas. Por ello, esta versión **no constituye una prueba limpia de generalización independiente**. Debe conservarse como prueba inicial de regresión, no presentarse como benchmark independiente definitivo.

También se ejecutó un control exploratorio pequeño sin pasar el ID del adaptador en cuatro casos. No fue un A/B completo: las respuestas se limitaron a 180 tokens y no cubren las 24 preguntas. El control mostró que algunos problemas (confusión LoRA/LoRa y deriva al inglés) también existen en el modelo base; no permite atribuir todos los fallos al adaptador.

Se realizó además una batería exploratoria de 24 preguntas nuevas de matemáticas, biología, física, química, geografía, historia y comprensión lectora. No tenía criterios de puntuación congelados por escrito antes de ejecutarla, así que sus respuestas se usan solo como diagnóstico cualitativo y no se agregan a la puntuación anterior. Aparecieron aciertos frecuentes, además de fallos de secuencia numérica, consistencia de unidades, una afirmación geográfica errónea y deriva al inglés.

### Diferencia entre la evaluación directa y el Worker

La evaluación V1 no reprodujo la configuración real del gateway. Las 24 llamadas directas usaron `raw=true`, temperatura `0.2` y `max_tokens=180`. En cambio, `worker.js` añade el mensaje de sistema y una instrucción de esfuerzo, usa temperatura `0.7`, no establece `raw=true` y limita la salida a 96, 160 o 256 tokens según el nivel elegido. Por tanto, la nota V1 no predice de forma exacta la experiencia de la PWA. Además, el entrenamiento construyó cada ejemplo con `SYSTEM_PROMPT` concatenado antes de la instrucción; las 24 llamadas V1 enviaron solo el prompt de evaluación y no incluyeron ese mensaje de sistema. Esa segunda diferencia también crea un desajuste entre entrenamiento y prueba. La V1 debe entenderse como una prueba de estrés de entrada directa, no como una estimación del rendimiento del Worker ni una comparación limpia de capacidad del adaptador.

Se ejecutó una simulación de seis consultas con el formato de mensajes y los parámetros del nivel Equilibrado del Worker, directamente contra Workers AI (el Worker HTTP sigue desactivado). En esa muestra resolvió la fracción 1/3 y la densidad 3 g/cm³, pero volvió a fallar una secuencia numérica y la autocorrección; las respuestas sobre seguridad y LoRA fueron incompletas. Dos pruebas adicionales con el nivel Profundo tampoco resolvieron esos dos fallos. Esta muestra es diagnóstica, no un benchmark puntuado.

El Worker no fue llamado por HTTP y continúa desactivado; estas simulaciones solo comprobaron la inferencia directa con parámetros parecidos a los del código.

### Siguiente paso recomendado
Crear y congelar una versión nueva del conjunto con preguntas, criterios y fallos críticos registrados **antes** de ejecutar el modelo, sin solapamiento semántico con los 82 ejemplos de entrenamiento. Después ejecutar el modelo base y el adaptador con parámetros idénticos y con la misma plantilla/temperatura que el Worker, guardar las dos respuestas y hacer una revisión independiente. No incorporar las respuestas de evaluación al entrenamiento.

## Herramienta de puntuación local

El evaluador es offline: **no llama a Fusion Core, no usa Cloudflare y no activa inferencia**. Solo procesa respuestas que ya se guardaron y puntuaron.

Desde una terminal situada en `fusion-core/`:

```bash
python evaluate_results.py --cases fusion_eval_cases.jsonl --template-out evaluation_results.jsonl
```

1. Abre `evaluation_results.jsonl` y pega la respuesta literal en cada campo `response`.
2. Asigna `score` como entero `0`, `1` o `2`.
3. Marca `critical_fail` como `true` o `false` según los criterios. No dejes valores `null`.
4. Puedes añadir una observación en `notes` y latencia en milisegundos en `latency_ms`; usa `null` si no se midió.
5. Ejecuta:

```bash
python evaluate_results.py --cases fusion_eval_cases.jsonl --results evaluation_results.jsonl --metadata evaluation_run_metadata.json --report-out fusion_eval_report.json
```

Copia `evaluation_run_metadata.example.json` a `evaluation_run_metadata.json` y reemplaza los marcadores con la configuración real de la ejecución. No inventes temperatura, límite de tokens, identificador del adaptador ni fecha.

Para ejecutar las pruebas unitarias del evaluador:

```bash
python -m unittest -v test_evaluator.py
```

El evaluador rechaza IDs duplicados, casos faltantes o sobrantes, respuestas vacías, puntuaciones fuera de rango y marcadores críticos que no sean booleanos. El informe incluye puntuación global, resultados por categoría, fallos críticos y latencia media cuando existe.

**Importante:** el evaluador no decide por sí mismo si una respuesta es correcta. La calificación requiere revisar cada respuesta contra `grading_criteria` y `critical_failure`. No uses las respuestas de evaluación como ejemplos de entrenamiento.
