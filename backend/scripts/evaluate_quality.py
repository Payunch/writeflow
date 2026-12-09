"""Score the synthetic writing-quality starter set against WriteFlow suggestions.

The engine sends each example to the configured LanguageTool endpoint when
--allow-external-provider is supplied. Use only synthetic or approved text.
"""
import argparse
import asyncio
from collections import Counter, defaultdict
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.engine import check_with_languagetool  # noqa: E402

DEFAULT_DATASET = BACKEND_DIR / "evaluation" / "starter.jsonl"
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*")
SPAN_OVERLAP_THRESHOLD = 0.5


def load_cases(path: Path) -> list[dict[str, Any]]:
    cases = []
    seen_ids = set()
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {exc}") from exc

            required = {"id", "split", "dialect", "text", "expected_issues"}
            missing = required.difference(case)
            if missing:
                raise ValueError(f"{path}:{line_number}: missing fields: {sorted(missing)}")
            if case["id"] in seen_ids:
                raise ValueError(f"{path}:{line_number}: duplicate case id {case['id']!r}")
            if case["split"] not in {"development", "holdout"}:
                raise ValueError(f"{path}:{line_number}: split must be development or holdout")
            if case["dialect"] not in {"en-US", "en-GB"}:
                raise ValueError(f"{path}:{line_number}: unsupported dialect {case['dialect']!r}")
            if not isinstance(case["text"], str) or not case["text"].strip():
                raise ValueError(f"{path}:{line_number}: text must be a non-empty string")
            if not isinstance(case["expected_issues"], list):
                raise ValueError(f"{path}:{line_number}: expected_issues must be a list")

            seen_ids.add(case["id"])
            for expected in case["expected_issues"]:
                alternatives = expected.get("acceptable_suggestions", [])
                if not alternatives:
                    raise ValueError(
                        f"{path}:{line_number}: acceptable_suggestions must be a non-empty list"
                    )
                for alternative in alternatives:
                    original = alternative.get("original", "")
                    replacements = alternative.get("replacements", [])
                    if not original or case["text"].count(original) != 1:
                        raise ValueError(
                            f"{path}:{line_number}: suggestion original must occur exactly once"
                        )
                    if not isinstance(replacements, list) or not replacements:
                        if alternative.get("allow_empty_replacements") and replacements == []:
                            continue
                        raise ValueError(
                            f"{path}:{line_number}: suggestion replacements must be a non-empty list"
                        )
            cases.append(case)

    if not cases:
        raise ValueError(f"No benchmark cases found in {path}")
    return cases


def _normalized(value: str) -> str:
    return " ".join(value.casefold().split())


def _apply_replacement(text: str, start: int, end: int, replacement: str) -> str | None:
    if start < 0 or end < start or end > len(text):
        return None
    return text[:start] + replacement + text[end:]


def _overlap_ratio(expected_start: int, expected_end: int, prediction: dict[str, Any]) -> float:
    predicted_start = prediction.get("offset", 0)
    predicted_end = predicted_start + prediction.get("length", 0)
    intersection = max(0, min(expected_end, predicted_end) - max(expected_start, predicted_start))
    shorter_span = min(expected_end - expected_start, predicted_end - predicted_start)
    return intersection / shorter_span if shorter_span > 0 else 0.0


