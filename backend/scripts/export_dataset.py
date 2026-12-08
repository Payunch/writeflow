"""Export consented CorrectionLog entries into anonymized CoEdIT/LoRA JSONL."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import CorrectionLog, SessionLocal, User  # noqa: E402

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4})\b")


def strip_pii(text: str) -> str:
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = PHONE_RE.sub("[PHONE]", text)
    return text.strip()


def export_jsonl(output_path: Path, accepted_only: bool = True) -> int:
    db = SessionLocal()
    count = 0
    try:
        query = (
            db.query(CorrectionLog)
            .join(User, CorrectionLog.user_id == User.id)
            .filter(User.data_improvement_consent.is_(True))
        )
        if accepted_only:
            query = query.filter(CorrectionLog.accepted.is_(True))

        with output_path.open("w", encoding="utf-8") as f:
            for row in query.all():
                orig = strip_pii(row.original_text or "")
                corr = strip_pii(row.corrected_text or "")
                if not orig or not corr or orig == corr:
                    continue
                record = {
                    "input": f"Fix grammatical errors in this sentence: {orig}",
                    "output": corr,
                    "mode": row.mode,
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                count += 1
    finally:
        db.close()
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export anonymized WriteFlow training dataset.")
    parser.add_argument("-o", "--output", default="dataset.jsonl", help="Output JSONL path")
    parser.add_argument("--all-consented", action="store_true", help="Include unaccepted consented logs")
    args = parser.parse_args()

    out = Path(args.output)
    exported = export_jsonl(out, accepted_only=not args.all_consented)
    print(f"Exported {exported} training pairs to {out}")
