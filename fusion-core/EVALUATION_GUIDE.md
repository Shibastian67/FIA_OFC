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
