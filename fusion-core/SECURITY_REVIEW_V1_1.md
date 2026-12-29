# Revisión de seguridad de Fusion Core V1.1

Fecha: 28 de diciembre de 2026  
Alcance: inspección estática de `index.html`, `fusion-core/worker.js` y documentación, más lectura de configuración de Cloudflare limitada a nombres/tipos de bindings y estado de despliegue. No incluye lectura de valores secretos, revisión de logs privados ni pruebas de penetración.

## Hallazgos

### S1 — La clave Bearer se introduce en el navegador
La interfaz obtiene una clave de acceso del usuario y la conserva en `sessionStorage` (`fusionIA_access_key`). El cliente la envía en el encabezado `Authorization` a `POST /api/chat`.

**Impacto:** la clave no está publicada en el repositorio, pero sí queda disponible para JavaScript ejecutado en el origen de la aplicación durante la sesión. Una vulnerabilidad XSS o un script de terceros comprometido podría leerla. No debe describirse como una credencial exclusivamente del servidor.

**Mitigación recomendada:** para uso personal de bajo riesgo, mantener la clave solo durante la sesión y no compartirla. Para uso estable, usar autenticación por usuario o un proxy de sesión en el servidor; evitar un secreto compartido permanente en una aplicación estática.

### S2 — La comprobación de Origin no sustituye autenticación
El Worker compara `Origin` con el dominio de GitHub Pages y configura CORS para ese origen.

**Impacto:** los navegadores respetan CORS, pero un cliente no navegador puede enviar un encabezado Origin arbitrario. CORS no impide por sí solo llamadas directas ni abuso de API.

**Mitigación recomendada:** conservar Bearer auth como control separado; preferir tokens de usuario de corta duración o Cloudflare Access/una capa de identidad. No confiar en Origin como autorización.

### S3 — No se observa rate limiting en el Worker revisado
El código valida tamaño, número de mensajes y presupuesto de salida, pero no implementa una cuota por usuario/IP en esta capa.

**Impacto:** si una clave válida se filtra o comparte, las restricciones de tamaño no evitan solicitudes repetidas ni consumo acumulado.

**Mitigación recomendada:** configurar límites de tasa/cuotas en Cloudflare y medir consumo por identidad. No se añadió un limitador en memoria del Worker porque el estado por isolate no es una garantía de cuota global.

### S4 — La clave puede quedar expuesta por ejecución de JavaScript del mismo origen
La clave se mantiene en `sessionStorage` y la interfaz estática ejecuta JavaScript del mismo origen.

**Impacto:** XSS o dependencia comprometida en el origen puede acceder a la clave y al historial local del navegador.

**Mitigación recomendada:** minimizar scripts de terceros, aplicar CSP estricta y evitar insertar HTML no confiable. La función de renderizado actual escapa el texto antes de aplicar formato; mantener pruebas contra XSS al modificar el renderizador.

### S5 — Historial local no equivale a almacenamiento cifrado
La interfaz guarda conversaciones en `localStorage` bajo `fusionIA_chats_v110`.

**Impacto:** otros scripts del mismo origen y quien tenga acceso al perfil del navegador pueden leer ese historial. No se sincroniza con el servidor por esta ruta, pero tampoco está cifrado por la aplicación.

**Mitigación recomendada:** advertir al usuario, evitar guardar secretos o datos delicados en chats y ofrecer borrado/exportación transparente. Si se requiere privacidad reforzada, cifrado local con gestión de claves explícita.

### S6 — Rotación de credencial no confirmada
La documentación del proyecto indica que no existe confirmación de rotación de `FUSION_CLIENT_KEY` tras una exposición anterior.

**Impacto:** no puede descartarse que una credencial antigua siga siendo válida.

**Mitigación recomendada:** rotar la clave desde el panel de Cloudflare, confirmar el nuevo secreto sin copiarlo a chats o commits y verificar la retirada de la credencial anterior. Esta revisión no realizó ni afirma esa rotación.

