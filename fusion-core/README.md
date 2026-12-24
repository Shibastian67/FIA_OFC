# Fusion Core — adaptador personal LoRA

Fusion Core se ejecuta a través de **Cloudflare Workers AI**. El proyecto no entrena un LLM desde cero: crea un adaptador LoRA propio sobre una base compatible, y Cloudflare ejecuta la inferencia.

## Estado actual
El Worker ya tiene el binding AI y la variable `FUSION_AI_ENABLED=false`. No se ha enviado ninguna inferencia ni se ha registrado un adaptador. El archivo `server.py` es un prototipo independiente y no forma parte de la ruta activa de Cloudflare.

- La interfaz Android/PWA muestra únicamente Fusion Core.
- El Worker `fusion-ia-server` tiene el binding `AI` de Workers AI.
- El Worker utiliza `@cf/mistral/mistral-7b-instruct-v0.2-lora` como base compatible.
- La ejecución está **desactivada por defecto**. Requiere `FUSION_AI_ENABLED=true`, `FUSION_LORA_ID` y el secreto `FUSION_CLIENT_KEY`.
- La cuenta todavía no tiene ningún fine-tune LoRA registrado. No hay un adaptador entrenado ni inferencia activa.

## Entrenar el adaptador
1. Abre [el cuaderno de entrenamiento en Google Colab](https://colab.research.google.com/github/Shibastian67/FIA_OFC/blob/main/fusion-core/colab_train.ipynb).
2. Ejecuta primero la instalación y el preflight CPU. Este paso descarga el tokenizer, valida el dataset y comprueba que la plantilla de chat y las etiquetas estén alineadas; no carga los pesos del modelo ni entrena.
3. Después, usa solo la GPU gratuita si está disponible. Si Colab no ofrece GPU gratuita, detén el proceso; no cambies a hardware de pago.
4. El dataset actual `fusion_seed.jsonl` contiene 82 ejemplos originales en español. El script reserva ejemplos para validación. Sigue siendo un prototipo de comportamiento, no basta para crear una IA de alta capacidad ni para adquirir conocimiento amplio.
5. Solo si el preflight termina correctamente y hay GPU gratuita, ejecuta el entrenamiento. Produce `adapter_config.json` y `adapter_model.safetensors`.
6. El cuaderno ejecuta `validate_adapter.py` antes de empaquetar. Comprueba el modelo base, configuración LoRA, tensores safetensors y límite de tamaño; no mide la calidad del modelo.
7. Conserva el ZIP privado. No subas los pesos a GitHub ni compartas tokens.

## Compatibilidad de Cloudflare
El adaptador se entrena para `mistralai/Mistral-7B-Instruct-v0.2` con LoRA rank 8 y módulos `q_proj`, `k_proj`, `v_proj`, `o_proj`. Cloudflare requiere los nombres exactos `adapter_config.json` y `adapter_model.safetensors`, un adaptador menor de 300 MB y `model_type: mistral`.

Cloudflare documenta LoRA inference como beta abierta sin coste durante la beta. La inferencia de Workers AI tiene una asignación gratuita de 10.000 Neurons por día. En una cuenta Workers Free, el exceso se bloquea; en una cuenta de pago, el uso que supere la asignación puede facturarse. No habilites el plan Paid ni compres créditos.

## Seguridad
- `FUSION_CLIENT_KEY`: secreto privado del gateway, distinto del identificador LoRA.
- `FUSION_LORA_ID`: nombre o ID del fine-tune que Cloudflare devuelve al registrarlo.
- `FUSION_AI_ENABLED`: variable de activación manual; mantener `false` hasta verificar el adaptador y el límite de uso.
- La app nunca debe contener el secreto de Cloudflare ni el ID de acceso administrativo.


## Calidad y evaluación del dataset
El conjunto actual contiene 82 pares de instrucción/respuesta escritos para este proyecto. El entrenamiento separa aproximadamente un 10% como validación, fija semillas reproducibles y conserva el checkpoint con menor pérdida de validación. El preflight CPU valida el chat template antes de solicitar GPU. La plantilla base de Mistral-7B-Instruct-v0.2 admite roles user y assistant; por eso tanto el entrenamiento como el Worker integran el prompt de sistema en el primer mensaje user, en vez de enviarlo como rol system. El Worker descarta un turno assistant inicial si el límite de historial corta una conversación justo en ese punto. Esta métrica solo mide ajuste al conjunto reservado: antes de activar el modelo habrá que probar conversaciones nuevas, casos límite, precisión, seguridad y consistencia. No se debe interpretar una pérdida baja como prueba de inteligencia general.

## Registro en Cloudflare

El cuaderno incluye una celda opcional para crear un fine-tune privado y cargar sus dos archivos usando Colab Secrets. Requiere un token limitado con Workers AI: Edit / Workers AI Write; no requiere ni debe recibir permisos de facturación. Consulta [CLOUDFLARE_DEPLOYMENT.md](CLOUDFLARE_DEPLOYMENT.md). La subida no activa inferencia ni cambia el Worker.

## Evaluación independiente

Las preguntas de evaluación están separadas del entrenamiento:
- `fusion_eval_cases.jsonl`: 24 casos inéditos con criterios y fallos críticos.
- `EVALUATION_GUIDE.md`: protocolo de revisión y puntuación humana.
- `evaluate_results.py`: genera plantillas e informes offline; no llama a modelos ni servicios.
- `test_evaluator.py`: pruebas unitarias del evaluador.
- `evaluation_run_metadata.example.json`: ejemplo de metadatos para registrar cada ejecución.

Las pruebas unitarias del evaluador ya se ejecutaron y pasaron en GitHub Actions (run #18). El evaluador todavía no se ha utilizado para puntuar respuestas de un adaptador real porque aún no hay adaptador entrenado. Consulta la guía antes de usarlo. Nunca mezcles los casos ni las respuestas de evaluación con `fusion_seed.jsonl`.


## Automatización de comprobaciones

El workflow `.github/workflows/fusion-core-checks.yml` ejecuta en GitHub Actions la compilación sintáctica de los scripts Python, las pruebas unitarias del evaluador y validaciones estructurales del notebook y los JSONL. No instala ni carga Mistral, no requiere GPU y no ejecuta inferencia. La protección de informes también impide sobrescribir un archivo de salida existente. El run #18 terminó con `success`: compilación Python, pruebas unitarias y validación estructural quedaron aprobadas. Esto no entrena Mistral ni prueba respuestas del modelo.

Para iniciar la comprobación manualmente, abre la pestaña **Actions** del repositorio, selecciona **Fusion Core checks** y pulsa **Run workflow** sobre la rama `main`. El workflow no entrena el modelo ni necesita GPU.

El validador independiente `validate_adapter.py` debe terminar sin errores antes de considerar el ZIP listo para una revisión de compatibilidad con Cloudflare. Además de validar la configuración y el tamaño, inspecciona los tipos de tensor y rechaza pesos cuantizados/no flotantes. El entrenamiento usa QLoRA para reducir memoria de la base congelada, pero el adaptador exportado debe conservar pesos flotantes; no se debe subir un adaptador cuantizado. Una validación estructural correcta no significa que el modelo ya esté registrado, desplegado o probado. `test_worker.mjs` prueba el estado bloqueado, el control de acceso, el formato de mensajes y la integración del prompt; GitHub Actions lo ejecuta con Node.js.
