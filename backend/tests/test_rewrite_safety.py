import unittest

from app.rewrite_safety import build_rewrite_prompt, preserve_sentence_terminators


class TestRewriteSafety(unittest.TestCase):
    def test_prompts_require_faithful_fluent_corrections(self):
        prompt = build_rewrite_prompt("Each contractor have an access code.")

        self.assertIn("Preserve the original meaning, tense", prompt)
        self.assertIn("do not add information", prompt)
        self.assertIn("return the input unchanged", prompt)
        self.assertIn("before 'however'", prompt)

    def test_clarity_mode_is_available_and_unknown_modes_remain_fluent(self):
        clarity = build_rewrite_prompt("The team made an assessment.", "clarity")
        unknown = build_rewrite_prompt("The team made an assessment.", "unknown")

        self.assertIn("clear and concise", clarity)
        self.assertIn("Correct only clear spelling, grammar, and punctuation errors", unknown)

    def test_preserves_missing_sentence_final_period(self):
        self.assertEqual(
            preserve_sentence_terminators(
                "The draft is ready.",
                ["The draft is ready"],
            ),
            "The draft is ready.",
        )

    def test_preserves_each_sentence_terminator(self):
        self.assertEqual(
            preserve_sentence_terminators(
                "First sentence! Second sentence?",
                ["First sentence.", "Second sentence"],
            ),
            "First sentence! Second sentence?",
        )

    def test_does_not_treat_abbreviation_period_as_sentence_end(self):
        self.assertEqual(
            preserve_sentence_terminators(
                "Dr. Singh reviewed the report.",
                ["Dr. Singh reviewed the report"],
            ),
            "Dr. Singh reviewed the report.",
        )


if __name__ == "__main__":
    unittest.main()