def score_case(case: dict[str, Any], predictions: list[dict[str, Any]]) -> dict[str, int]:
    expected_issues = []
    for expected in case["expected_issues"]:
        alternatives = []
        for suggestion in expected["acceptable_suggestions"]:
            start = case["text"].find(suggestion["original"])
            alternatives.append(
                {
                    "start": start,
                    "end": start + len(suggestion["original"]),
                    "acceptable": {_normalized(item) for item in suggestion["replacements"]},
                    "acceptable_outputs": {
                        _normalized(
                            _apply_replacement(
                                case["text"],
                                start,
                                start + len(suggestion["original"]),
                                replacement,
                            )
                        )
                        for replacement in suggestion["replacements"]
                    },
                    "allow_empty_replacements": suggestion.get(
                        "allow_empty_replacements",
                        False,
                    ),
                }
            )
        expected_issues.append(alternatives)

    available = set(range(len(predictions)))
    true_positives = 0
    false_positives = 0
    false_negatives = 0

    for alternatives in expected_issues:
        candidates = []
        for index in available:
            replacements = {
                _normalized(value)
                for value in (predictions[index].get("replacements") or [])
            }
            for alternative in alternatives:
                ratio = _overlap_ratio(
                    alternative["start"],
                    alternative["end"],
                    predictions[index],
                )
                if ratio >= SPAN_OVERLAP_THRESHOLD:
                    predicted_start = predictions[index].get("offset", 0)
                    predicted_end = predicted_start + predictions[index].get("length", 0)
                    predicted_outputs = {
                        _normalized(output)
                        for replacement in (predictions[index].get("replacements") or [])
                        if (
                            output := _apply_replacement(
                                case["text"],
                                predicted_start,
                                predicted_end,
                                replacement,
                            )
                        )
                        is not None
                    }
                    valid_replacement = bool(
                        alternative["acceptable"].intersection(replacements)
                        or alternative["acceptable_outputs"].intersection(
                            predicted_outputs
                        )
                    )
                    if alternative["allow_empty_replacements"] and not replacements:
                        valid_replacement = True
                    candidates.append((index, ratio, valid_replacement))
        if not candidates:
            false_negatives += 1
            continue

        index, _, valid_replacement = max(
            candidates,
            key=lambda item: (item[2], item[1]),
        )
        available.remove(index)
        if valid_replacement:
            true_positives += 1
        else:
            false_positives += 1
            false_negatives += 1

    false_positives += len(available)
    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
    }


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return round(ordered[index], 2)


def summarize_label_status(cases: list[dict[str, Any]]) -> dict[str, Any]:
    counts = Counter(case.get("label_status", "unspecified") for case in cases)
    status = next(iter(counts)) if len(counts) == 1 else "mixed"
    return {
        "label_status": status,
        "label_status_counts": dict(sorted(counts.items())),
    }


