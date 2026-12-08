"""Bootstrap WriteFlow training dataset by mixing public GEC data (JFLEG/CoEdIT) with local dataset.jsonl."""
import argparse
import json
from pathlib import Path


def mix_datasets(local_jsonl: Path, output_jsonl: Path, max_public: int = 2000) -> int:
    try:
        from datasets import load_dataset
    except ImportError:
        print("Install 'datasets' first: pip install datasets")
        return 0

    records = []
    if local_jsonl.exists():
        with local_jsonl.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))

    ds = load_dataset("jfleg", split="validation")
    added = 0
    for row in ds:
        src = (row.get("sentence") or "").strip()
        corrs = row.get("corrections") or []
        if src and corrs and corrs[0].strip() != src:
            records.append({
                "input": f"Fix grammatical errors in this sentence: {src}",
                "output": corrs[0].strip(),
                "mode": "fluent",
            })
            added += 1
            if added >= max_public:
                break

    with output_jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Mixed {len(records)} total pairs ({added} public JFLEG) -> {output_jsonl}")
    return len(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", default="dataset.jsonl")
    parser.add_argument("-o", "--output", default="mixed_dataset.jsonl")
    parser.add_argument("--max-public", type=int, default=2000)
    args = parser.parse_args()
    mix_datasets(Path(args.local), Path(args.output), args.max_public)
