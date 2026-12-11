"""Bootstrap WriteFlow training dataset by mixing public GEC data (JFLEG) with local dataset.jsonl."""
import argparse
import json
from pathlib import Path
import sys
from typing import Any

import httpx

FLUENT_PREFIX = "Make this text fluent and fix all grammar and spelling errors: "
HF_ROWS_URL = "https://datasets-server.huggingface.co/rows"
JFLEG_DATASET = "jhu-clsp/jfleg"


def _fetch_jfleg_via_datasets(max_public: int) -> list[dict[str, Any]]:
    from datasets import load_dataset

    ds = load_dataset(JFLEG_DATASET, split="validation")
    out: list[dict[str, Any]] = []
    for row in ds:
        src = (row.get("sentence") or "").strip()
        corrs = [c.strip() for c in (row.get("corrections") or []) if isinstance(c, str) and c.strip()]
        chosen = next((c for c in corrs if c != src), "")
        if src and chosen:
            out.append({
                "input": f"{FLUENT_PREFIX}{src}",
                "output": chosen,
                "mode": "fluent",
                "source": "jfleg",
            })
            if len(out) >= max_public:
                break
    return out


def _fetch_jfleg_via_http(max_public: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    offset = 0
    page_size = 100
    with httpx.Client(timeout=30.0) as client:
        while len(out) < max_public:
            resp = client.get(
                HF_ROWS_URL,
                params={
                    "dataset": JFLEG_DATASET,
                    "config": "default",
                    "split": "validation",
                    "offset": offset,
                    "length": page_size,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            rows = payload.get("rows") or []
            if not rows:
                break
            for item in rows:
                row = item.get("row") or {}
                src = (row.get("sentence") or "").strip()
                corrs = [c.strip() for c in (row.get("corrections") or []) if isinstance(c, str) and c.strip()]
                chosen = next((c for c in corrs if c != src), "")
                if src and chosen:
                    out.append({
                        "input": f"{FLUENT_PREFIX}{src}",
                        "output": chosen,
                        "mode": "fluent",
                        "source": "jfleg",
                    })
                    if len(out) >= max_public:
                        break
            if len(rows) < page_size:
                break
            offset += len(rows)
    return out


def mix_datasets(local_jsonl: Path, output_jsonl: Path, max_public: int = 2000) -> int:
    records: list[dict[str, Any]] = []
    if local_jsonl.exists():
        with local_jsonl.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    records.append(json.loads(line))

    try:
        public_rows = _fetch_jfleg_via_datasets(max_public)
    except ImportError:
        try:
            public_rows = _fetch_jfleg_via_http(max_public)
        except Exception as exc:
            print(f"Could not fetch JFLEG ({exc}). Install 'datasets' or check network access.", file=sys.stderr)
            return 0

    records.extend(public_rows)
    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Mixed {len(records)} total pairs ({len(public_rows)} public JFLEG) -> {output_jsonl}")
    return len(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", default="dataset.jsonl")
    parser.add_argument("-o", "--output", default="mixed_dataset.jsonl")
    parser.add_argument("--max-public", type=int, default=2000)
    args = parser.parse_args()
    count = mix_datasets(Path(args.local), Path(args.output), args.max_public)
    if count == 0:
        raise SystemExit(1)
