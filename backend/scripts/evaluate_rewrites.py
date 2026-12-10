"""Evaluate full-text rewrites as issue-level edits against a labeled dataset.

The runner calls a local CoEdIT-compatible /rewrite endpoint. Semantic
preservation is reported separately because it requires human review.
"""
import argparse
import asyncio
from collections import defaultdict
import difflib
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.evaluate_quality import load_cases, score_case  # noqa: E402

_TOKEN_RE = re.compile(r"\w+|[^\w\s]+|\s+", re.UNICODE)


def rewrite_to_suggestions(original: str, rewritten: str) -> list[dict[str, Any]]:
    suggestions = []
    original_tokens = list(_TOKEN_RE.finditer(original))
    rewritten_tokens = list(_TOKEN_RE.finditer(rewritten))
    matcher = difflib.SequenceMatcher(
        None,
        [token.group(0) for token in original_tokens],
        [token.group(0) for token in rewritten_tokens],
        autojunk=False,
    )
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if i1 < i2:
            start = original_tokens[i1].start()
            end = original_tokens[i2 - 1].end()
            if j1 < j2:
                replacement = rewritten[
                    rewritten_tokens[j1].start():rewritten_tokens[j2 - 1].end()
                ]
            else:
                replacement = ""
        else:
            inserted = rewritten[
                rewritten_tokens[j1].start():rewritten_tokens[j2 - 1].end()
            ]
            if i1 > 0:
                previous = original_tokens[i1 - 1]
                start = previous.start()
                end = previous.end()
                replacement = original[start:end] + inserted
            elif i1 < len(original_tokens):
                following = original_tokens[i1]
                start = following.start()
                end = following.end()
                replacement = inserted + original[start:end]
            else:
                continue
        suggestions.append(
            {
                "offset": start,
                "length": end - start,
                "replacements": [replacement],
                "rule_id": "COEDIT_REWRITE",
                "category": "Rewrite",
            }
        )
    return suggestions


def _review_semantics(path: Path | None, changed_ids: set[str]) -> dict[str, Any]:
    reviewed = {}
    if path:
        with path.open(encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                if not line.strip():
                    continue
                row = json.loads(line)
                case_id = row.get("id")
                preserved = row.get("meaning_preserved")
                if case_id not in changed_ids or not isinstance(preserved, bool):
                    raise ValueError(
                        f"{path}:{line_number}: expected a changed case id and "
                        "boolean meaning_preserved"
                    )
                if case_id in reviewed:
                    raise ValueError(f"{path}:{line_number}: duplicate review for {case_id}")
                reviewed[case_id] = preserved
    pending = sorted(changed_ids.difference(reviewed))
    return {
        "status": "complete" if not pending else "pending_manual_review",
        "reviewed_count": len(reviewed),
        "preserved": sum(reviewed.values()),
        "not_preserved": sum(not value for value in reviewed.values()),
        "pending_case_ids": pending,
    }


def score_rewrites(
    cases: list[dict[str, Any]],
    rewritten_by_id: dict[str, str],
    latency_by_id: dict[str, float],
    semantic_review_path: Path | None = None,
) -> dict[str, Any]:
    total = {"corrections": 0, "unnecessary_edits": 0, "missed_issues": 0}
    by_category: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "case_count": 0,
            "corrections": 0,
            "unnecessary_edits": 0,
            "missed_issues": 0,
        }
    )
    results = []
    changed_ids = set()
    for case in cases:
        rewritten = rewritten_by_id[case["id"]]
        predictions = rewrite_to_suggestions(case["text"], rewritten)
        counts = score_case(case, predictions)
        category = case.get("category", "unspecified")
        category_totals = by_category[category]
        category_totals["case_count"] += 1
        category_totals["corrections"] += counts["true_positives"]
        category_totals["unnecessary_edits"] += counts["false_positives"]
        category_totals["missed_issues"] += counts["false_negatives"]
        total["corrections"] += counts["true_positives"]
        total["unnecessary_edits"] += counts["false_positives"]
        total["missed_issues"] += counts["false_negatives"]
        if predictions:
            changed_ids.add(case["id"])
        results.append(
            {
                "id": case["id"],
                "category": category,
                "rewritten_text": rewritten,
                "edits": predictions,
                **{
                    "corrections": counts["true_positives"],
                    "unnecessary_edits": counts["false_positives"],
                    "missed_issues": counts["false_negatives"],
                },
                "latency_ms": round(latency_by_id[case["id"]], 2),
            }
        )

    return {
        "case_count": len(cases),
        **total,
        "note": (
            "An incorrect replacement counts as both an unnecessary edit and a missed issue. "
            "Semantic preservation is not inferred from text diffs; it requires human review."
        ),
        "semantic_preservation": _review_semantics(
            semantic_review_path,
            changed_ids,
        ),
        "by_category": dict(by_category),
        "cases": results,
    }


