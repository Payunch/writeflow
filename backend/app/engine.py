import difflib
import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from .config import settings
from .rules import detect_grammar_issues, detect_style_issues

logger = logging.getLogger(__name__)

QWERTY_ADJACENT = {
    "q": {"w", "a", "s"}, "w": {"q", "e", "a", "s", "d"}, "e": {"w", "r", "s", "d", "f"},
    "r": {"e", "t", "d", "f", "g"}, "t": {"r", "y", "f", "g", "h"}, "y": {"t", "u", "g", "h", "j"},
    "u": {"y", "i", "h", "j", "k"}, "i": {"u", "o", "j", "k", "l"}, "o": {"i", "p", "k", "l"},
    "p": {"o", "l"}, "a": {"q", "w", "s", "z"}, "s": {"a", "w", "e", "d", "x", "z"},
    "d": {"s", "e", "r", "f", "c", "x"}, "f": {"d", "r", "t", "g", "v", "c"},
    "g": {"f", "t", "y", "h", "b", "v"}, "h": {"g", "y", "u", "j", "n", "b"},
    "j": {"h", "u", "i", "k", "m", "n"}, "k": {"j", "i", "o", "l", "m"}, "l": {"k", "o", "p"},
    "z": {"a", "s", "x"}, "x": {"z", "s", "d", "c"}, "c": {"x", "d", "f", "v"},
    "v": {"c", "f", "g", "b"}, "b": {"v", "g", "h", "n"}, "n": {"b", "h", "j", "m"},
    "m": {"n", "j", "k"},
}

ARCHAIC_OR_NONSENSICAL_WORDS = {
    "serfs", "nerfs", "pelfs", "wight", "fain", "quoth", "thou", "thee", "ye",
    "serf", "nerf", "pelf", "art", "dost", "hath", "tanta", "mrnas", "gravelly", "mensa",
    "sayer", "tees", "levo", "gaited", "seraphs", "seraph", "pipi", "hep", "goatees", "snowshoed", "wads", "reaming",
}

TECH_WHITELIST = {
    "ollama", "onnx", "sqlite", "sqlite3", "fastapi", "uvicorn", "pydantic", "pytest",
    "jsonl", "asyncio", "api", "apis", "nlp", "ocr", "gui", "cli", "regex", "posix",
    "linux", "jwt", "cors", "websocket", "ws", "grammarly", "chatgpt", "gemini", "claude",
    "github", "gitlab", "vscode", "docker", "kubernetes", "k8s", "ubuntu", "debian",
    "python", "rust", "golang", "typescript", "javascript", "google", "firefox", "chrome",
    "sqlalchemy", "writeflow", "repo", "repos", "sslip", "nginx", "pm2", "apk", "exe",
    "onboarding", "roadmap", "app", "admin", "checksum", "webinar",
}

POSSESSIVE_RULE_VERB_EXCEPTIONS = {"answers"}

BRITISH_ENGLISH_WORDS = {
    "colour", "colours", "colourful", "coloured", "colouring",
    "organisation", "organisations", "organise", "organises", "organised", "organising",
    "centre", "centres", "theatre", "theatres", "travelling", "cancelled",
    "favourite", "favourites", "neighbour", "neighbours", "labour", "licence",
    "defence", "analyse", "analysed", "analysing",
}
URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)

try:
    from spellchecker import SpellChecker
    _SPELL = SpellChecker()
    _SPELL.word_frequency.load_words(list(TECH_WHITELIST))
except Exception:
    _SPELL = None


def _rerank_spelling_candidates(orig: str, cands: List[str]) -> List[str]:
    orig_low = orig.lower()

    def score_candidate(cand: str) -> float:
        c_low = cand.lower()
        if c_low == orig_low:
            return -2.0
        base = difflib.SequenceMatcher(None, orig_low, c_low).ratio()
        if cand.isupper() and len(cand) > 1 and not orig.isupper():
            base -= 0.6
        if c_low in ARCHAIC_OR_NONSENSICAL_WORDS:
            base -= 0.5
        if len(orig_low) >= 3 and len(c_low) >= 3 and orig_low[:3] == c_low[:3]:
            base += 0.25
        elif len(orig_low) >= 2 and len(c_low) >= 2 and orig_low[:2] == c_low[:2]:
            base += 0.12
        s1, s2 = set(orig_low), set(c_low)
        base += (len(s1 & s2) / max(len(s1 | s2), 1)) * 0.25
        if len(orig_low) == len(c_low):
            diffs = [(a, b) for a, b in zip(orig_low, c_low) if a != b]
            if len(diffs) == 1:
                a, b = diffs[0]
                if a in QWERTY_ADJACENT and b in QWERTY_ADJACENT[a]:
                    base += 0.45
        return base

    filtered = [c for c in cands if c != orig and c.lower() not in ARCHAIC_OR_NONSENSICAL_WORDS]
    if orig and orig[0].isupper():
        filtered = [c.capitalize() if not c.isupper() else c for c in filtered]
    return sorted(filtered, key=score_candidate, reverse=True)


