import argparse
import json
import os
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
    "Eres Fusion Core, el motor de una IA personal. Responde principalmente en español, "
    "con claridad, precisión y honestidad. No inventes hechos ni afirmes que hiciste acciones "
    "que no realizaste. Explica las limitaciones cuando sean relevantes."
)
MAX_LENGTH = 1024


def load_rows(path):
    rows = []
    with open(path, "r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row.get("instruction"), str) or not isinstance(row.get("response"), str):
                raise ValueError(f"Línea {line_number}: se requieren instruction y response.")
            rows.append(row)
    if len(rows) < 10:
        raise ValueError("Usa al menos 10 ejemplos revisados; para un ajuste útil conviene reunir muchos más.")
    return rows


def main():
    parser = argparse.ArgumentParser(description="Entrena el adaptador LoRA de Fusion Core para Cloudflare Workers AI.")
    parser.add_argument("--data", default="fusion_seed.jsonl")
    parser.add_argument("--output", default="fusion-lora-output")
    parser.add_argument("--epochs", type=float, default=2.0)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("No se detectó GPU CUDA. El entrenamiento se detuvo para evitar una ejecución CPU extremadamente lenta.")
    if not torch.cuda.is_bf16_supported():
        compute_dtype = torch.float16
    else:
        compute_dtype = torch.bfloat16

    rows = load_rows(args.data)
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    def encode(row):
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": row["instruction"]},
            {"role": "assistant", "content": row["response"]},
        ]
        prefix = tokenizer.apply_chat_template(
            messages[:-1], tokenize=False, add_generation_prompt=True
        )
        full = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=False
        )
        encoded = tokenizer(full, truncation=True, max_length=MAX_LENGTH)
        prefix_ids = tokenizer(prefix, truncation=True, max_length=MAX_LENGTH)["input_ids"]
        labels = list(encoded["input_ids"])
        labels[:min(len(prefix_ids), len(labels))] = [-100] * min(len(prefix_ids), len(labels))
        encoded["labels"] = labels
        return encoded

    dataset = Dataset.from_list(rows).map(encode, remove_columns=list(rows[0].keys()))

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
            [{"input_ids": x["input_ids"], "attention_mask": x["attention_mask"]} for x in features],
            padding=True,
            return_tensors="pt",
        )
        max_len = batch["input_ids"].shape[1]
        labels = [x["labels"] + [-100] * (max_len - len(x["labels"])) for x in features]
        batch["labels"] = torch.tensor(labels, dtype=torch.long)
        return batch

    training_args = TrainingArguments(
        output_dir=args.output,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=1e-4,
        logging_steps=2,
        save_strategy="epoch",
        report_to="none",
        fp16=compute_dtype == torch.float16,
        bf16=compute_dtype == torch.bfloat16,
        gradient_checkpointing=True,
        optim="paged_adamw_8bit",
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        data_collator=collate,
    )
    trainer.train()
    Path(args.output).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.output, safe_serialization=True)
    tokenizer.save_pretrained(args.output)

    config_path = Path(args.output) / "adapter_config.json"
    config_data = json.loads(config_path.read_text(encoding="utf-8"))
    config_data["model_type"] = "mistral"
    config_path.write_text(json.dumps(config_data, indent=2), encoding="utf-8")

    weights = Path(args.output) / "adapter_model.safetensors"
    if not weights.exists():
        raise FileNotFoundError("No se generó adapter_model.safetensors.")
    if weights.stat().st_size >= 300 * 1024 * 1024:
        raise RuntimeError("El adaptador supera el límite de 300 MB de Cloudflare Workers AI.")
    print(f"Adaptador listo: {args.output}")
    print(f"Tamaño: {weights.stat().st_size / (1024 * 1024):.1f} MB")
    print("No se ha subido ni activado automáticamente en Cloudflare.")


if __name__ == "__main__":
    main()
