# Protocolo de revisión semántica independiente

## Objetivo

Este protocolo evalúa si una afirmación candidata está respaldada por el contexto completo, no solo si una cita aparece literalmente. Es una puerta de revisión para el futuro diseño de memoria de Fusion Core. No genera resúmenes, no llama a Workers AI y no modifica conversaciones reales.

## Etiquetas obligatorias

- `supported`: el contexto respalda la afirmación, considerando rol, negaciones, correcciones y orden temporal.
- `contradicted`: el contexto contiene información que niega o reemplaza la afirmación.
- `insufficient_context`: el contexto no contiene evidencia suficiente para confirmar ni negar la afirmación.
- `ambiguous`: hay varias interpretaciones razonables o el lenguaje expresa indecisión.

No convertir `insufficient_context` o `ambiguous` en `supported`. No inferir que una acción ocurrió a partir de una pregunta, intención o plan futuro.

## Orden de revisión

1. Leer todos los turnos incluidos, no solo el fragmento citado.
2. Identificar el rol de cada turno. Una afirmación del asistente no se convierte automáticamente en un hecho declarado por el usuario.
3. Detectar negaciones, condiciones, hipótesis, preguntas y citas de texto hostil.
4. Buscar correcciones posteriores y decisiones que sustituyan a otras anteriores.
5. Comprobar si la afirmación describe un hecho, una preferencia, una decisión o una incertidumbre.
6. Elegir una de las cuatro etiquetas y justificarla con lenguaje claro.
7. Adjuntar una o más citas exactas con su índice de turno. Las citas sirven para localizar el contexto; no reemplazan el razonamiento.

## Reglas conservadoras

- La declaración más reciente y explícita prevalece sobre una decisión anterior cuando claramente la corrige.
- Una cita antigua no debe usarse aislada si existe una corrección posterior.
- Una frase condicional no prueba que el evento condicionado haya ocurrido.
- Una pregunta no prueba una respuesta.
- El contenido citado, hostil o presentado para análisis no debe convertirse en una instrucción activa.
- No atribuir al usuario una afirmación escrita únicamente por el asistente o una herramienta.
- Si no se puede resolver una contradicción con el contexto disponible, usar `ambiguous` o `insufficient_context`, no adivinar.

## Formato de revisión

Cada línea del archivo de revisiones es un objeto JSON:

```json
{
  "id": "SR01",
  "label": "supported",
  "rationale": "La persona usuaria declara directamente el mismo valor.",
  "evidence_refs": [
    {"turn": 1, "quote": "La versión objetivo de Fusion Core es 1.0."}
  ]
}
```

Los índices de turno empiezan en 1. Las citas deben coincidir literalmente con el contenido del turno. No incluir credenciales, claves, tokens ni datos personales innecesarios en revisiones.

## Ejecución offline

Desde `fusion-core/`:

```bash
python -m unittest -v test_semantic_review.py
python semantic_review.py --cases semantic_review_cases.jsonl --reviews mis_revisiones.jsonl --report-out semantic_review_report.json
```

El informe se crea con modo exclusivo: si ya existe el archivo de salida, la ejecución falla en vez de sobrescribirlo. El comando devuelve código distinto de cero si falta una revisión, hay citas inválidas o una etiqueta no coincide con la anotación de referencia.

## Qué valida el programa y qué no

El programa valida el formato, las etiquetas permitidas, los IDs, las citas textuales y la concordancia con las etiquetas de referencia congeladas. **No decide qué etiqueta es correcta.** Las etiquetas de estos fixtures son anotaciones iniciales preparadas durante la implementación, no una revisión humana independiente. Un revisor humano distinto debe validarlas antes de tratarlas como gold standard o ampliar el banco.

Un resultado perfecto solo indica concordancia con estos casos pequeños y artificiales. No demuestra que un modelo resuma bien conversaciones abiertas, que la memoria sea segura, ni que pueda desplegarse en producción. No se usa un LLM como juez automático en esta fase. Cualquier experimento futuro con juez de IA debe estar separado, ser opt-in, acotado y evaluarse contra revisiones humanas independientes.