def _normalize_category(raw: str, rule_id: str = "") -> str:
    low = (raw or "").lower()
    rid = (rule_id or "").lower()
    if "spell" in low or "typo" in low or "morfologik" in rid or rid == "spell_offline":
        return "Spelling"
    if "clarity" in low or "passive" in low or "concis" in low or "wordi" in low:
        return "Clarity"
    if "delivery" in low:
        return "Delivery"
    if "style" in low or "tone" in low or "hedge" in low or "confid" in low:
        return "Style"
    return "Correctness"


def _overlaps_url(text: str, start: int, end: int) -> bool:
    return any(start < match.end() and end > match.start() for match in URL_PATTERN.finditer(text))


def _is_first_word_in_sentence(text: str, start: int) -> bool:
    prefix = text[:start]
    sentence_start = max(
        prefix.rfind("."),
        prefix.rfind("!"),
        prefix.rfind("?"),
        prefix.rfind("\n"),
    ) + 1
    return not prefix[sentence_start:].strip()


async def check_with_languagetool(
    text: str,
    lang: str = "en-US",
    diagnostics: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Stage 1: Fast rule-based spelling & grammar check via LanguageTool + offline rules."""
    issues: List[Dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                settings.LANGUAGETOOL_URL,
                data={"text": text, "language": lang},
            )
            if diagnostics is not None:
                diagnostics["languagetool"] = {
                    "status": "ok" if resp.status_code == 200 else "http_error",
                    "http_status": resp.status_code,
                }
            if resp.status_code == 200:
                matches = resp.json().get("matches", [])
                for m in matches:
                    rule = m.get("rule", {})
                    rule_id = rule.get("id", "")
                    raw_cat = rule.get("issueType") or rule.get("category", {}).get("name", "")
                    offset = m.get("offset", 0)
                    length = m.get("length", 0)
                    category = _normalize_category(raw_cat, rule_id)
                    original = text[offset:offset + length]
                    if rule_id == "DOUBLE_HYPHEN" and original.casefold() == "double check":
                        # The verb phrase is acceptable without a hyphen.
                        continue
                    if (
                        rule_id == "POSSESSIVE_APOSTROPHE"
                        and original.casefold() in POSSESSIVE_RULE_VERB_EXCEPTIONS
                    ):
                        continue
                    if (
                        lang == "en-GB"
                        and rule_id.startswith("OXFORD_SPELLING_Z_NOT_S")
                        and original.casefold() in BRITISH_ENGLISH_WORDS
                    ):
                        continue
                    if category == "Spelling" and (
                        original.casefold() in TECH_WHITELIST
                        or _overlaps_url(text, offset, offset + length)
                        or (
                            lang == "en-GB"
                            and original.casefold() in BRITISH_ENGLISH_WORDS
                        )
                    ):
                        continue
                    issues.append(
                        {
                            "offset": offset,
                            "length": length,
                            "message": m.get("message", ""),
                            "replacements": [r.get("value", "") for r in m.get("replacements", [])[:3]],
                            "rule_id": rule_id,
                            "category": category,
                        }
                    )
            else:
                logger.warning("LanguageTool returned HTTP %s", resp.status_code)
    except Exception as exc:
        if diagnostics is not None:
            diagnostics["languagetool"] = {
                "status": "error",
                "error_type": type(exc).__name__,
            }
        logger.warning("LanguageTool request failed (%s)", type(exc).__name__)

    try:
        for item in detect_grammar_issues(text) + detect_style_issues(text):
            repl = item.get("replacement") or item.get("replacements") or []
            if isinstance(repl, str):
                repl = [""] if repl.startswith("Remove") else [repl]
            rule_id = item.get("rule_id", item.get("category", "RULE"))
            issues.append(
                {
                    "offset": item.get("offset", 0),
                    "length": item.get("length", 0),
                    "message": item.get("message", ""),
                    "replacements": repl[:3],
                    "rule_id": rule_id,
                    "category": _normalize_category(item.get("category", ""), rule_id),
                    "severity": item.get("severity"),
                }
            )
    except Exception:
        pass

    try:
        if _SPELL is not None:
            for match in re.finditer(r"\b[a-zA-Z]{2,}\b", text):
                word = match.group(0)
                low = word.lower()
                if _overlaps_url(text, match.start(), match.end()):
                    continue
                if (
                    (match.start() > 0 and text[match.start() - 1] in "'\u2019")
                    or (match.end() < len(text) and text[match.end()] in "'\u2019")
                ):
                    continue
                if (
                    low in TECH_WHITELIST
                    or word.isupper()
                    or (lang == "en-GB" and low in BRITISH_ENGLISH_WORDS)
                    or (word[0].isupper() and not _is_first_word_in_sentence(text, match.start()))
                ):
                    continue
                if low not in _SPELL:
                    cands = list(_SPELL.candidates(low) or [])
                    ranked = _rerank_spelling_candidates(word, cands)
                    if not ranked:
                        corr = _SPELL.correction(low)
                        if corr and corr != low:
                            ranked = [word[0].upper() + corr[1:] if word[0].isupper() else corr]
                    if ranked:
                        issues.append(
                            {
                                "offset": match.start(),
                                "length": len(word),
                                "message": f"Possible spelling mistake: '{word}'",
                                "replacements": ranked[:3],
                                "rule_id": "SPELL_OFFLINE",
                                "category": "Spelling",
                            }
                        )
    except Exception:
        pass

    # Deduplicate overlapping spans so inline underlines render cleanly
    deduped: List[Dict[str, Any]] = []
    seen_spans: list[tuple[int, int]] = []
    issues.sort(key=lambda item: 0 if item.get("severity") == "critical" else 1)
    for iss in issues:
        start = iss.get("offset", 0)
        end = start + iss.get("length", 0)
        if end <= start:
            continue
        if any(not (end <= s or start >= e) for s, e in seen_spans):
            continue
        seen_spans.append((start, end))
        deduped.append(iss)

    deduped.sort(key=lambda x: x["offset"])
    return deduped


async def rewrite_with_llm(text: str, mode: str = "fluent", lang: str = "en-US") -> str:
    """Stage 2: Context-aware grammar, tense, punctuation, and style rewrite."""
    dialect = "British English (e.g. analyse, colour)" if lang == "en-GB" else "American English (e.g. analyze, color)"
    mode_instructions = {
        "fluent": f"Fix all spelling, grammar, tense, missing words, capitalization, and comma-splice errors in {dialect} so the writing is natural and accurate.",
        "professional": f"Rewrite into clear, polished, professional business {dialect} with zero grammar or punctuation errors.",
        "concise": f"Rewrite into direct, clear, concise {dialect} with zero grammar errors and no filler words.",
        "executive": f"Rewrite into crisp, confident, executive-ready {dialect} suitable for a CEO or leadership email.",
        "casual": f"Rewrite into friendly, natural, conversational {dialect} suitable for Slack or team chat, fixing all grammar errors.",
        "academic": f"Rewrite into formal, precise academic {dialect} with strong vocabulary and zero grammar errors.",
    }
    instruction = mode_instructions.get(mode, mode_instructions["fluent"])
    prompt = (
        f"You are an expert Grammarly-level editor. {instruction}\n"
        "Always fix auxiliary/tense mismatches (e.g. 'wasn't worked' -> 'didn't work', 'still not worked' -> 'still not working', 'try to solved' -> 'tried to solve').\n"
        "Return ONLY the corrected text, with no quotes, no preamble, and no explanation.\n\n"
        f"Text:\n{text}"
    )
    try:
        if settings.COEDIT_URL:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    settings.COEDIT_URL,
                    json={"text": text, "mode": mode},
                )
                if resp.status_code == 200:
                    out = (resp.json().get("corrected") or "").strip()
                    if out:
                        return re.sub(r'^["\']|["\']$', "", out)
        if settings.LLM_API_KEY:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    settings.LLM_API_URL,
                    headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                    json={
                        "model": settings.LLM_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                        "max_tokens": 768,
                    },
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices", [])
                    if choices:
                        out = choices[0].get("message", {}).get("content", "").strip()
                        if out:
                            return re.sub(r'^["\']|["\']$', "", out)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                settings.OLLAMA_URL,
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"temperature": 0.1, "num_predict": 768},
                },
            )
            if resp.status_code == 200:
                out = resp.json().get("response", "").strip()
                if out:
                    return re.sub(r'^["\']|["\']$', "", out)
    except Exception:
        pass

    # Fallback: apply deterministic grammar/style/spelling replacements when no LLM is available
    updated = text
    try:
        all_issues = await check_with_languagetool(text, lang=lang)
        last_start = float("inf")
        for item in sorted(all_issues, key=lambda x: x.get("offset", 0), reverse=True):
            repls = item.get("replacements") or []
            if repls:
                repl = repls[0]
                start = item.get("offset", 0)
                end = start + item.get("length", 0)
                if 0 <= start <= end <= len(updated) and end <= last_start:
                    updated = updated[:start] + repl + updated[end:]
                    last_start = start
    except Exception:
        pass
    return updated

