"""Fine-tune grammarly/coedit-base (or coedit-large) with LoRA on WriteFlow dataset.jsonl."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                row = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON ({exc})") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: expected JSON object")
            rows.append(row)
    return rows


def validate_and_filter_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Validate CoEdIT training pairs and filter empty or identity records."""
    valid: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    stats = {
        "total": len(rows),
        "kept": 0,
        "skipped_missing_fields": 0,
        "skipped_identity": 0,
        "skipped_duplicates": 0,
    }
    for row in rows:
        inp = row.get("input")
        out = row.get("output")
        if not isinstance(inp, str) or not isinstance(out, str):
            stats["skipped_missing_fields"] += 1
            continue
        inp_clean = inp.strip()
        out_clean = out.strip()
        if not inp_clean or not out_clean:
            stats["skipped_missing_fields"] += 1
            continue
        if inp_clean == out_clean:
            stats["skipped_identity"] += 1
            continue
        key = (inp_clean, out_clean)
        if key in seen:
            stats["skipped_duplicates"] += 1
            continue
        seen.add(key)
        valid.append({
            "input": inp_clean,
            "output": out_clean,
            "mode": str(row.get("mode") or "fluent"),
            "source": str(row.get("source") or "unknown"),
        })
    stats["kept"] = len(valid)
    return valid, stats


def split_train_eval(
    rows: list[dict[str, Any]],
    val_split: float = 0.05,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministically split validated rows into train and validation subsets."""
    if not rows or val_split <= 0.0 or len(rows) < 2:
        return list(rows), []
    clamped = min(max(val_split, 0.0), 0.5)
    shuffled = list(rows)
    random.Random(seed).shuffle(shuffled)
    val_count = max(1, int(round(len(shuffled) * clamped)))
    if val_count >= len(shuffled):
        val_count = len(shuffled) - 1
    return shuffled[val_count:], shuffled[:val_count]


def summarize_dataset(rows: list[dict[str, Any]]) -> dict[str, Any]:
    modes = Counter(str(r.get("mode") or "unknown") for r in rows)
    sources = Counter(str(r.get("source") or "unknown") for r in rows)
    return {
        "count": len(rows),
        "modes": dict(sorted(modes.items())),
        "sources": dict(sorted(sources.items())),
    }


def main():
    parser = argparse.ArgumentParser(description="LoRA fine-tuning for CoEdIT on WriteFlow data.")
    parser.add_argument("--data", default="dataset.jsonl", help="Path to JSONL training file")
    parser.add_argument("--model", default="grammarly/coedit-base", help="Base HuggingFace model")
    parser.add_argument("--output-dir", default="models/coedit-lora", help="Where to save LoRA adapter")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--lora-r", type=int, default=8)
    parser.add_argument("--lora-alpha", type=int, default=16)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--val-split", type=float, default=0.05, help="Fraction reserved for validation (0 disables)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true", help="Validate dataset and print split summary without training")
    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"Dataset not found: {data_path}. Run export_dataset.py first.")

    raw_rows = load_jsonl(data_path)
    valid_rows, filter_stats = validate_and_filter_rows(raw_rows)
    if not valid_rows:
        raise ValueError(
            f"Dataset {data_path} has no valid training pairs ({filter_stats}). "
            "Collect consented fixes or run export_dataset.py --mix-public 2000."
        )

    train_rows, val_rows = split_train_eval(valid_rows, val_split=args.val_split, seed=args.seed)
    summary = {
        "model": args.model,
        "output_dir": args.output_dir,
        "filter_stats": filter_stats,
        "train": summarize_dataset(train_rows),
        "validation": summarize_dataset(val_rows),
    }

    if args.dry_run:
        print(json.dumps(summary, indent=2))
        return

    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import (
            AutoModelForSeq2SeqLM,
            AutoTokenizer,
            DataCollatorForSeq2Seq,
            Seq2SeqTrainer,
            Seq2SeqTrainingArguments,
        )
    except ImportError as exc:
        raise SystemExit(
            f"Missing training dependency ({exc}). Install with:\n"
            "  pip install datasets peft accelerate"
        )

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    base_model = AutoModelForSeq2SeqLM.from_pretrained(args.model)

    lora_cfg = LoraConfig(
        task_type=TaskType.SEQ_2_SEQ_LM,
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        target_modules=["q", "v"],
    )
    model = get_peft_model(base_model, lora_cfg)
    model.print_trainable_parameters()

    def tokenize_fn(batch):
        model_inputs = tokenizer(batch["input"], max_length=args.max_length, truncation=True)
        labels = tokenizer(text_target=batch["output"], max_length=args.max_length, truncation=True)
        model_inputs["labels"] = labels["input_ids"]
        return model_inputs

    remove_cols = list(train_rows[0].keys())
    train_ds = Dataset.from_list(train_rows).map(tokenize_fn, batched=True, remove_columns=remove_cols)
    eval_ds = (
        Dataset.from_list(val_rows).map(tokenize_fn, batched=True, remove_columns=remove_cols)
        if val_rows
        else None
    )

    training_kwargs: dict[str, Any] = {
        "output_dir": args.output_dir,
        "num_train_epochs": args.epochs,
        "per_device_train_batch_size": args.batch_size,
        "gradient_accumulation_steps": args.grad_accum,
        "learning_rate": args.lr,
        "logging_steps": 10,
        "save_strategy": "epoch",
        "seed": args.seed,
        "fp16": torch.cuda.is_available(),
        "report_to": "none",
    }
    if eval_ds is not None:
        training_kwargs["eval_strategy"] = "epoch"
        training_kwargs["load_best_model_at_end"] = True

    training_args = Seq2SeqTrainingArguments(**training_kwargs)

    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        data_collator=DataCollatorForSeq2Seq(tokenizer, model=model),
    )
    trainer.train()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    (out_dir / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved LoRA adapter, tokenizer, and training_summary.json to {args.output_dir}")


if __name__ == "__main__":
    main()
