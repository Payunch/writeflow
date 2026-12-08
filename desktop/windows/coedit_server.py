"""Local offline CoEdIT-large HTTP server for WriteFlow Windows Desktop."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from transformers import AutoTokenizer, T5ForConditionalGeneration  # noqa: E402
from app.readability import split_sentences  # noqa: E402

MODEL_ID = "grammarly/coedit-large"
_TOKENIZER = None
_MODEL = None


def _ensure_model():
    global _TOKENIZER, _MODEL
    if _TOKENIZER is None or _MODEL is None:
        _TOKENIZER = AutoTokenizer.from_pretrained(MODEL_ID)
        _MODEL = T5ForConditionalGeneration.from_pretrained(MODEL_ID)


def rewrite_text(text: str, mode: str = "fluent") -> str:
    _ensure_model()
    prefixes = {
        "fluent": "Make this text fluent and fix all grammar and spelling errors: ",
        "professional": "Make this text more formal: ",
        "concise": "Make this text more concise: ",
    }
    prefix = prefixes.get(mode, prefixes["fluent"])
    sentences = split_sentences(text) or [text]
    out_parts = []
    for sent in sentences:
        inp = _TOKENIZER(prefix + sent, return_tensors="pt", truncation=True, max_length=256).input_ids
        out = _MODEL.generate(inp, max_length=256, num_beams=4)
        fixed = _TOKENIZER.decode(out[0], skip_special_tokens=True).strip()
        out_parts.append(fixed or sent)
    return " ".join(out_parts)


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
            self._send_json(200, {"status": "ok", "model": MODEL_ID, "loaded": _MODEL is not None})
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
            self._send_json(200, {"corrected": corrected, "model": MODEL_ID})
        except Exception as exc:
            self._send_json(500, {"detail": str(exc)})


if __name__ == "__main__":
    _ensure_model()
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    server.serve_forever()
