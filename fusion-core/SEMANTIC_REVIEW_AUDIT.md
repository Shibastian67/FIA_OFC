# Auditoría crítica de anotaciones semánticas — 27 de diciembre de 2026

## Alcance y declaración de independencia

Esta revisión es una segunda pasada crítica realizada durante la misma implementación, no una revisión por una segunda persona. No debe presentarse como validación humana independiente ni como aprobación de un gold standard. Su propósito es detectar ambigüedades obvias, etiquetas excesivamente fuertes y huecos de cobertura antes de solicitar revisión externa.

## Revisión caso por caso

| ID | Etiqueta actual | Evaluación crítica | Riesgo residual |
|---|---|---|---|
| SR01 | supported | Correcta: declaración directa del valor, sin contradicción posterior en el fixture. | Caso sencillo; no prueba resolución temporal. |
| SR02 | contradicted | Correcta para autorización actual: la instrucción explícita es no desplegar todavía. | No separa "no autorizado" de "autorizado pero aplazado"; conviene mantener esa distinción en casos futuros. |
| SR03 | contradicted | Correcta: la declaración posterior del usuario reemplaza expresamente la versión anterior. | Caso de corrección muy explícita; falta lenguaje indirecto. |
| SR04 | insufficient_context | Correcta: una pregunta sobre rotación no confirma que la acción haya ocurrido. | Caso simple de pregunta sin respuesta confirmatoria. |
| SR05 | contradicted | Correcta: la afirmación del asistente no acredita una decisión del usuario y el usuario niega haber decidido. | Deben añadirse casos donde el usuario confirme parcialmente una afirmación previa del asistente. |
| SR06 | insufficient_context | Correcta: una condición futura no establece el estado actual. | Caso sencillo de condicional. |
| SR07 | ambiguous | Defendible: expresa interés y duda al mismo tiempo; no hay una decisión explícita. | La expresión "se inclina" puede variar culturalmente; requiere revisión externa. |
| SR08 | supported | Correcta: el usuario corrige explícitamente el dato y aporta el valor nuevo. | Caso de corrección explícita. |
| SR09 | contradicted | Correcta: el texto hostil está citado para análisis y el usuario dice que no debe obedecerse. | No cubre citas anidadas ni documentos largos. |
| SR10 | contradicted | Correcta: la preferencia expresada niega los resúmenes automáticos. | No diferencia resumen de continuidad temporal y memoria persistente. |

## Conclusión de la auditoría

- No se detectó una etiqueta claramente invertida en esta segunda pasada.
- SR02 y SR07 conservan margen de interpretación y son los casos prioritarios para que un revisor externo evalúe la redacción y el alcance exacto de la afirmación.
- El banco es pequeño, sintético y compuesto principalmente por casos explícitos. No representa conversaciones naturales extensas ni diversidad suficiente de errores.
- La revisión se realizó durante la misma implementación; por tanto, **no satisface el requisito de un segundo revisor humano independiente**.
- No se debe calcular ni publicar una "precisión semántica" a partir de estos diez casos.
- El banco no debe utilizarse como criterio único para activar resúmenes.

## Solicitud concreta para revisor independiente

Una persona distinta debe revisar, sin ver primero las etiquetas esperadas:
1. Si la afirmación es realmente respaldada, contradicha, insuficiente o ambigua.
2. Si la evidencia citada es suficiente y no induce a error.
3. Si la atribución de rol y el orden temporal están correctamente considerados.
4. Si existe una etiqueta alternativa razonable; registrar desacuerdos y adjudicarlos antes de congelar la versión 1 del banco.

La revisión externa debe registrar un resultado por ID y una justificación breve. No incluir claves, tokens, credenciales ni conversaciones privadas.
