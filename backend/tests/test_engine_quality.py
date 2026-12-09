import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.engine import check_with_languagetool


class TestEngineQualityRegressions(unittest.TestCase):
    def test_spellchecker_does_not_flag_contraction_fragments(self):
        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(side_effect=RuntimeError("offline")),
            ):
                return await check_with_languagetool(
                    "He doesn't know why it didn't work, and I don't either."
                )

        issues = asyncio.run(run_check())
        self.assertFalse(any(issue.get("rule_id") == "SPELL_OFFLINE" for issue in issues))

    def test_critical_local_rule_wins_over_overlapping_provider_suggestion(self):
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "matches": [
                    {
                        "offset": 0,
                        "length": len("You tiring"),
                        "message": "Possible verb form issue",
                        "replacements": [{"value": "You're tiring"}],
                        "rule": {
                            "id": "PROVIDER_VERB_FORM",
                            "issueType": "grammar",
                        },
                    }
                ]
            },
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(
                    "You tiring to summarize the discussion."
                )

        issues = asyncio.run(run_check())
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["replacements"], ["You are trying"])

    def test_provider_http_failure_is_reported_in_diagnostics(self):
        response = SimpleNamespace(status_code=503)
        diagnostics = {}

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(
                    "A simple test sentence.",
                    diagnostics=diagnostics,
                )

        asyncio.run(run_check())
        self.assertEqual(
            diagnostics["languagetool"],
            {"status": "http_error", "http_status": 503},
        )

    def test_provider_exception_is_reported_without_exposing_exception_text(self):
        diagnostics = {}

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(side_effect=RuntimeError("private endpoint detail")),
            ):
                return await check_with_languagetool(
                    "A simple test sentence.",
                    diagnostics=diagnostics,
                )

        asyncio.run(run_check())
        self.assertEqual(
            diagnostics["languagetool"],
            {"status": "error", "error_type": "RuntimeError"},
        )

    def test_spellchecker_skips_urls_internal_names_and_en_gb_spellings(self):
        text = "We sent the report to Priya at https://example.com/help. The colour scheme is ready."

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(side_effect=RuntimeError("offline")),
            ):
                return await check_with_languagetool(text, lang="en-GB")

        issues = asyncio.run(run_check())
        flagged = {
            text[issue["offset"]:issue["offset"] + issue["length"]].casefold()
            for issue in issues
            if issue.get("rule_id") == "SPELL_OFFLINE"
        }
        self.assertTrue({"priya", "https", "colour"}.isdisjoint(flagged))

    def test_provider_spelling_matches_skip_urls_technical_terms_and_uk_spellings(self):
        text = "See https://example.com/help. FastAPI uses SQLAlchemy. The colour scheme is ready."
        spans = [
            ("https", "PROVIDER_URL_WORD"),
            ("FastAPI", "MORFOLOGIK_RULE_EN_US"),
            ("SQLAlchemy", "MORFOLOGIK_RULE_EN_US"),
            ("colour", "OXFORD_SPELLING_Z_NOT_S"),
        ]
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "matches": [
                    {
                        "offset": text.index(original),
                        "length": len(original),
                        "message": "Possible spelling issue",
                        "replacements": [{"value": "replacement"}],
                        "rule": {
                            "id": rule_id,
                            "issueType": "style"
                            if rule_id.startswith("OXFORD_SPELLING_Z_NOT_S")
                            else "misspelling",
                        },
                    }
                    for original, rule_id in spans
                ]
            },
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text, lang="en-GB")

        issues = asyncio.run(run_check())
        self.assertFalse(any(issue.get("rule_id") in {rule for _, rule in spans} for issue in issues))

    def test_common_subject_verb_and_yesterday_tense_errors(self):
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"matches": []},
        )

        async def run_check(text):
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        incorrect = (
            "Survey results shows a clear trend. "
            "Each option have a separate cost. "
            "Yesterday, we send the revised proposal."
        )
        issues = asyncio.run(run_check(incorrect))
        issues_by_rule = {issue["rule_id"]: issue for issue in issues}

        expected = {
            "PLURAL_SUBJECT_AGREEMENT": ("results shows", ["results show"]),
            "SINGULAR_DETERMINER_AGREEMENT": (
                "Each option have",
                ["Each option has"],
            ),
            "PAST_TENSE_AFTER_YESTERDAY": ("send", ["sent"]),
        }
        for rule_id, (original, replacements) in expected.items():
            issue = issues_by_rule[rule_id]
            self.assertEqual(
                incorrect[issue["offset"]:issue["offset"] + issue["length"]],
                original,
            )
            self.assertEqual(issue["replacements"], replacements)

        correct = (
            "Survey results show a clear trend. "
            "Each option has a separate cost. "
            "Yesterday, we sent the revised proposal."
        )
        correct_issues = asyncio.run(run_check(correct))
        self.assertFalse(
            any(issue.get("rule_id") in expected for issue in correct_issues)
        )

    def test_required_punctuation_rules_and_clean_controls(self):
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"matches": []},
        )

        async def run_check(text):
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        incorrect = (
            "When the meeting ended we sent the summary. "
            "Although the draft was brief it covered the key points. "
            "Please review the summary and, send your feedback. "
            "The proposal, is ready for review. "
            "Before you publish the page please check the links. "
            "The report is complete, it includes the final numbers. "
            "The final draft is ready however the summary needs revision."
        )
        issues = asyncio.run(run_check(incorrect))
        punctuation_issues = [
            issue for issue in issues
            if issue["rule_id"] in {
                "COMMA_AFTER_INTRODUCTORY_CLAUSE",
                "COMMA_AFTER_COORDINATING_CONJUNCTION",
                "COMMA_BETWEEN_SUBJECT_PREDICATE",
                "COMMA_SPLICE",
                "HOWEVER_CLAUSE_PUNCTUATION",
            }
        ]
        rule_counts = {}
        for issue in punctuation_issues:
            rule_counts[issue["rule_id"]] = rule_counts.get(issue["rule_id"], 0) + 1
        self.assertEqual(
            rule_counts,
            {
                "COMMA_AFTER_INTRODUCTORY_CLAUSE": 3,
                "COMMA_AFTER_COORDINATING_CONJUNCTION": 1,
                "COMMA_BETWEEN_SUBJECT_PREDICATE": 1,
                "COMMA_SPLICE": 1,
                "HOWEVER_CLAUSE_PUNCTUATION": 1,
            },
        )

        correct = (
            "When the meeting ended, we sent the summary. "
            "Although the draft was brief, it covered the key points. "
            "Please review the summary and send your feedback. "
            "The proposal is ready for review. "
            "Before you publish the page, please check the links. "
            "The report is complete; it includes the final numbers. "
            "The final draft is ready; however, the summary needs revision. "
            "The meeting is at 9:30 AM, on Monday. "
            "We checked the figures, and updated the chart."
        )
        correct_issues = asyncio.run(run_check(correct))
        self.assertFalse(
            any(
                issue["rule_id"] in {
                    "COMMA_AFTER_INTRODUCTORY_CLAUSE",
                    "COMMA_AFTER_COORDINATING_CONJUNCTION",
                    "COMMA_BETWEEN_SUBJECT_PREDICATE",
                    "COMMA_SPLICE",
                    "HOWEVER_CLAUSE_PUNCTUATION",
                }
                for issue in correct_issues
            )
        )


if __name__ == "__main__":
    unittest.main()
