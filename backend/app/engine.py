import json
import re
from typing import Any, Dict, List

import httpx

from .config import settings


async def check_with_languagetool(text: str, lang: str = "en-US") -> List[Dict[str, Any]]:
    """Stage 1: Fast rule-based spelling & grammar check via LanguageTool HTTP server."""
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(
                settings.LANGUAGETOOL_URL,
                data={"text": text, "language": lang},
            )
            if resp.status_code != 200:
                return []
            matches = resp.json().get("matches", [])
            return [
                {
                    "offset": m.get("offset", 0),
                    "length": m.get("length", 0),
                    "message": m.get("message", ""),
                    "replacements": [r.get("value", "") for r in m.get("replacements", [])[:3]],
                    "rule_id": m.get("rule", {}).get("id", ""),
                }
                for m in matches
            ]
    except Exception:
        return []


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
    return text

