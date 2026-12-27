# Registro y activación de Fusion Core en Cloudflare

## Estado y separación de etapas

El Worker `fusion-ia-server` ya contiene el gateway y el binding de Workers AI. El código desplegado llama a `@cf/mistral/mistral-7b-instruct-v0.2-lora` con el ID del fine-tune configurado en `FUSION_LORA_ID`.

El adaptador privado `fusion-ia-lora-v1` ya fue creado y sus dos assets se subieron. El 2026-12-27 se confirmó una inferencia directa correcta con su ID. Esto **no** equivale a una prueba HTTP a través del Worker: el Worker sigue con `FUSION_AI_ENABLED=false` y sin `FUSION_CLIENT_KEY` ni `FUSION_LORA_ID`.

El registro del adaptador y la inferencia son operaciones distintas:
- **Registrar y subir el LoRA** no ejecuta el modelo.
- **Activar inferencia** requiere `FUSION_AI_ENABLED=true`, un secreto `FUSION_CLIENT_KEY`, el identificador `FUSION_LORA_ID` y el binding `AI`.

La configuración actual debe permanecer en `FUSION_AI_ENABLED=false` hasta completar los controles de este documento.

## Entrenamiento y subida

1. Ejecuta el cuaderno [colab_train.ipynb](./colab_train.ipynb) con GPU gratuita disponible. Si no hay GPU gratuita, detén el cuaderno; no utilices hardware de pago.
2. El cuaderno valida el adaptador y ofrece una celda opcional de subida directa a Cloudflare.
3. Para esa celda crea un API Token limitado a la cuenta de Fusion IA con **Workers AI: Edit** (API permission: **Workers AI Write**). No concedas billing ni Workers Scripts.
4. Guarda el token y el ID de cuenta como secretos de Colab: `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID`. No los escribas en el notebook ni los compartas por chat.
5. La celda crea un fine-tune privado y sube los dos archivos. Guarda el ID que devuelve. Cloudflare no permite reemplazar archivos de un fine-tune después de cargarlos; cualquier revisión requiere crear otro registro.

## Configuración del Worker tras la subida

En Cloudflare Dashboard abre **Workers & Pages → fusion-ia-server → Settings → Variables and Secrets**.

- Crea la variable de texto `FUSION_LORA_ID` con el ID del fine-tune.
- Crea el secreto `FUSION_CLIENT_KEY` con una clave aleatoria larga y exclusiva para esta app. No uses una contraseña reutilizada ni la publiques. En la PWA, introduce la misma clave en **Configuración y conexión**; la app la conserva en `sessionStorage`, solo para esa sesión del navegador. Esta opción es únicamente para uso personal de un solo usuario que controla el navegador. Un token bearer disponible en el navegador puede ser leído por scripts que se ejecuten en el mismo origen y por el propio usuario mediante herramientas de desarrollador; no lo distribuyas ni lo incrustes en el HTML.
- Mantén `FUSION_AI_ENABLED=false`.

## Comprobaciones antes de inferencia

1. Confirma en Cloudflare que el fine-tune está privado y que ambos assets aparecen cargados.
2. Confirma en el panel de Workers AI el uso de Neurons y el plan actual de la cuenta. La integración de Cloudflare conectada a esta sesión no tiene permiso de lectura de billing, así que no puedo verificar ese dato desde la API.
3. Revisa las condiciones de uso gratuito actuales. No cambies a Workers Paid ni habilites facturación.
4. Solo después de esas comprobaciones y de una autorización explícita para hacer una primera llamada de inferencia se puede cambiar `FUSION_AI_ENABLED` a `true`.
5. Comprueba `GET /api/health`: solo debe mostrar `ready` cuando el ID, el secreto, la variable de activación y el binding existan. Después se podrá ejecutar una prueba controlada desde la app.

## Seguridad

- Nunca incluyas tokens de Cloudflare en GitHub, HTML, JavaScript del cliente o mensajes de chat.
- Revoca el token temporal de subida cuando ya no se necesite.
- No subas los pesos del adaptador al repositorio.
- La carga de archivos no es una prueba de calidad del modelo y no demuestra que el LoRA ya responda correctamente.
- CORS no sustituye autenticación: un cliente no navegador puede falsificar el encabezado Origin. Para distribuir la PWA a varias personas, no compartas una clave maestra en el navegador; diseña autenticación de usuario o una capa de identidad (por ejemplo, Cloudflare Access) y controles de abuso/rate limiting antes de activar el gateway.
- Mantén el Worker desactivado hasta resolver el modelo de acceso y verificar su comportamiento con los mismos parámetros, plantilla y límites que utilizará en producción.