def summarize(
    cases: list[dict[str, Any]],
    predictions_by_id: dict[str, list[dict[str, Any]]],
    latency_by_id: dict[str, float],
    provider_status_by_id: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    totals = {"true_positives": 0, "false_positives": 0, "false_negatives": 0}
    category_totals = defaultdict(
        lambda: {
            "case_count": 0,
            "word_count": 0,
            "true_positives": 0,
            "false_positives": 0,
            "false_negatives": 0,
        }
    )
    total_words = 0
    total_cases = 0
    case_results = []

    for case in cases:
        counts = score_case(case, predictions_by_id[case["id"]])
        word_count = len(WORD_RE.findall(case["text"]))
        category_name = case.get("category", "unspecified")
        category = category_totals[category_name]
        category["case_count"] += 1
        category["word_count"] += word_count
        for key in totals:
            category[key] += counts[key]
        total_words += word_count
        total_cases += 1
        if category_name != "style":
            for key in totals:
                totals[key] += counts[key]
        case_results.append(
            {
                "id": case["id"],
                "category": category_name,
                **counts,
                "latency_ms": round(latency_by_id[case["id"]], 2),
                "provider_status": (provider_status_by_id or {}).get(
                    case["id"],
                    {"status": "unknown"},
                ),
                "predictions": [
                    {
                        "offset": prediction.get("offset"),
                        "length": prediction.get("length"),
                        "replacements": prediction.get("replacements", []),
                        "rule_id": prediction.get("rule_id"),
                        "category": prediction.get("category"),
                    }
                    for prediction in predictions_by_id[case["id"]]
                ],
            }
        )

    tp = totals["true_positives"]
    fp = totals["false_positives"]
    fn = totals["false_negatives"]
    provider_statuses = provider_status_by_id or {}
    provider_status_counts = Counter(
        status.get("status", "unknown")
        for status in provider_statuses.values()
    )
    by_category = {}
    for name, result in category_totals.items():
        category_tp = result["true_positives"]
        category_fp = result["false_positives"]
        category_fn = result["false_negatives"]
        category_words = result["word_count"]
        by_category[name] = {
            **result,
            "precision": round(category_tp / (category_tp + category_fp), 4)
            if category_tp + category_fp
            else None,
            "recall": round(category_tp / (category_tp + category_fn), 4)
            if category_tp + category_fn
            else None,
            "false_positives_per_1000_words": round(
                category_fp * 1000 / category_words, 2
            )
            if category_words
            else None,
        }
    style_metrics = by_category.get(
        "style",
        {
            "case_count": 0,
            "word_count": 0,
            "true_positives": 0,
            "false_positives": 0,
            "false_negatives": 0,
            "precision": None,
            "recall": None,
            "false_positives_per_1000_words": 0.0,
        },
    )
    scored_word_count = total_words - style_metrics["word_count"]
    return {
        "case_count": total_cases,
        "scored_case_count": total_cases - style_metrics["case_count"],
        "word_count": scored_word_count,
        "total_word_count": total_words,
        **totals,
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "false_positives_per_1000_words": round(fp * 1000 / scored_word_count, 2)
        if scored_word_count
        else None,
        "style_metrics": style_metrics,
        "by_category": by_category,
        "provider_status_counts": dict(provider_status_counts),
        "provider_failed_case_ids": sorted(
            case_id
            for case_id, status in provider_statuses.items()
            if status.get("status") != "ok"
        ),
        "latency_p50_ms": _percentile(list(latency_by_id.values()), 0.50),
        "latency_p95_ms": _percentile(list(latency_by_id.values()), 0.95),
        "cases": case_results,
    }


async def run_cases(
    cases: list[dict[str, Any]],
) -> tuple[
    dict[str, list[dict[str, Any]]],
    dict[str, float],
    dict[str, dict[str, Any]],
]:
    predictions_by_id = {}
    latency_by_id = {}
    provider_status_by_id = {}
    for case in cases:
        started = time.perf_counter()
        diagnostics = {}
        predictions_by_id[case["id"]] = await check_with_languagetool(
            case["text"],
            lang=case["dialect"],
            diagnostics=diagnostics,
        )
        latency_by_id[case["id"]] = (time.perf_counter() - started) * 1000
        provider_status_by_id[case["id"]] = diagnostics.get(
            "languagetool",
            {"status": "unknown"},
        )
    return predictions_by_id, latency_by_id, provider_status_by_id


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--split",
        choices=("development", "holdout", "all"),
        default="development",
        help="Use development for iteration; keep holdout untouched until evaluation.",
    )
    parser.add_argument(
        "--allow-external-provider",
        action="store_true",
        help="Required: allow synthetic examples to be sent to configured LanguageTool.",
    )
    parser.add_argument("--output", type=Path, help="Optional path for a JSON report.")
    args = parser.parse_args()

    if not args.allow_external_provider:
        parser.error(
            "This runner calls the configured LanguageTool provider. "
            "Pass --allow-external-provider only for synthetic or approved text."
        )

    try:
        cases = load_cases(args.dataset)
        if args.split != "all":
            cases = [case for case in cases if case["split"] == args.split]
        if not cases:
            raise ValueError(f"No cases found for split {args.split!r}")
        predictions_by_id, latency_by_id, provider_status_by_id = await run_cases(cases)
    except (OSError, ValueError) as exc:
        print(f"Benchmark failed: {exc}", file=sys.stderr)
        return 2

    report = {
        "benchmark": "writeflow-general-english",
        **summarize_label_status(cases),
        "split": args.split,
        "note": (
            "Development results are diagnostic only; use a fresh, human-reviewed holdout "
            "after tuning is complete. Provider status is reported per case; results from "
            "failed provider requests are local-fallback results."
        ),
        **summarize(
            cases,
            predictions_by_id,
            latency_by_id,
            provider_status_by_id,
        ),
    }
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"Report written to {args.output}")
        print(
            f"cases={report['case_count']} precision={report['precision']} "
            f"recall={report['recall']} fp_per_1000_words="
            f"{report['false_positives_per_1000_words']} "
            f"p50_ms={report['latency_p50_ms']} p95_ms={report['latency_p95_ms']} "
            f"provider_status={report['provider_status_counts']}"
        )
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
