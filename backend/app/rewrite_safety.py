import re


_ABBREVIATIONS = ("Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "Sr.", "Jr.", "vs.", "etc.", "i.e.", "e.g.")

MODE_INSTRUCTIONS = {
    "fluent": (
        "Correct only clear spelling, grammar, and punctuation errors. Preserve the original meaning, "
        "tense, names, facts, and correct wording; do not add information. Use a semicolon "
        "before 'however' when it joins independent clauses."
    ),
    "professional": (
        "Rewrite in a professional tone without changing the meaning, tense, names, or facts."
    ),
    "concise": (
        "Make this text concise while preserving the meaning and all necessary information."
    ),
    "executive": (
        "Rewrite in a crisp, confident, executive-ready tone without changing the meaning, tense, names, or facts."
    ),
    "casual": (
        "Rewrite in a friendly, natural, conversational tone while fixing grammar and preserving the meaning."
    ),
    "academic": (
        "Rewrite in a formal, precise academic tone without changing the meaning, tense, names, or facts."
    ),
    "clarity": (
        "Make this text clear and concise without changing the meaning, tense, names, or facts."
    ),
    "style": (
        "Improve the style without changing the meaning, tense, names, or facts."
    ),
}


def build_rewrite_prompt(text: str, mode: str = "fluent") -> str:
    instruction = MODE_INSTRUCTIONS.get(mode, MODE_INSTRUCTIONS["fluent"])
    return (
        f"{instruction} Return only the edited text, without quotes or explanation. "
        "If no edit is needed, return the input unchanged.\n"
        f"Text:\n{text}"
    )


def _sentence_terminators(text: str) -> list[str]:
    protected = text
    for abbreviation in _ABBREVIATIONS:
        protected = re.sub(
            re.escape(abbreviation),
            lambda match: match.group(0).replace(".", "\uE000"),
            protected,
            flags=re.IGNORECASE,
        )
    return [
        match.group(0)
        for match in re.finditer(r"[.!?]+(?=\s+|\n+|$)", protected)
    ]


def preserve_sentence_terminators(original: str, rewritten_parts: list[str]) -> str:
    terminators = _sentence_terminators(original)
    if not rewritten_parts:
        return ""

    if len(terminators) != len(rewritten_parts) and terminators:
        terminators = [""] * (len(rewritten_parts) - 1) + [terminators[-1]]
    elif not terminators:
        terminators = [""] * len(rewritten_parts)

    preserved = []
    for part, terminator in zip(rewritten_parts, terminators):
        fixed = part.rstrip()
        if terminator:
            fixed = re.sub(r"[.!?]+$", "", fixed) + terminator
        preserved.append(fixed)
    return " ".join(preserved)
