import unittest
from types import SimpleNamespace

from writeflow_atspi.text import (
    TextSnapshot,
    clip_rect_to_bounds,
    sentence_range,
    underline_spans_from_issues,
)


class SentenceRangeTests(unittest.TestCase):
    def test_selects_sentence_containing_caret(self):
        text = "First sentence.  This is the sentence to check! Last one."
        start, end = sentence_range(text, text.index("sentence to") + 4)
        self.assertEqual(text[start:end], "This is the sentence to check!")

    def test_handles_newline_boundaries(self):
        text = "First line.\nSecond line"
        start, end = sentence_range(text, len(text))
        self.assertEqual(text[start:end], "Second line")

    def test_selects_completed_sentence_when_caret_is_after_terminator(self):
        text = "This are a test sentence."
        start, end = sentence_range(text, len(text))
        self.assertEqual(text[start:end], text)

    def test_selects_completed_sentence_before_trailing_whitespace(self):
        text = "First sentence. This are a test sentence. "
        start, end = sentence_range(text, len(text))
        self.assertEqual(text[start:end], "This are a test sentence.")

    def test_returns_none_for_empty_or_invalid_caret(self):
        self.assertIsNone(sentence_range("", 0))
        self.assertIsNone(sentence_range("text", -1))
        self.assertIsNone(sentence_range("text", 5))

    def test_clip_rect_to_bounds_clamps_partially_visible_span(self):
        clipped = clip_rect_to_bounds((90, 110, 80, 18), (100, 100, 120, 40))
        self.assertEqual(clipped, (100, 110, 70, 18))
        self.assertIsNone(clip_rect_to_bounds((10, 10, 20, 18), (100, 100, 120, 40)))

    def test_underline_spans_from_issues_uses_range_and_char_fallbacks(self):
        class FakeText:
            def getRangeExtents(self, start, end, coords):
                del coords
                if start == 10 and end == 13:
                    return SimpleNamespace(x=120, y=140, width=28, height=18)
                return SimpleNamespace(x=0, y=0, width=0, height=0)

            def getCharacterExtents(self, offset, coords):
                del coords
                return (200 + (offset - 15) * 8, 140, 8, 18)

        class FakeComponent:
            def getExtents(self, coords):
                del coords
                return (100, 100, 300, 120)

        class FakeAccessible:
            def queryComponent(self):
                return FakeComponent()

            def queryText(self):
                return FakeText()

        snapshot = TextSnapshot(
            accessible=FakeAccessible(),
            start=10,
            end=22,
            text="teh quick fox",
            context_start=0,
            context_end=30,
            context="Prefix: teh quick fox",
            caret=22,
        )
        atspi = SimpleNamespace(DESKTOP_COORDS=0)
        issues = [
            {
                "offset": 0,
                "length": 3,
                "category": "Spelling",
                "message": "Typo",
                "replacements": ["the"],
            },
            {
                "offset": 5,
                "length": 4,
                "category": "Clarity",
                "message": "Word choice",
                "replacements": ["fast"],
            },
        ]
        bounds, spans = underline_spans_from_issues(snapshot, issues, atspi)
        self.assertEqual(bounds, (100, 100, 300, 120))
        self.assertEqual(len(spans), 2)
        self.assertEqual((spans[0].x, spans[0].y, spans[0].width, spans[0].height), (120, 140, 28, 18))
        self.assertEqual(spans[0].category, "Spelling")
        self.assertEqual(spans[0].replacement, "the")
        self.assertEqual((spans[1].x, spans[1].y, spans[1].width, spans[1].height), (200, 140, 32, 18))
        self.assertEqual(spans[1].category, "Clarity")


if __name__ == "__main__":
    unittest.main()
