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
        text = (
            "We sent the report to Priya at https://example.com/help. "
            "The onboarding flow and roadmap are ready; the colour scheme is approved. "
            "The admin guide explains how the app verifies the checksum before the webinar."
        )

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
        self.assertTrue(
            {
                "priya", "https", "colour", "onboarding", "roadmap",
                "admin", "app", "checksum", "webinar",
            }.isdisjoint(flagged)
        )

    def test_possessive_provider_rule_does_not_flag_the_verb_answers(self):
        text = (
            "Our support team answers customer tickets. "
            "The clients feedback was useful."
        )
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "matches": [
                    {
                        "offset": text.index("answers"),
                        "length": len("answers"),
                        "message": "Possible missing apostrophe.",
                        "replacements": [
                            {"value": "answers'"},
                            {"value": "answer's"},
                        ],
                        "rule": {
                            "id": "POSSESSIVE_APOSTROPHE",
                            "issueType": "misspelling",
                        },
                    },
                    {
                        "offset": text.index("clients"),
                        "length": len("clients"),
                        "message": "Possible missing apostrophe.",
                        "replacements": [
                            {"value": "clients'"},
                            {"value": "client's"},
                        ],
                        "rule": {
                            "id": "POSSESSIVE_APOSTROPHE",
                            "issueType": "misspelling",
                        },
                    },
                ]
            },
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        issues = asyncio.run(run_check())
        self.assertEqual(len(issues), 1)
        self.assertEqual(
            text[issues[0]["offset"]:issues[0]["offset"] + issues[0]["length"]],
            "clients",
        )

    def test_provider_spelling_matches_skip_urls_technical_terms_and_uk_spellings(self):
        text = (
            "See https://example.com/help. FastAPI uses SQLAlchemy. "
            "The onboarding guide is ready; the colour scheme is approved."
        )
        spans = [
            ("https", "PROVIDER_URL_WORD"),
            ("FastAPI", "MORFOLOGIK_RULE_EN_US"),
            ("SQLAlchemy", "MORFOLOGIK_RULE_EN_US"),
            ("onboarding", "MORFOLOGIK_RULE_EN_US"),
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

    def test_passive_advisory_requires_contextual_clarity(self):
        text = (
            "The onboarding flow was simplified overnight. "
            "The report was approved by the committee."
        )
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"matches": []},
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        issues = asyncio.run(run_check())
        self.assertFalse(
            any(issue.get("rule_id") == "STYLE_PASSIVE_VOICE" for issue in issues)
        )

    def test_optional_double_check_hyphenation_is_suppressed(self):
        text = "Please double check the grammar."
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {
                "matches": [
                    {
                        "offset": text.index("double check"),
                        "length": len("double check"),
                        "message": "Consider hyphenating this phrase.",
                        "replacements": [{"value": "double-check"}],
                        "rule": {"id": "DOUBLE_HYPHEN", "issueType": "style"},
                    }
                ]
            },
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        issues = asyncio.run(run_check())
        self.assertFalse(any(issue.get("rule_id") == "DOUBLE_HYPHEN" for issue in issues))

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

    def test_followup_grammar_rules_and_correct_controls(self):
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
            "The number of delayed responses have increased since noon. "
            "The samples was delivered to the archive. "
            "This device don't save the configuration. "
            "The analyst asked where did the shipment go."
        )
        issues = asyncio.run(run_check(incorrect))
        expected = {
            "THE_NUMBER_AGREEMENT": ("have", ["has"]),
            "PLURAL_SUBJECT_AGREEMENT": ("samples was", ["samples were"]),
            "SINGULAR_SUBJECT_DONT": (
                "This device don't",
                ["This device doesn't"],
            ),
            "INDIRECT_QUESTION_WORD_ORDER": (
                "where did the shipment go",
                ["where the shipment went"],
            ),
        }
        issues_by_rule = {issue["rule_id"]: issue for issue in issues}
        for rule_id, (original, replacements) in expected.items():
            issue = issues_by_rule[rule_id]
            self.assertEqual(
                incorrect[issue["offset"]:issue["offset"] + issue["length"]],
                original,
            )
            self.assertEqual(issue["replacements"], replacements)

        correct = (
            "The number of delayed responses has increased since noon. "
            "The samples were delivered to the archive. "
            "This device doesn't save the configuration. "
            "The analyst asked where the shipment went."
        )
        correct_issues = asyncio.run(run_check(correct))
        self.assertFalse(any(issue.get("rule_id") in expected for issue in correct_issues))

    def test_followup_punctuation_rules_and_correct_controls(self):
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
            "Once deployment finishes we will verify the connection. "
            "The build is ready, the workers are idle. "
            "The connection is stable, however, the dashboard shows a warning. "
            "Please review the summary and, save a copy. "
            "The project brief, is ready for circulation. "
            "Before you publish the update please check the links."
        )
        issues = asyncio.run(run_check(incorrect))
        punctuation_issues = [
            issue for issue in issues
            if issue["rule_id"] in {
                "COMMA_AFTER_INTRODUCTORY_CLAUSE",
                "COMMA_SPLICE",
                "HOWEVER_CLAUSE_PUNCTUATION",
                "COMMA_AFTER_COORDINATING_CONJUNCTION",
                "COMMA_BETWEEN_SUBJECT_PREDICATE",
            }
        ]
        rule_counts = {}
        for issue in punctuation_issues:
            rule_counts[issue["rule_id"]] = rule_counts.get(issue["rule_id"], 0) + 1
        self.assertEqual(
            rule_counts,
            {
                "COMMA_AFTER_INTRODUCTORY_CLAUSE": 2,
                "COMMA_SPLICE": 1,
                "HOWEVER_CLAUSE_PUNCTUATION": 1,
                "COMMA_AFTER_COORDINATING_CONJUNCTION": 1,
                "COMMA_BETWEEN_SUBJECT_PREDICATE": 1,
            },
        )
        intro_spans = {
            incorrect[issue["offset"]:issue["offset"] + issue["length"]]
            for issue in punctuation_issues
            if issue["rule_id"] == "COMMA_AFTER_INTRODUCTORY_CLAUSE"
        }
        self.assertEqual(intro_spans, {"finishes", "update"})

        correct = (
            "Once deployment finishes, we will verify the connection. "
            "The build is ready; the workers are idle. "
            "The connection is stable; however, the dashboard shows a warning. "
            "Please review the summary and save a copy. "
            "The project brief is ready for circulation. "
            "Before you publish the update, please check the links."
        )
        correct_issues = asyncio.run(run_check(correct))
        self.assertFalse(
            any(issue["rule_id"] in rule_counts for issue in correct_issues)
        )

    def test_followup_clarity_patterns(self):
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"matches": []},
        )
        text = (
            "We made an assessment of the fallback procedure. "
            "The chart provides an indication of monthly demand. "
            "We will conduct a review of the incident timeline."
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        issues = asyncio.run(run_check())
        clarity_issues = [
            issue for issue in issues
            if issue.get("rule_id") == "STYLE_CONCISENESS"
        ]
        detected = {
            (
                text[issue["offset"]:issue["offset"] + issue["length"]],
                tuple(issue["replacements"]),
            )
            for issue in clarity_issues
        }
        self.assertEqual(
            detected,
            {
                ("made an assessment of", ("assessed",)),
                ("provides an indication of", ("indicates",)),
                ("conduct a review of", ("review",)),
            },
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

    def test_reviewed_punctuation_misses_are_detected(self):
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

        text = (
            "The server restarted, we need to verify the active sessions. "
            "The build succeeded however the integration tests were skipped. "
            "When the upload finishes we will notify the customer. "
            "Before you close the ticket please attach the error logs."
        )
        issues = asyncio.run(run_check(text))
        rule_ids = {issue["rule_id"] for issue in issues}
        self.assertTrue(
            {
                "COMMA_SPLICE",
                "HOWEVER_CLAUSE_PUNCTUATION",
                "COMMA_AFTER_INTRODUCTORY_CLAUSE",
            }.issubset(rule_ids)
        )

    def test_introductory_clause_comma_before_imperative(self):
        incorrect = "Before you deploy the app test it on staging."
        correct = "Before you deploy the app, test it on staging."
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

        issues = asyncio.run(run_check(incorrect))
        comma_issue = next(
            issue for issue in issues
            if issue.get("rule_id") == "COMMA_AFTER_INTRODUCTORY_CLAUSE"
        )
        self.assertEqual(
            incorrect[comma_issue["offset"]:comma_issue["offset"] + comma_issue["length"]],
            "app",
        )
        correct_issues = asyncio.run(run_check(correct))
        self.assertFalse(
            any(
                issue.get("rule_id") == "COMMA_AFTER_INTRODUCTORY_CLAUSE"
                for issue in correct_issues
            )
        )

    def test_yesterday_receive_uses_past_tense(self):
        text = "Yesterday I receive an email from the regional support team."
        response = SimpleNamespace(
            status_code=200,
            json=lambda: {"matches": []},
        )

        async def run_check():
            with patch(
                "app.engine.httpx.AsyncClient.post",
                new=AsyncMock(return_value=response),
            ):
                return await check_with_languagetool(text)

        issues = asyncio.run(run_check())
        issue = next(
            issue for issue in issues
            if issue.get("rule_id") == "PAST_TENSE_AFTER_YESTERDAY"
        )
        self.assertEqual(
            text[issue["offset"]:issue["offset"] + issue["length"]],
            "receive",
        )
        self.assertEqual(issue["replacements"], ["received"])


if __name__ == "__main__":
    unittest.main()
