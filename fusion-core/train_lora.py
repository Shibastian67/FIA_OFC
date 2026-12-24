import argparse
import json
from pathlib import Path

import torch
from datasets import Dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    Trainer,
    TrainingArguments,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

BASE_MODEL = "mistralai/Mistral-7B-Instruct-v0.2"
SYSTEM_PROMPT = (
    "Eres Fusion Core, un asistente de IA. Responde principalmente en español, "
    "con claridad, precisión y honestidad. No inventes hechos ni afirmes que hiciste "
    "acciones que no realizaste. Distingue hechos, inferencias y opiniones. "
    "Explica las limitaciones cuando sean relevantes."
)
MAX_LENGTH = 1024
MAX_ADAPTER_BYTES = 300_000_000  # Cloudflare's <300 MB limit (decimal bytes)
MIN_EXAMPLES = 50
RANDOM_SEED = 42


def load_rows(path):
    rows = []
    seen = set()
    with open(path, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Línea {line_number}: JSON inválido: {exc}") from exc

            instruction = row.get("instruction")
            response = row.get("response")
            if not isinstance(instruction, str) or not instruction.strip():
                raise ValueError(f"Línea {line_number}: instruction debe ser texto no vacío.")
            if not isinstance(response, str) or not response.strip():
                raise ValueError(f"Línea {line_number}: response debe ser texto no vacío.")

            key = instruction.strip().casefold()
            if key in seen:
                raise ValueError(f"Línea {line_number}: instrucción duplicada: {instruction[:80]}")
            seen.add(key)
            rows.append({"instruction": instruction.strip(), "response": response.strip()})

    if len(rows) < MIN_EXAMPLES:
        raise ValueError(
            f"Hay {len(rows)} ejemplos únicos; se requieren al menos {MIN_EXAMPLES}. "
            "No entrenes con un conjunto diminuto."
        )
    return rows


def main():
    parser = argparse.ArgumentParser(
        description="Entrena y valida el adaptador LoRA de Fusion Core."
    )
    parser.add_argument("--data", default="fusion_seed.jsonl")
    parser.add_argument("--output", default="fusion-lora-output")
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument(
        "--preflight-only", action="store_true",
        help="Valida dataset, plantilla del tokenizer y división sin cargar el modelo ni entrenar."
    )
    args = parser.parse_args()

    if args.epochs <= 0 or args.epochs > 5:
        raise ValueError("Usa entre 0 y 5 épocas; evita entrenamientos largos sin evaluación.")
    rows = load_rows(args.data)
    print(f"Ejemplos únicos validados: {len(rows)}")

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    def encode(row):
        # Mistral v0.2 usa una plantilla que solo admite roles user/assistant.
        # El prompt de sistema se integra al primer mensaje user, como exige su formato.
        user_content = SYSTEM_PROMPT + "\n\n" + row["instruction"]
        prompt_messages = [{"role": "user", "content": user_content}]
        full_messages = prompt_messages + [
            {"role": "assistant", "content": row["response"]}
        ]
        prefix_ids = tokenizer.apply_chat_template(
            prompt_messages, tokenize=True, add_generation_prompt=True
        )
        full_ids = tokenizer.apply_chat_template(
            full_messages, tokenize=True, add_generation_prompt=False
        )

        # La plantilla debe conservar exactamente el prompt antes de la respuesta.
        # Si no coincide, se detiene para evitar etiquetas de entrenamiento incorrectas.
        if full_ids[:len(prefix_ids)] != prefix_ids:
            raise ValueError(
                "El prefijo del prompt no coincide con la secuencia completa; "
                "se detiene para no entrenar etiquetas incorrectas."
            )
        shared_prefix = len(prefix_ids)

        input_ids = full_ids[:MAX_LENGTH]
        if len(input_ids) <= shared_prefix:
            raise ValueError(
                f"Ejemplo demasiado largo: no queda respuesta entrenable para "
                f"{row['instruction'][:80]!r}."
            )

        labels = list(input_ids)
        labels[:shared_prefix] = [-100] * shared_prefix
        return {
            "input_ids": input_ids,
            "attention_mask": [1] * len(input_ids),
            "labels": labels,
        }

    raw_dataset = Dataset.from_list(rows)
    dataset = raw_dataset.map(encode, remove_columns=raw_dataset.column_names)

    validation_size = max(5, round(len(dataset) * 0.10))
    if len(dataset) - validation_size < 20:
        raise ValueError("No hay suficientes ejemplos para separar entrenamiento y validación.")

    split = dataset.train_test_split(
        test_size=validation_size,
        seed=RANDOM_SEED,
        shuffle=True,
    )
    print(
        f"Entrenamiento: {len(split['train'])} | "
        f"Validación reservada: {len(split['test'])}"
    )
    print("Preflight correcto: dataset, plantilla Mistral y etiquetas validados.")

    if args.preflight_only:
        print("Modo preflight: no se cargó el modelo, no se usó GPU y no comenzó el entrenamiento.")
        return

    if not torch.cuda.is_available():
        raise RuntimeError(
            "No se detectó GPU CUDA. Entrenamiento detenido para evitar una ejecución CPU "
            "extremadamente lenta. No cambies a hardware de pago."
        )
    compute_dtype = (
        torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    )

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=compute_dtype,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL,
        quantization_config=quantization,
        device_map="auto",
        torch_dtype=compute_dtype,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)

    config = LoraConfig(
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        bias="none",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, config)
    model.print_trainable_parameters()

    def collate(features):
        batch = tokenizer.pad(
            [
                {"input_ids": item["input_ids"], "attention_mask": item["attention_mask"]}
                for item in features
            ],
            padding=True,
            return_tensors="pt",
        )
        max_len = batch["input_ids"].shape[1]
        labels = [
            item["labels"] + [-100] * (max_len - len(item["labels"]))
            for item in features
        ]
        batch["labels"] = torch.tensor(labels, dtype=torch.long)
        return batch

    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=1e-4,
        warmup_ratio=0.03,
        lr_scheduler_type="cosine",
        weight_decay=0.01,
        max_grad_norm=0.3,
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        report_to="none",
        fp16=compute_dtype == torch.float16,
        bf16=compute_dtype == torch.bfloat16,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit",
        remove_unused_columns=False,
        seed=RANDOM_SEED,
        data_seed=RANDOM_SEED,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=split["train"],
        eval_dataset=split["test"],
        data_collator=collate,
    )
    train_result = trainer.train()
    eval_result = trainer.evaluate()
    print("Métricas finales:", json.dumps(eval_result, ensure_ascii=False, default=str))

    Path(args.output).mkdir(parents=True, exist_ok=True)
    trainer.model.save_pretrained(args.output, safe_serialization=True)
    tokenizer.save_pretrained(args.output)

    config_path = Path(args.output) / "adapter_config.json"
    config_data = json.loads(config_path.read_text(encoding="utf-8"))
    config_data["model_type"] = "mistral"
    config_path.write_text(
        json.dumps(config_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    weights = Path(args.output) / "adapter_model.safetensors"
    if not weights.exists():
        raise FileNotFoundError("No se generó adapter_model.safetensors.")
    size_bytes = weights.stat().st_size
    if size_bytes >= MAX_ADAPTER_BYTES:
        raise RuntimeError("El adaptador debe ser estrictamente menor de 300 MB (300.000.000 bytes) para Cloudflare Workers AI.")

    print(f"Adaptador listo: {args.output}")
    print(f"Tamaño: {size_bytes / 1_000_000:.1f} MB")
    print("La pérdida de validación es una señal, no una garantía de calidad conversacional.")
    print("No se ha subido ni activado automáticamente en Cloudflare.")


if __name__ == "__main__":
    main()
