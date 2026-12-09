import unittest
from pathlib import Path

from scripts.evaluate_quality import (
    load_cases,
    score_case,
    summarize,
    summarize_label_status,
)


class TestQualityEvaluation(unittest.TestCase):
    def test_correct_suggestion_is_true_positive(self):
        case = {
            "text": "He don't need a copy.",
            "expected_issues": [
                {
                    "acceptable_suggestions": [
                        {"original": "He don't", "replacements": ["He doesn't"]},
                        {"original": "do", "replacements": ["does"]},
                    ]
                }
            ],
        }
        predictions = [{"offset": 0, "length": 8, "replacements": ["He doesn't"]}]
        self.assertEqual(
            score_case(case, predictions),
            {"true_positives": 1, "false_positives": 0, "false_negatives": 0},
        )

    def test_partial_provider_span_can_match_accepted_alternative(self):
        case = {
            "text": "He don't need a copy.",
            "expected_issues": [
                {
                    "acceptable_suggestions": [
                        {"original": "He don't", "replacements": ["He doesn't"]},
                        {"original": "do", "replacements": ["does"]},
                    ]
                }
            ],
        }
        predictions = [{"offset": 3, "length": 2, "replacements": ["does"]}]
        self.assertEqual(
            score_case(case, predictions),
            {"true_positives": 1, "false_positives": 0, "false_negatives": 0},
        )

    def test_partial_span_replacement_can_match_equivalent_full_sentence(self):
        cases_and_predictions = [
            (
                {
                    "text": "The user must to enter a password.",
                    "expected_issues": [
                        {
                            "acceptable_suggestions": [
                                {
                                    "original": "must to enter",
                                    "replacements": ["must enter"],
                                }
                            ]
                        }
                    ],
                },
                [
                    {
                        "offset": 9,
                        "length": len("must to"),
                        "replacements": ["must"],
                    }
                ],
            ),
            (
                {
                    "text": "Every participant have a separate number.",
                    "expected_issues": [
                        {
                            "acceptable_suggestions": [
                                {
                                    "original": "participant have",
                                    "replacements": ["participant has"],
                                }
                            ]
                        }
                    ],
                },
                [
                    {
                        "offset": 0,
                        "length": len("Every participant have"),
                        "replacements": ["Every participant has"],
                    }
                ],
            ),
        ]

        for case, predictions in cases_and_predictions:
            with self.subTest(text=case["text"]):
                self.assertEqual(
                    score_case(case, predictions),
                    {
                        "true_positives": 1,
                        "false_positives": 0,
                        "false_negatives": 0,
                    },
                )

    def test_wrong_replacement_counts_as_fp_and_fn(self):
        case = {
            "text": "We could of finish it.",
            "expected_issues": [
                {
                    "acceptable_suggestions": [
                        {"original": "could of", "replacements": ["could have"]}
                    ]
                }
            ],
        }
        predictions = [{"offset": 3, "length": 8, "replacements": ["could've"]}]
        self.assertEqual(
            score_case(case, predictions),
            {"true_positives": 0, "false_positives": 1, "false_negatives": 1},
        )

    def test_advisory_issue_can_be_valid_without_replacement(self):
        case = {
            "text": "The form was submitted yesterday.",
            "expected_issues": [
                {
                    "acceptable_suggestions": [
                        {
                            "original": "was submitted",
                            "replacements": [],
                            "allow_empty_replacements": True,
                        }
                    ]
                }
            ],
        }
        predictions = [{"offset": 9, "length": 13, "replacements": []}]
        self.assertEqual(
            score_case(case, predictions),
            {"true_positives": 1, "false_positives": 0, "false_negatives": 0},
        )

    def test_suggestion_on_clean_text_counts_as_false_positive(self):
        case = {"text": "This sentence is correct.", "expected_issues": []}
        predictions = [{"offset": 5, "length": 9, "replacements": ["sentence"]}]
        self.assertEqual(
            score_case(case, predictions),
            {"true_positives": 0, "false_positives": 1, "false_negatives": 0},
        )

    def test_starter_dataset_is_valid_and_has_both_splits(self):
        dataset = Path(__file__).resolve().parents[1] / "evaluation" / "starter.jsonl"
        cases = load_cases(dataset)
        self.assertEqual(len(cases), 104)
        self.assertEqual(sum(case["split"] == "development" for case in cases), 100)
        self.assertEqual(sum(case["split"] == "holdout" for case in cases), 4)
        self.assertEqual({case["split"] for case in cases}, {"development", "holdout"})

    def test_report_label_status_reflects_cases_and_mixed_statuses(self):
        reviewed = summarize_label_status(
            [{"label_status": "reviewed"}, {"label_status": "reviewed"}]
        )
        self.assertEqual(reviewed["label_status"], "reviewed")
        self.assertEqual(reviewed["label_status_counts"], {"reviewed": 2})

        mixed = summarize_label_status(
            [{"label_status": "reviewed"}, {"label_status": "draft"}]
        )
        self.assertEqual(mixed["label_status"], "mixed")
        self.assertEqual(
            mixed["label_status_counts"],
            {"draft": 1, "reviewed": 1},
        )

    def test_summary_handles_perfect_scores_and_latency(self):
        case = {
            "id": "case-1",
            "text": "He don't need it.",
            "expected_issues": [
                {
                    "acceptable_suggestions": [
                        {"original": "He don't", "replacements": ["He doesn't"]}
                    ]
                }
            ],
        }
        predictions = {
            "case-1": [
                {
                    "offset": 0,
                    "length": 8,
                    "replacements": ["He doesn't"],
                    "rule_id": "TEST_RULE",
                    "category": "Correctness",
                }
            ]
        }
        summary = summarize(
            [case],
            predictions,
            {"case-1": 12.5},
            {"case-1": {"status": "ok", "http_status": 200}},
        )
        self.assertEqual(summary["precision"], 1.0)
        self.assertEqual(summary["recall"], 1.0)
        self.assertEqual(summary["latency_p50_ms"], 12.5)
        self.assertEqual(summary["by_category"]["unspecified"]["case_count"], 1)
        self.assertEqual(summary["provider_status_counts"], {"ok": 1})
        self.assertEqual(summary["cases"][0]["provider_status"]["status"], "ok")
        self.assertEqual(
            summary["cases"][0]["predictions"],
            [
                {
                    "offset": 0,
                    "length": 8,
                    "replacements": ["He doesn't"],
                    "rule_id": "TEST_RULE",
                    "category": "Correctness",
                }
            ],
        )

    def test_style_cases_are_excluded_from_primary_scores(self):
        cases = [
            {
                "id": "grammar-1",
                "category": "grammar",
                "text": "He don't need it.",
                "expected_issues": [
                    {
                        "acceptable_suggestions": [
                            {"original": "don't", "replacements": ["doesn't"]}
                        ]
                    }
                ],
            },
            {
                "id": "style-1",
                "category": "style",
                "text": "The meeting is at 9:30 AM, on Monday.",
                "expected_issues": [
                    {
                        "acceptable_suggestions": [
                            {"original": ",", "replacements": [""]}
                        ]
                    }
                ],
            },
        ]
        summary = summarize(
            cases,
            {
                "grammar-1": [
                    {"offset": 3, "length": 5, "replacements": ["doesn't"]}
                ],
                "style-1": [],
            },
            {"grammar-1": 10.0, "style-1": 20.0},
        )

        self.assertEqual(summary["case_count"], 2)
        self.assertEqual(summary["scored_case_count"], 1)
        self.assertEqual(summary["word_count"], 4)
        self.assertEqual(summary["total_word_count"], 13)
        self.assertEqual(summary["true_positives"], 1)
        self.assertEqual(summary["false_negatives"], 0)
        self.assertEqual(summary["by_category"]["style"]["false_negatives"], 1)
        self.assertEqual(summary["style_metrics"]["recall"], 0.0)


if __name__ == "__main__":
    unittest.main()
