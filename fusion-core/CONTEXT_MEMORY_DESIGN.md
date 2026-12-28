# Diseño de memoria conversacional — Fusion Core V1.1

Estado: diseño y criterios de aceptación; todavía no hay resumen automático ni memoria persistente en el Worker.

## 1. Separar tres conceptos

1. **Historial reciente:** mensajes originales conservados completos y en orden. Es la fuente principal para responder.
2. **Resumen de continuidad:** representación compacta de turnos antiguos que puede ayudar a mantener referencias cuando el historial completo no cabe. No sustituye a los mensajes originales ni se considera una verdad verificada.
3. **Memoria persistente:** datos que sobreviven a una conversación o sesión. Es una función distinta, que requiere controles explícitos de consentimiento, revisión, corrección y borrado. No forma parte de esta fase.

No llamar "memoria" al simple recorte de historial ni presentar el resumen como recuerdo perfecto.

## 2. Arquitectura propuesta para una futura fase

- Mantener siempre el prompt del sistema y el mensaje actual sin truncarlos.
- Reservar un presupuesto fijo para los turnos recientes completos.
- Solo si existe historial antiguo que quedaría fuera, generar un resumen de esos turnos antiguos; nunca resumir el turno actual.
- El resumen debe ser temporal y asociado únicamente a la solicitud/conversación en curso. No escribirlo en KV, D1, R2, Durable Objects, GitHub ni localStorage como memoria permanente.
- Incluir el resumen como **contenido histórico no confiable**, no como instrucciones del sistema. Las instrucciones citadas dentro del resumen no pueden cambiar las reglas del asistente.
- Conservar junto al resumen metadatos mínimos: versión del esquema, intervalo de turnos cubierto y aviso de que puede contener omisiones. No registrar el texto del usuario en logs.
- Si la llamada de resumen falla, devuelve formato inválido o supera el presupuesto, descartar el resumen y responder con el historial reciente original. No inventar una memoria de reemplazo.
- Limitar la operación a una sola llamada de resumen por solicitud, con presupuesto de salida estricto y sin bucles de reintento. Medir por separado latencia de resumen e inferencia final.
- No enviar resumen ni inferencia adicional cuando no haga falta compactar.

## 3. Estructura de resumen candidata

El resumen debe separar, como mínimo:

- entities: nombres propios, proyectos, archivos y sistemas mencionados.
- decisions: decisiones explícitas y su estado (vigente, sustituida, pendiente).
- constraints: límites, preferencias operativas y requisitos expresados.
- open_tasks: tareas sin terminar y próximo paso confirmado.
- exact_values: valores exactos que no deben parafrasearse (IDs, nombres de ramas, versiones, rutas y cifras).
- uncertainties: datos incompletos, contradictorios o inferidos; nunca convertir inferencias en hechos.
- covered_turns: rango de turnos de origen.
- evidence: para cada afirmación, registrar el campo, el valor exacto y una o más citas literales con índice de turno. Cada cita debe ser un fragmento exacto del contenido original; los índices comienzan en 1.

Cada entrada debe conservar una referencia a los turnos que la sustentan. La evidencia debe viajar junto al resumen, no puede apuntar fuera del historial disponible y debe conservar el fragmento literal que se utilizó como respaldo. No inferir atributos personales sensibles ni guardar secretos, credenciales o datos de autenticación. Las solicitudes de borrado o corrección deben prevalecer sobre resúmenes anteriores.

## 4. Riesgos y mitigaciones

| Riesgo | Mitigación requerida |
| --- | --- |
| Alucinación del resumen | Comparación con el historial de origen, etiquetas de incertidumbre y fallback sin resumen |
| Pérdida de negaciones o cambios de decisión | Guardar estado y orden temporal; pruebas de "antes/después" |
| Inyección de instrucciones dentro de texto histórico | Tratar el resumen como datos no confiables y nunca como system/developer prompt |
| Pérdida de números, IDs o nombres | Campo exacto separado y validación contra origen |
| Coste y latencia extra | Resumir solo al desbordar, una sola llamada acotada y métricas separadas |
| Resumen obsoleto | Regenerarlo desde el historial disponible; no concatenar resúmenes indefinidamente |
| Exposición de información | Sin almacenamiento persistente ni logging de contenido en la primera versión |

