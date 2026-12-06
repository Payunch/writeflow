"""
Readability and Text Statistics Engine for Grammarly Local.
Calculates Flesch Reading Ease, Flesch-Kincaid Grade, Gunning Fog,
syllable counts, vocabulary richness, and reading/speaking times.
"""
import re
import math
from typing import Dict, Any, List

def count_syllables(word: str) -> int:
    """Accurate English syllable estimation using vowel group counting."""
    word = word.lower().strip()
    if not word:
        return 0
    if len(word) <= 3:
        return 1

    # Remove non-alpha
    clean = re.sub(r"[^a-z]", "", word)
    if not clean:
        return 0

    # Count vowel groups
    vowels = "aeiouy"
    count = 0
    prev_vowel = False
    for char in clean:
        is_vowel = char in vowels
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel

    # Adjust for silent 'e'
    if clean.endswith("e") and not clean.endswith("le") and len(clean) > 2:
        count = max(1, count - 1)
    
    # Adjust for 'ed' endings
    if clean.endswith("ed") and not clean.endswith("ted") and not clean.endswith("ded"):
        count = max(1, count - 1)

    return max(1, count)

def split_sentences(text: str) -> List[str]:
    """Split text into sentences handling common abbreviations."""
    clean = text.strip()
    if not clean:
        return []
    # Avoid splitting on Mr. Mrs. Dr. etc.
    abbrev_safe = re.sub(r"\b(Mr|Mrs|Ms|Dr|Prof|Sr|Jr|vs|etc|i\.e|e\.g)\.", r"\1<DOT>", clean)
    raw_sentences = re.split(r"[.!?]+(?:\s+|\n+|$)", abbrev_safe)
    sentences = [s.replace("<DOT>", ".").strip() for s in raw_sentences if s.strip()]
    return sentences or [clean]

def split_words(text: str) -> List[str]:
    """Extract alphabetical words from text."""
    return re.findall(r"\b[A-Za-z]+(?:'[A-Za-z]+)?\b", text)

def analyze_readability(text: str) -> Dict[str, Any]:
    """Calculate comprehensive readability and engagement metrics."""
    words = split_words(text)
    sentences = split_sentences(text)
    char_count = len(text)
    char_no_spaces = len(re.sub(r"\s+", "", text))
    word_count = len(words)
    sentence_count = len(sentences)

    if word_count == 0 or sentence_count == 0:
        return {
            "score": 100,
            "flesch_reading_ease": 100.0,
            "flesch_kincaid_grade": 0.0,
            "gunning_fog": 0.0,
            "word_count": 0,
            "sentence_count": 0,
            "character_count": char_count,
            "character_no_spaces": char_no_spaces,
            "reading_time_sec": 0,
            "speaking_time_sec": 0,
            "avg_sentence_length": 0.0,
            "avg_word_length": 0.0,
            "readability_label": "Very Easy",
            "vocabulary_diversity": 1.0,
        }

    total_syllables = sum(count_syllables(w) for w in words)
    complex_words = sum(1 for w in words if count_syllables(w) >= 3)

    # 1. Flesch Reading Ease (0 to 100+)
    # 206.835 - 1.015 * (words / sentences) - 84.6 * (syllables / words)
    asl = word_count / max(1, sentence_count)  # average sentence length
    asw = total_syllables / max(1, word_count) # average syllables per word
    fre = 206.835 - (1.015 * asl) - (84.6 * asw)
    fre = max(0.0, min(100.0, fre))

    # 2. Flesch-Kincaid Grade Level
    # 0.39 * (words / sentences) + 11.8 * (syllables / words) - 15.59
    fkg = (0.39 * asl) + (11.8 * asw) - 15.59
    fkg = max(0.0, fkg)

    # 3. Gunning Fog Index
    # 0.4 * ((words / sentences) + 100 * (complex_words / words))
    pct_complex = (complex_words / max(1, word_count)) * 100
    fog = 0.4 * (asl + pct_complex)

    # Readability Label
    if fre >= 90:
        label = "Very Easy (5th grade)"
    elif fre >= 80:
        label = "Easy (6th grade)"
    elif fre >= 70:
        label = "Fairly Easy (7th grade)"
    elif fre >= 60:
        label = "Standard (8th-9th grade)"
    elif fre >= 50:
        label = "Fairly Difficult (High School)"
    elif fre >= 30:
        label = "Difficult (College level)"
    else:
        label = "Very Confusing (Professional/Academic)"

    # Reading & speaking time
    # Average adult reading speed: 220 words per minute
    # Average adult speaking speed: 130 words per minute
    reading_sec = round((word_count / 220) * 60)
    speaking_sec = round((word_count / 130) * 60)

    # Vocabulary diversity (type-token ratio)
    unique_words = len(set(w.lower() for w in words))
    ttr = round(unique_words / max(1, word_count), 2)

    avg_word_len = round(sum(len(w) for w in words) / max(1, word_count), 1)

    return {
        "score": round(fre),
        "flesch_reading_ease": round(fre, 1),
        "flesch_kincaid_grade": round(fkg, 1),
        "gunning_fog": round(fog, 1),
        "word_count": word_count,
        "sentence_count": sentence_count,
        "character_count": char_count,
        "character_no_spaces": char_no_spaces,
        "reading_time_sec": reading_sec,
        "speaking_time_sec": speaking_sec,
        "avg_sentence_length": round(asl, 1),
        "avg_word_length": avg_word_len,
        "readability_label": label,
        "vocabulary_diversity": ttr,
    }