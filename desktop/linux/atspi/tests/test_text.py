import unittest

from writeflow_atspi.text import sentence_range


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


if __name__ == "__main__":
    unittest.main()
