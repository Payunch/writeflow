"""Local offline CoEdIT-large (with optional LoRA adapter) HTTP server for WriteFlow Desktop."""
from collections import OrderedDict
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import logging
import os
from pathlib import Path
import sys
import threading
from typing import Optional

import torch

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from transformers import AutoTokenizer, T5ForConditionalGeneration  # noqa: E402
from app.readability import split_sentences  # noqa: E402
from app.rewrite_safety import preserve_sentence_terminators  # noqa: E402

logger = logging.getLogger("writeflow_coedit")

DEFAULT_MODEL_ID = "grammarly/coedit-large"
DEFAULT_LORA_DIR = BACKEND_DIR / "models" / "coedit-lora"

_TOKENIZER = None
_MODEL = None
_MODEL_LOCK = threading.Lock()
_CACHE: "OrderedDict[tuple[str, str], str]" = OrderedDict()
_CACHE_MAX = 128

_BASE_MODEL_ID = DEFAULT_MODEL_ID
_ACTIVE_MODEL_ID = DEFAULT_MODEL_ID
_ACTIVE_ADAPTER_DIR: Optional[str] = None
_ADAPTER_LOADED = False
_ADAPTER_WARNING: Optional[str] = None

COEDIT_PREFIXES = {
    "fluent": "Make this text fluent and fix all grammar and spelling errors: ",
    "professional": "Make this text more formal and fix all grammar errors: ",
    "concise": "Make this text more concise: ",
    "executive": "Make this text formal, confident, and executive-ready: ",
    "casual": "Make this text casual and natural while fixing grammar errors: ",
    "academic": "Make this text formal and academic: ",
    "clarity": "Make this text clearer and more concise: ",
    "style": "Improve the style of this text: ",
}


def resolve_model_config(
    model_env: Optional[str] = None,
    lora_dir_env: Optional[str] = None,
    default_lora_dir: Path = DEFAULT_LORA_DIR,
) -> tuple[str, Optional[Path]]:
    """Determine base HuggingFace model ID and optional LoRA adapter directory."""
    model_override = (model_env if model_env is not None else os.environ.get("COEDIT_MODEL", "")).strip()
    raw_lora = (lora_dir_env if lora_dir_env is not None else os.environ.get("COEDIT_LORA_DIR", "")).strip()

    lora_path: Optional[Path] = None
    if raw_lora.lower() in {"none", "off", "false", "0"}:
        lora_path = None
    elif raw_lora:
        candidate = Path(raw_lora)
        if (candidate / "adapter_config.json").is_file():
            lora_path = candidate
        else:
            logger.warning("COEDIT_LORA_DIR=%s missing adapter_config.json; falling back to base model", candidate)
    elif (default_lora_dir / "adapter_config.json").is_file():
        lora_path = default_lora_dir

    base_model_id = model_override or DEFAULT_MODEL_ID
    if lora_path is not None and not model_override:
        try:
            adapter_cfg = json.loads((lora_path / "adapter_config.json").read_text(encoding="utf-8"))
            adapter_base = (adapter_cfg.get("base_model_name_or_path") or "").strip()
            if adapter_base:
                base_model_id = adapter_base
        except Exception as exc:
            logger.warning("Could not read base_model_name_or_path from %s: %s", lora_path, exc)

    return base_model_id, lora_path


def _ensure_model():
    global _TOKENIZER, _MODEL, _BASE_MODEL_ID, _ACTIVE_MODEL_ID, _ACTIVE_ADAPTER_DIR, _ADAPTER_LOADED, _ADAPTER_WARNING
    if _TOKENIZER is None or _MODEL is None:
        with _MODEL_LOCK:
            if _TOKENIZER is None or _MODEL is None:
                base_model_id, lora_path = resolve_model_config()
                _BASE_MODEL_ID = base_model_id
                _ACTIVE_MODEL_ID = base_model_id
                _ACTIVE_ADAPTER_DIR = str(lora_path) if lora_path else None
                _ADAPTER_LOADED = False
                _ADAPTER_WARNING = None

                tokenizer_source = (
                    str(lora_path)
                    if lora_path and ((lora_path / "tokenizer_config.json").is_file() or (lora_path / "spiece.model").is_file())
                    else base_model_id
                )
                _TOKENIZER = AutoTokenizer.from_pretrained(tokenizer_source)
                model = T5ForConditionalGeneration.from_pretrained(base_model_id)

                if lora_path is not None:
                    try:
                        from peft import PeftModel

                        peft_model = PeftModel.from_pretrained(model, str(lora_path))
                        if hasattr(peft_model, "merge_and_unload"):
                            model = peft_model.merge_and_unload()
                        else:
                            model = peft_model
                        _ADAPTER_LOADED = True
                        _ACTIVE_MODEL_ID = f"{base_model_id}+lora({lora_path.name})"
                    except ImportError as exc:
                        _ADAPTER_WARNING = f"peft not installed ({exc}); running base model"
                        logger.warning(_ADAPTER_WARNING)
                    except Exception as exc:
                        _ADAPTER_WARNING = f"failed to load LoRA adapter ({exc}); running base model"
                        logger.warning(_ADAPTER_WARNING)

                model.eval()
                _MODEL = model


def rewrite_text(text: str, mode: str = "fluent") -> str:
    key = (text, mode)
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]

    _ensure_model()
    prefix = COEDIT_PREFIXES.get(mode, COEDIT_PREFIXES["fluent"])
    sentences = split_sentences(text) or [text]
    out_parts = []
    with _MODEL_LOCK, torch.inference_mode():
        for sent in sentences:
            prompt = prefix + sent
            inp = _TOKENIZER(prompt, return_tensors="pt", truncation=True, max_length=256).input_ids
            out = _MODEL.generate(inp, max_length=256, num_beams=1)
            fixed = _TOKENIZER.decode(out[0], skip_special_tokens=True).strip()
            out_parts.append(fixed or sent)

    result = preserve_sentence_terminators(text, out_parts)
    _CACHE[key] = result
    if len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            payload = {
                "status": "ok",
                "model": _ACTIVE_MODEL_ID,
                "base_model": _BASE_MODEL_ID,
                "adapter": _ACTIVE_ADAPTER_DIR,
                "adapter_loaded": _ADAPTER_LOADED,
                "loaded": _MODEL is not None,
            }
            if _ADAPTER_WARNING:
                payload["adapter_warning"] = _ADAPTER_WARNING
            self._send_json(200, payload)
        else:
            self._send_json(404, {"detail": "Not found"})

    def do_POST(self):
        if self.path != "/rewrite":
            self._send_json(404, {"detail": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw or "{}")
            text = (data.get("text") or "").strip()
            mode = (data.get("mode") or "fluent").strip()
            if not text:
                self._send_json(400, {"detail": "Empty text"})
                return
            corrected = rewrite_text(text, mode=mode)
            self._send_json(
                200,
                {
                    "corrected": corrected,
                    "model": _ACTIVE_MODEL_ID,
                    "adapter_loaded": _ADAPTER_LOADED,
                },
            )
        except Exception as exc:
            self._send_json(500, {"detail": str(exc)})


if __name__ == "__main__":
    _ensure_model()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.serve_forever()
