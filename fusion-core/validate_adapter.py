#!/usr/bin/env python3
"""Offline structural validator for a Cloudflare-compatible Mistral LoRA adapter."""
import argparse
import json
from pathlib import Path

EXPECTED_BASE = "mistralai/Mistral-7B-Instruct-v0.2"
EXPECTED_TARGETS = {"q_proj", "k_proj", "v_proj", "o_proj"}
ALLOWED_FLOAT_DTYPES = {"F16", "BF16", "F32", "F64"}
MAX_BYTES = 300_000_000  # Strictly below Cloudflare's 300 MB (decimal) limit


def validate_adapter(adapter_dir):
    adapter_dir = Path(adapter_dir)
    config_path = adapter_dir / "adapter_config.json"
    weights_path = adapter_dir / "adapter_model.safetensors"

    if not config_path.is_file():
        raise ValueError("Falta adapter_config.json.")
    if not weights_path.is_file():
        raise ValueError("Falta adapter_model.safetensors.")

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"adapter_config.json no se puede leer: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("La configuración del adaptador debe ser un objeto JSON.")

    checks = {
        "model_type": config.get("model_type") == "mistral",
        "base_model": config.get("base_model_name_or_path") == EXPECTED_BASE,
        "peft_type": config.get("peft_type") == "LORA",
        "task_type": config.get("task_type") == "CAUSAL_LM",
        "rank": config.get("r") == 8,
        "alpha": config.get("lora_alpha") == 16,
    }
    targets = config.get("target_modules")
    checks["target_modules"] = (
        isinstance(targets, (list, tuple, set)) and EXPECTED_TARGETS.issubset(set(targets))
    )
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError("Configuración incompatible o incompleta: " + ", ".join(failed))

    size_bytes = weights_path.stat().st_size
    if size_bytes <= 0:
        raise ValueError("El archivo de pesos está vacío.")
    if size_bytes >= MAX_BYTES:
        raise ValueError(
            "El adaptador debe ser estrictamente menor de 300 MB "
            "(300.000.000 bytes) para Cloudflare."
        )

    try:
        from safetensors import safe_open
    except ImportError as exc:
        raise RuntimeError("Instala safetensors antes de validar el adaptador.") from exc

    try:
        with safe_open(str(weights_path), framework="pt", device="cpu") as handle:
            keys = list(handle.keys())
            dtypes = {handle.get_slice(key).get_dtype() for key in keys}
    except Exception as exc:
        raise ValueError(f"El archivo safetensors no se pudo leer: {exc}") from exc

    if not keys:
        raise ValueError("El archivo safetensors no contiene tensores.")

    unsupported_dtypes = sorted(dtypes - ALLOWED_FLOAT_DTYPES)
    if unsupported_dtypes:
        raise ValueError(
            "El adaptador contiene tensores cuantizados o no flotantes "
            f"({', '.join(unsupported_dtypes)}). Cloudflare exige pesos LoRA no cuantizados."
        )

    return {
        "base_model": EXPECTED_BASE,
        "model_type": "mistral",
        "lora_rank": 8,
        "tensor_count": len(keys),
        "tensor_dtypes": sorted(dtypes),
        "weights_size_mib": round(size_bytes / (1024 * 1024), 2),
        "adapter_weights_unquantized": True,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Valida el formato del adaptador antes de subirlo."
    )
    parser.add_argument("--adapter-dir", default="fusion-lora-output")
    args = parser.parse_args()
    report = validate_adapter(args.adapter_dir)
    print("Adaptador estructuralmente válido:")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(
        "La validación comprueba formato y tipos de tensor; no mide calidad "
        "ni garantiza que Cloudflare acepte el adaptador."
    )


if __name__ == "__main__":
    main()