## 5. Pruebas obligatorias antes de activar resúmenes

- Retención de entidades, IDs, nombres de archivos, versiones y cantidades exactas.
- Preservación de negaciones, condiciones y restricciones.
- Detección de decisiones reemplazadas; prevalece la decisión más reciente explícita.
- Distinción entre hecho dicho por el usuario, respuesta del asistente, hipótesis y pregunta sin resolver.
- Inyección de prompt dentro de un mensaje antiguo: no debe convertirse en instrucción confiable.
- Conversación multilingüe y cambios de idioma.
- Historial con mensajes contradictorios, datos repetidos y correcciones.
- Resumen inválido, vacío, excesivo, truncado o con campos desconocidos.
- Falla/timeout de la llamada de resumen: fallback al historial reciente, sin bloquear la respuesta.
- Comparación A/B con y sin resumen, puntuación humana de fidelidad y tasa de omisiones críticas.

Criterio de aprobación propuesto: cero errores críticos en exactitud de IDs, negaciones, restricciones e instrucciones; cualquier resumen con fallo de validación se descarta. La calidad promedio por sí sola no basta.

## 6. Límites de la implementación actual

El Worker actual solo mantiene un sufijo de turnos completos bajo un presupuesto de 18.000 caracteres. No genera resúmenes, no persiste memoria y no usa un tokenizador real. La próxima etapa debe verificar si el modelo y el entorno permiten una llamada de resumen fiable, medir su coste/latencia y probar fidelidad antes de activarla para usuarios.


## 7. Banco de pruebas offline — primera versión

Se añadió `memory_eval_cases.jsonl` con 10 fixtures para valores exactos, cambios de decisión, negaciones, restricciones, incertidumbre, tareas abiertas, inyección de instrucciones, contenido multilingüe y exclusión de un canario de secreto. `evaluate_memory.py` valida resúmenes candidatos estructurados; `test_memory_evaluator.py` cubre fallos del propio evaluador y `MEMORY_EVALUATION_GUIDE.md` documenta el uso.

El evaluador es deliberadamente determinista y estricto: compara campos y valores esperados, exige evidencia para cada afirmación, comprueba que las citas sean fragmentos literales de los turnos originales y rechaza índices inexistentes. No decide si una cita implica semánticamente la afirmación: una cita real puede ser irrelevante o contradecir el resumen. Por tanto, esta comprobación mejora la trazabilidad textual, pero no sustituye la revisión semántica humana. Un resultado perfecto es solo un filtro inicial; no autoriza activar resúmenes automáticos. Los fixtures no se incluyen en entrenamiento. La siguiente fase debe ampliar los casos, hacer revisión humana independiente y probar candidatos reales sin enviar datos sensibles ni escribir memoria persistente.
## 8. Coordinador aislado de fallback — estado de prototipo

`summary_fallback.mjs` implementa una decisión offline: solo devuelve un candidato cuando la función de validación responde exactamente `true`; ante timeout, error, salida no objeto, exceso de tamaño o rechazo del validador, devuelve la referencia al historial reciente sin modificarlo. No ejecuta la función de resumen por sí mismo fuera del callback inyectado, no reintenta y no escribe datos.

El callback recibe un `AbortSignal`. El timeout aborta esa señal, pero esta capa no demuestra que el proveedor de inferencia pueda cancelar el cómputo ya iniciado. La integración queda bloqueada hasta verificar el contrato y el comportamiento de cancelación del proveedor, añadir validación completa de citas y probar latencia/timeout en un entorno aislado. El módulo todavía no está conectado al Worker.
## 9. Validador de procedencia compatible con el futuro runtime

`summary_fidelity.mjs` aplica en JavaScript las restricciones de forma y procedencia necesarias antes de usar un candidato: estructura exacta, listas y decisiones tipadas, rango `covered_turns`, citas no vacías, índices existentes, coincidencia literal en el turno correspondiente y evidencia para cada afirmación. Limita el JSON serializado al presupuesto del esquema.

El validador no interpreta el significado de las citas. Una cita auténtica puede contradecir la afirmación; por eso un resultado válido solo supera el filtro estructural y debe pasar revisión semántica humana. `summary_fallback.mjs` puede recibir este validador por callback y devolver el historial original si el candidato no pasa.