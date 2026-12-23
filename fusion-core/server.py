import os
import secrets
from pathlib import Path
from typing import Optional

import torch
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer

APP_NAME = "Fusion Core"
BASE_MODEL = os.getenv("FUSION_BASE_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
ADAPTER_PATH = os.getenv("FUSION_ADAPTER_PATH", "")
API_TOKEN = os.getenv("FUSION_API_TOKEN", "")
MAX_INPUT_CHARS = int(os.getenv("FUSION_MAX_INPUT_CHARS", "12000"))

app = FastAPI(title=APP_NAME, version="0.1.0")
tokenizer = None
model = None
load_error: Optional[str] = None


class Message(BaseModel):
    role: str = Field(pattern="^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=MAX_INPUT_CHARS)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)
    max_tokens: int = Field(default=400, ge=1, le=1000)
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)


def load_model():
    global tokenizer, model, load_error
    try:
        from peft import PeftModel

        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
        dtype = torch.float16 if torch.cuda.is_available() else torch.float32
        loaded = AutoModelForCausalLM.from_pretrained(
            BASE_MODEL,
            torch_dtype=dtype,
            device_map="auto" if torch.cuda.is_available() else None,
        )
        if ADAPTER_PATH:
            if not Path(ADAPTER_PATH).is_dir():
                raise FileNotFoundError("FUSION_ADAPTER_PATH no existe")
            loaded = PeftModel.from_pretrained(loaded, ADAPTER_PATH)
        model = loaded.eval()
        load_error = None
    except Exception as exc:
        model = None
        tokenizer = None
        load_error = type(exc).__name__ + ": " + str(exc)[:300]


@app.on_event("startup")
def startup():
    load_model()


def require_auth(authorization: Optional[str]):
    if not API_TOKEN:
        raise HTTPException(status_code=503, detail="Fusion Core no está configurado: falta FUSION_API_TOKEN")
    expected = "Bearer " + API_TOKEN
    if not authorization or not secrets.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="No autorizado")


@app.get("/health")
def health():
    return {
        "service": "fusion-core",
        "status": "ready" if model is not None else "model_not_ready",
        "base_model_configured": bool(BASE_MODEL),
        "adapter_loaded": bool(ADAPTER_PATH and model is not None),
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "detail": load_error,
    }


@app.post("/v1/chat/completions")
def chat(request: ChatRequest, authorization: Optional[str] = Header(default=None)):
    require_auth(authorization)
    if model is None or tokenizer is None:
        raise HTTPException(status_code=503, detail="El modelo todavía no está cargado. Revisa /health.")

    messages = [{"role": item.role, "content": item.content} for item in request.messages]
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    inputs = tokenizer(prompt, return_tensors="pt")
    device = next(model.parameters()).device
    inputs = {key: value.to(device) for key, value in inputs.items()}

    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=request.max_tokens,
            do_sample=request.temperature > 0,
            temperature=max(request.temperature, 0.01),
            pad_token_id=tokenizer.eos_token_id,
        )

    generated = output[0][inputs["input_ids"].shape[1]:]
    answer = tokenizer.decode(generated, skip_special_tokens=True).strip()
    return {
        "id": "fusion-core-local",
        "object": "chat.completion",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
        "model": "fusion-core",
    }