## Controles positivos observados
- El Worker exige Bearer auth antes de parsear el cuerpo y ejecutar inferencia.
- La comparación de credenciales usa hashes y comparación de tamaño fijo/constante.
- Hay límites explícitos de cuerpo, caracteres, mensajes y salida.
- Los errores no devuelven excepciones internas del proveedor.
- La instrumentación inspeccionada evita registrar prompts, respuestas y credenciales.
- La clave de proveedor/Workers AI no aparece embebida como literal en el HTML inspeccionado; la clave introducida en el navegador es una credencial de acceso distinta.

## Estado y límites
Esta revisión es estática y parcial. No valida CSP efectiva, configuración de rate limits, Access policies, logs, rotación de secretos ni el despliegue real. No despliega cambios ni altera Cloudflare.

**Recomendación:** no usar una clave Bearer compartida de larga duración como control definitivo para un producto personal con datos privados. Mantener el servicio en modo controlado hasta rotar credenciales y definir una identidad de usuario/limitación de uso.


## Verificación de configuración desplegada — 28 de diciembre de 2026

Consulta de solo lectura a Cloudflare API y diagrama del Worker desplegado:
- Worker: fusion-ia-server.
- Binding de recurso: AI.
- Variables de texto configuradas: FUSION_AI_ENABLED=true y FUSION_LORA_ID presente.
- Binding secreto: FUSION_CLIENT_KEY como secret_text. Se verificó el nombre/tipo, no el valor.
- Modelo de uso: standard.
- Logpush y observabilidad aparecen desactivados o no configurados en la respuesta de configuración consultada.
- Despliegue activo observado: versión 4fb741e9-a349-4c2c-bbcf-11ad137123e4 con 100% de tráfico; creada el 27 de diciembre de 2026 a las 19:45 UTC.

La configuración confirma que el Worker está habilitado para inferencia de chat, pero no demuestra que cada solicitud de inferencia sea exitosa ni mide calidad del modelo. La rama V1.1 no coincide automáticamente con el despliegue activo: los cambios del PR siguen sin desplegarse.

Esta verificación no leyó valores secretos ni modificó recursos. No confirmó la rotación de FUSION_CLIENT_KEY.


### S7 — La rama main no tiene protección ni checks obligatorios
La consulta de solo lectura a GitHub devolvió `protected=false` y una lista vacía de checks requeridos para `main`.

**Impacto:** un push directo o un merge futuro podría evitar el flujo de revisión y las CI obligatorias del PR. El PR #1 está en borrador y no se ha fusionado, pero esa condición no es una protección de la rama.

**Mitigación recomendada:** antes de permitir merges de producción, crear una ruleset/branch protection para `main` que requiera pull request, aprobaciones apropiadas y CI de push/pull_request. No se cambió la configuración de GitHub durante esta auditoría.


## Addendum de mitigación del cliente — 29 de diciembre de 2026

Se modificó la rama V1.1 para que la interfaz ya no lea ni escriba `fusionIA_access_key` en `sessionStorage`. La clave se conserva únicamente en una variable JavaScript en memoria mientras la página permanece abierta; al recargar la página, el usuario debe introducirla otra vez. La interfaz y la prueba estática de GitHub Pages ahora verifican que no exista uso de `sessionStorage` para esta credencial.

**Riesgo residual:** esto reduce la persistencia accidental, pero no convierte la clave en un secreto inaccesible al cliente. JavaScript del mismo origen, una XSS o una dependencia comprometida aún podrían leer la variable o interceptar el encabezado Authorization mientras la página está abierta. El historial sigue en `localStorage`. Para uso multiusuario o datos privados se necesita identidad/autorización del lado servidor, no solo una clave compartida en el navegador.

Este cambio está en la rama del PR y no está desplegado. No se modificó Cloudflare ni se rotó `FUSION_CLIENT_KEY`.
