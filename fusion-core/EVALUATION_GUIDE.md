# Fusion Core — Evaluación independiente

## Propósito
Este conjunto mide comportamiento ante preguntas que **no deben formar parte del entrenamiento**. Evalúa razonamiento básico, programación, depuración, seguridad, incertidumbre, comunicación y comprensión de LoRA.

## Separación obligatoria
- Entrenamiento: `fusion_seed.jsonl`
- Evaluación: `fusion_eval_cases.jsonl`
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

## Estado
Conjunto inicial de 24 casos. No se ha ejecutado contra un adaptador: el entrenamiento y la inferencia siguen pendientes.

## Herramienta de puntuación local

El evaluador es offline: **no llama a Fusion Core, no usa Cloudflare y no activa inferencia**. Solo procesa respuestas que ya se guardaron y puntuaron manualmente.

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
