import json
import re
from typing import Any, Dict, List

import httpx

from .config import settings
from .rules import detect_grammar_issues, detect_style_issues

try:
    from spellchecker import SpellChecker
    _SPELL = SpellChecker()
except Exception:
    _SPELL = None


def _normalize_category(raw: str, rule_id: str = "") -> str:
    low = (raw or "").lower()
    rid = (rule_id or "").lower()
    if "spell" in low or "typo" in low or "morfologik" in rid or rid == "spell_offline":
        return "Spelling"
    if "clarity" in low or "passive" in low or "concis" in low or "wordi" in low:
        return "Clarity"
    if "style" in low or "tone" in low or "hedge" in low or "confid" in low:
        return "Style"
    return "Correctness"


async def check_with_languagetool(text: str, lang: str = "en-US") -> List[Dict[str, Any]]:
    """Stage 1: Fast rule-based spelling & grammar check via LanguageTool + offline rules."""
    issues: List[Dict[str, Any]] = []
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                settings.LANGUAGETOOL_URL,
                data={"text": text, "language": lang},
            )
            if resp.status_code == 200:
                matches = resp.json().get("matches", [])
                for m in matches:
                    rule = m.get("rule", {})
                    rule_id = rule.get("id", "")
                    raw_cat = rule.get("issueType") or rule.get("category", {}).get("name", "")
                    issues.append(
                        {
                            "offset": m.get("offset", 0),
                            "length": m.get("length", 0),
                            "message": m.get("message", ""),
                            "replacements": [r.get("value", "") for r in m.get("replacements", [])[:3]],
                            "rule_id": rule_id,
                            "category": _normalize_category(raw_cat, rule_id),
                        }
                    )
    except Exception:
        pass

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
                }
            )
    except Exception:
        pass

    try:
        if _SPELL is not None:
            for match in re.finditer(r"\b[a-zA-Z]{2,}\b", text):
                word = match.group(0)
                low = word.lower()
                if low not in _SPELL:
                    corr = _SPELL.correction(low)
                    if corr and corr != low:
                        issues.append(
                            {
                                "offset": match.start(),
                                "length": len(word),
                                "message": f"Possible spelling mistake: '{word}'",
                                "replacements": [corr],
                                "rule_id": "SPELL_OFFLINE",
                                "category": "Spelling",
                            }
                        )
    except Exception:
        pass

    # Deduplicate overlapping spans so inline underlines render cleanly
    deduped: List[Dict[str, Any]] = []
    seen_spans: list[tuple[int, int]] = []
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


async def rewrite_with_llm(text: str, mode: str = "fluent") -> str:
    """Stage 2: Context-aware typo, split-word, and grammar rewrite via local LLM (Ollama)."""
    mode_instructions = {
        "fluent": "Fix all typos, split/merged words, missing words, and grammar while keeping the author's natural voice.",
        "professional": "Rewrite into clear, polished, professional business English.",
        "concise": "Rewrite to be direct, clear, and concise without filler words.",
    }
    instruction = mode_instructions.get(mode, mode_instructions["fluent"])
    prompt = (
        f"You are a precise writing assistant. {instruction}\n"
        "Return ONLY the corrected text, with no quotes, no preamble, and no explanation.\n\n"
        f"Text:\n{text}"
    )
    try:
        if settings.LLM_API_KEY:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    settings.LLM_API_URL,
                    headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                    json={
                        "model": settings.LLM_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.15,
                        "max_tokens": 512,
                    },
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices", [])
                    if choices:
                        out = choices[0].get("message", {}).get("content", "").strip()
                        if out:
                            return re.sub(r'^["\']|["\']$', "", out)
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                settings.OLLAMA_URL,
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.15, "num_predict": 512},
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
        all_issues = await check_with_languagetool(text)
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

