# Fusion Core — motor de IA personal

Estado: **andamiaje de desarrollo; todavía no es un modelo entrenado ni un servidor desplegado**.

Fusion Core separa el modelo de la interfaz Android y del Cloudflare Worker.

## Arquitectura
- La PWA de GitHub Pages es el cliente Android.
- `fusion-ia-server` será el gateway: autenticación, límites y proxy hacia Fusion Core.
- Este servicio FastAPI ejecutará un modelo base abierto con un adaptador LoRA propio cuando esté entrenado.
- Los pesos del modelo y del adaptador se guardan en el servidor de inferencia, nunca en GitHub ni en el teléfono.

## Desarrollo local / servidor
1. Crear un entorno Python 3.11 o 3.12.
2. Instalar `pip install -r requirements.txt`.
3. Definir `FUSION_API_TOKEN` con un secreto aleatorio largo.
4. Definir `FUSION_BASE_MODEL` si se desea cambiar el modelo base.
5. Ejecutar `uvicorn server:app --host 0.0.0.0 --port 8000`.

El primer arranque puede descargar el modelo base abierto `Qwen/Qwen2.5-0.5B-Instruct` desde Hugging Face y requiere Internet y memoria suficiente. Este modelo es solo el punto de partida, no un modelo creado por Fusion IA. Para inferencia fluida se recomienda una GPU compatible; CPU puede ser muy lenta.

## Entrenamiento LoRA
El script `train_lora.py` prepara un adaptador con PEFT. No se ejecuta automáticamente ni inicia servicios de pago. Requiere un conjunto de datos revisado en JSONL con campos `instruction` y `response`.

```bash
python train_lora.py --data data/train.jsonl --output adapters/fusion-lora
```

Después de entrenar y evaluar el adaptador, establecer `FUSION_ADAPTER_PATH=adapters/fusion-lora` en el servidor.

## Seguridad
- No guardar tokens, contraseñas ni claves en este repositorio.
- El servicio exige Bearer token mediante `FUSION_API_TOKEN`. En Cloudflare, el secreto `FUSION_CORE_TOKEN` debe tener exactamente el mismo valor; el gateway lo reenvía al servicio FastAPI. El gateway también exige `FUSION_CLIENT_KEY`, una clave distinta que la aplicación introduce en el campo de acceso privado.
- Mantener el puerto privado y permitir tráfico público solo a través del gateway autenticado.
- No se incluye búsqueda web todavía; se añadirá como herramienta limitada y con protección contra destinos internos.
- No se habilita facturación ni se despliega infraestructura de pago desde este repositorio.

## Estado real
Este commit solo prepara el código. No afirma que exista entrenamiento, GPU, hosting o un modelo personalizado operativo.