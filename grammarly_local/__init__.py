"""
Grammarly Local — Sovereign Offline Grammar, Spell, Clarity, and Style Suite.
100% Local, Air-Gapped, Zero Cloud API Dependency.
"""

from .engine import GrammarlyLocalEngine
from .readability import analyze_readability
from .rules import detect_style_issues, detect_tone

__all__ = [
    "GrammarlyLocalEngine",
    "analyze_readability",
    "detect_style_issues",
    "detect_tone",
]