async def run_rewrites(
    cases: list[dict[str, Any]],
    endpoint: str,
    mode: str,
    local_model: bool = False,
) -> tuple[dict[str, str], dict[str, float]]:
    outputs = {}
    latencies = {}
    if local_model:
        sys.path.insert(0, str(BACKEND_DIR.parent))
        from desktop.windows.coedit_server import rewrite_text  # noqa: PLC0415

        for case in cases:
            started = time.perf_counter()
            outputs[case["id"]] = await asyncio.to_thread(
                rewrite_text,
                case["text"],
                mode,
            )
            latencies[case["id"]] = (time.perf_counter() - started) * 1000
        return outputs, latencies

    async with httpx.AsyncClient(timeout=180.0) as client:
        for case in cases:
            started = time.perf_counter()
            response = await client.post(
                endpoint,
                json={"text": case["text"], "mode": mode},
            )
            response.raise_for_status()
            payload = response.json()
            rewritten = payload.get("corrected")
            if not isinstance(rewritten, str):
                raise ValueError(f"{case['id']}: endpoint response has no corrected text")
            outputs[case["id"]] = rewritten
            latencies[case["id"]] = (time.perf_counter() - started) * 1000
    return outputs, latencies


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument(
        "--split",
        choices=("development", "holdout", "all"),
        default="development",
    )
    parser.add_argument(
        "--endpoint",
        default="http://127.0.0.1:8765/rewrite",
        help="Local CoEdIT-compatible /rewrite endpoint",
    )
    parser.add_argument(
        "--local-model",
        action="store_true",
        help="Load the local coedit-large model directly instead of using an HTTP endpoint.",
    )
    parser.add_argument(
        "--mode",
        choices=("fluent", "professional", "concise", "clarity", "style"),
        default="fluent",
    )
    parser.add_argument(
        "--category",
        choices=("clean_control", "grammar", "punctuation", "spelling", "clarity", "style"),
        help="Optionally evaluate only one category, such as clarity or style.",
    )
    parser.add_argument("--semantic-review", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        cases = load_cases(args.dataset)
        if args.split != "all":
            cases = [case for case in cases if case["split"] == args.split]
        if args.category:
            cases = [case for case in cases if case.get("category") == args.category]
        if not cases:
            raise ValueError(f"No cases found for split {args.split!r}")
        outputs, latencies = await run_rewrites(
            cases,
            args.endpoint,
            args.mode,
            local_model=args.local_model,
        )
        report = {
            "benchmark": "writeflow-coedit-rewrite",
            "split": args.split,
            "mode": args.mode,
            "execution": "in_process_local_model" if args.local_model else args.endpoint,
            "label_status_counts": {
                status: sum(case.get("label_status", "unspecified") == status for case in cases)
                for status in sorted({case.get("label_status", "unspecified") for case in cases})
            },
            "latency_p50_ms": _percentile(list(latencies.values()), 0.50),
            "latency_p95_ms": _percentile(list(latencies.values()), 0.95),
            **score_rewrites(cases, outputs, latencies, args.semantic_review),
        }
    except (OSError, ValueError, httpx.HTTPError) as exc:
        print(f"Rewrite evaluation failed: {exc}", file=sys.stderr)
        return 2

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"Report written to {args.output}; cases={report['case_count']} "
        f"corrections={report['corrections']} "
        f"unnecessary_edits={report['unnecessary_edits']} "
        f"missed_issues={report['missed_issues']} "
        f"semantic_review={report['semantic_preservation']['status']}"
    )
    return 0


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return round(ordered[index], 2)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
