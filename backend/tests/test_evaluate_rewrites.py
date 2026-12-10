import unittest

from scripts.evaluate_rewrites import rewrite_to_suggestions, score_rewrites


class TestRewriteEvaluation(unittest.TestCase):
    def test_inserted_punctuation_is_scored_against_the_affected_word(self):
        suggestions = rewrite_to_suggestions(
            "After the review ends we will publish the schedule.",
            "After the review ends, we will publish the schedule.",
        )
        self.assertEqual(
            suggestions,
            [
                {
                    "offset": 17,
                    "length": 4,
                    "replacements": ["ends,"],
                    "rule_id": "COEDIT_REWRITE",
                    "category": "Rewrite",
                }
            ],
        )

    def test_spelling_replacement_uses_complete_word_span(self):
        suggestions = rewrite_to_suggestions(
            "Please forward the reciept to the billing address.",
            "Please forward the receipt to the billing address.",
        )

        self.assertEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]["offset"], 19)
        self.assertEqual(suggestions[0]["length"], len("reciept"))
        self.assertEqual(suggestions[0]["replacements"], ["receipt"])

    def test_reports_corrections_misses_extraneous_edits_and_pending_semantics(self):
        cases = [
            {
                "id": "grammar-1",
                "category": "grammar",
                "text": "Each contractor have a code.",
                "expected_issues": [
                    {
                        "acceptable_suggestions": [
                            {"original": "contractor have", "replacements": ["contractor has"]}
                        ]
                    }
                ],
            },
            {
                "id": "clean-1",
                "category": "clean_control",
                "text": "The release is ready.",
                "expected_issues": [],
            },
        ]
        report = score_rewrites(
            cases,
            {
                "grammar-1": "Each contractor has a code.",
                "clean-1": "The release is ready today.",
            },
            {"grammar-1": 10.0, "clean-1": 11.0},
        )

        self.assertEqual(report["corrections"], 1)
        self.assertEqual(report["missed_issues"], 0)
        self.assertEqual(report["unnecessary_edits"], 1)
        self.assertEqual(
            report["semantic_preservation"],
            {
                "status": "pending_manual_review",
                "reviewed_count": 0,
                "preserved": 0,
                "not_preserved": 0,
                "pending_case_ids": ["clean-1", "grammar-1"],
            },
        )


if __name__ == "__main__":
    unittest.main()
