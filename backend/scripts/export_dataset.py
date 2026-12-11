"""Export anonymized accepted WriteFlow corrections into CoEdIT / LoRA training JSONL.

Usage:
    python scripts/export_dataset.py --out dataset.jsonl
    python scripts/export_dataset.py --out dataset.jsonl --mix-public 5000
"""
import argparse
import json
from pathlib import Path
import re
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import inspect  # noqa: E402

from app.db import CorrectionLog, SessionLocal  # noqa: E402

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)?\d{3}[\s.-]?\d{4}\b")
_URL_RE = re.compile(r"https?://\S+")

_PREFIX_BY_MODE = {
    "fluent": "Make this text fluent and fix all grammar and spelling errors: ",
    "professional": "Make this text more formal and fix all grammar errors: ",
    "concise": "Make this text more concise: ",
    "executive": "Make this text formal, confident, and executive-ready: ",
    "casual": "Make this text casual and natural while fixing grammar errors: ",
    "academic": "Make this text formal and academic: ",
    "clarity": "Make this text clearer and more concise: ",
    "style": "Improve the style of this text: ",
}


def scrub_pii(text: str) -> str:
    text = _EMAIL_RE.sub("[EMAIL]", text)
    text = _URL_RE.sub("[URL]", text)
    text = _PHONE_RE.sub("[PHONE]", text)
    return text.strip()


def export_user_pairs(include_unaccepted: bool = False):
    db = SessionLocal()
    try:
        if not inspect(db.bind).has_table(CorrectionLog.__tablename__):
            print(
                f"Table '{CorrectionLog.__tablename__}' does not exist in configured database; returning 0 user pairs.",
                file=sys.stderr,
            )
            return []
        q = db.query(CorrectionLog)
        if not include_unaccepted:
            q = q.filter(CorrectionLog.accepted == True)  # noqa: E712
        rows = q.order_by(CorrectionLog.id.asc()).all()
        seen = set()
        records = []
        for r in rows:
            orig = scrub_pii(r.original_text or "")
            corr = scrub_pii(r.corrected_text or "")
            if not orig or not corr or orig == corr:
                continue
            key = (orig, corr, r.mode)
            if key in seen:
                continue
            seen.add(key)
            prefix = _PREFIX_BY_MODE.get(r.mode, _PREFIX_BY_MODE["fluent"])
            records.append({
                "input": prefix + orig,
                "output": corr,
                "mode": r.mode,
                "source": "writeflow_users",
            })
        return records
    finally:
        db.close()


def fetch_public_coedit_samples(limit: int):
    if limit <= 0:
        return []
    try:
        from datasets import load_dataset
    except ImportError:
        print("Optional 'datasets' package not installed; skipping HuggingFace public mix.", file=sys.stderr)
        return []
    ds = load_dataset("grammarly/coedit", split=f"train[:{limit}]")
    out = []
    for row in ds:
        src = (row.get("src") or "").strip()
        tgt = (row.get("tgt") or "").strip()
        if src and tgt and src != tgt:
            out.append({
                "input": src,
                "output": tgt,
                "mode": row.get("task", "gec"),
                "source": "grammarly_coedit_public",
            })
    return out


def main():
    parser = argparse.ArgumentParser(description="Export WriteFlow training dataset to JSONL.")
    parser.add_argument("--out", default="writeflow_dataset.jsonl", help="Output JSONL path")
    parser.add_argument("--include-unaccepted", action="store_true", help="Also include unaccepted logs")
    parser.add_argument("--mix-public", type=int, default=0, help="Number of grammarly/coedit public rows to mix in")
    args = parser.parse_args()

    records = export_user_pairs(include_unaccepted=args.include_unaccepted)
    public_records = fetch_public_coedit_samples(args.mix_public)
    all_records = records + public_records

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Exported {len(records)} user pairs + {len(public_records)} public pairs -> {out_path}")


if __name__ == "__main__":
    main()
