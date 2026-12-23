# Fusion Core — plan de arquitectura

Estado: diseño inicial. No es un modelo entrenado ni un servicio desplegado.

## Objetivo
Fusion IA será un asistente personal, privado y pensado para usarse desde Android. La aplicación móvil será el cliente; el modelo y las herramientas se ejecutarán detrás de un servidor seguro. OpenRouter no será el cerebro principal.

## Arquitectura
1. **Fusion App (PWA):** interfaz móvil, historial local y envío de mensajes a un endpoint propio: `POST /api/chat`. No contiene claves de proveedores.
2. **Fusion Gateway (Cloudflare Worker):** autentica el dispositivo, valida las solicitudes, aplica límites y comunica la aplicación con el motor. CORS no sustituye la autenticación.
3. **Fusion Core:** modelo base abierto personalizado mediante ajuste fino/LoRA. El adaptador entrenado será propio del proyecto; no se afirmará que existe hasta entrenarlo, evaluarlo y desplegarlo.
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
- **Completado:** la interfaz `index.html` ya muestra únicamente Fusion Core; eliminó el selector de modelos externos, el selector de esfuerzo y las referencias a proveedores externos. El historial local conserva su clave de almacenamiento anterior.
- **Completado:** `fusion-ia-server` fue actualizado y desplegado con `GET /api/health` y `POST /api/chat`. El código desplegado ya no llama a OpenRouter.
- **Completado:** el gateway exige el secreto `FUSION_CLIENT_KEY` en el encabezado Bearer y valida mensajes antes de reenviarlos.
- **Pendiente:** el Worker todavía no tiene configurados `FUSION_CLIENT_KEY`, `FUSION_CORE_URL` ni `FUSION_CORE_TOKEN`; por eso el estado de salud debe ser `pending` y no debe procesar chats.
- **Pendiente:** alojar el servicio FastAPI de `fusion-core/server.py`, cargar un modelo base y posteriormente entrenar/evaluar un adaptador LoRA propio.

El endpoint de la app es `POST /api/chat` con `{ messages, max_tokens, temperature }`. El Worker reenvía a `FUSION_CORE_URL/v1/chat/completions` y usa `FUSION_CORE_TOKEN` como Bearer, que debe coincidir con el valor `FUSION_API_TOKEN` configurado en el servidor FastAPI.

## Hitos
1. Confirmar acceso de escritura a GitHub.
2. Definir el contrato `/api/chat` y migrar la interfaz sin romper el historial.
3. Preparar y revisar el conjunto de entrenamiento.
4. Entrenar y evaluar un adaptador sin incurrir en cargos.
5. Desplegar el motor y conectarlo al Worker.
6. Probar desde Android y añadir búsqueda web segura.

## Criterio de finalización
Fusion Core solo se marcará como operativo cuando el modelo personalizado esté entrenado y evaluado, el Worker lo invoque sin OpenRouter, el acceso esté autenticado y la aplicación funcione desde Android.
