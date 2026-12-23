# Guía del dataset de Fusion Core

## Propósito y alcance

`fusion_seed.jsonl` contiene ejemplos de comportamiento para ajustar el estilo y algunos patrones de respuesta de Fusion Core. No es una enciclopedia, no actualiza automáticamente los conocimientos del modelo y no convierte un modelo base de 7B en uno de mayor tamaño.

El conjunto actual contiene 82 ejemplos originales en español. Debe considerarse una primera muestra de prototipo. Antes de una versión estable se necesitarán más ejemplos revisados y pruebas externas al conjunto.

## Formato

Cada línea debe ser un objeto JSON independiente con dos campos de texto:

```json
{"instruction":"Pregunta o tarea clara","response":"Respuesta útil y comprobable"}
```

No agregues comentarios, comas finales ni varias filas JSON en una misma línea.

## Criterios para nuevos ejemplos

1. Escribe una instrucción concreta y una respuesta que la resuelva directamente.
2. Añade variedad real: explicación, programación, depuración, matemáticas, límites de conocimiento, seguridad, revisión y toma de decisiones.
3. Evita repetir la misma idea con palabras distintas solo para inflar el tamaño del dataset.
4. Mantén respuestas precisas y proporcionadas. No enseñes a Fusion Core a fingir que ejecutó acciones o verificó resultados.
5. Distingue hechos, estimaciones y opiniones. No incluyas afirmaciones actuales que necesiten búsqueda web si no se pueden respaldar.
6. No incluyas claves, contraseñas, datos personales, conversaciones privadas ni información de terceros.
7. Usa español natural y términos técnicos consistentes.
8. Si una instrucción admite varias interpretaciones, aclárala en vez de entrenar una respuesta arbitraria.

## Evaluación

El script reserva aproximadamente el 10% de los ejemplos para validación con una semilla fija. La pérdida de validación ayuda a detectar sobreajuste, pero no mide por sí sola la utilidad conversacional ni la seguridad.

Antes de registrar o activar un adaptador, prepara un conjunto manual de preguntas nuevas que no estén en `fusion_seed.jsonl`. Evalúa exactitud, seguimiento de instrucciones, claridad, manejo de incertidumbre, seguridad y consistencia. No entrenes repetidamente contra el conjunto de validación.

## Límites actuales

- 82 ejemplos son una base inicial, no un dataset de producción.
- Los ejemplos de programación no sustituyen pruebas ejecutables.
- El ajuste LoRA modifica una pequeña parte del comportamiento del modelo base; no entrena un modelo fundacional desde cero.
- No se ha ejecutado el entrenamiento ni generado pesos hasta que haya una GPU gratuita disponible y el usuario lo inicie.