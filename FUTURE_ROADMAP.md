# WriteFlow — Future Roadmap

## Deferred Items

### 1. Browser Extension Inline Underlines (`extension/`)
- **Goal:** Draw Grammarly-style red (spelling) and blue (grammar/clarity) underlines directly inside `<textarea>`, `<input>`, and `contenteditable` elements on web pages.
- **Features to add:**
  - Mirror-div / Range-rect overlay for exact word coordinates
  - Hover/click popover with one-click replacement
  - Floating G-badge in the bottom-right corner of active web inputs

### 2. Sentence-Level AI Rewriting Alternatives (No Paid API Key)
- **Option A — Local Ollama:** Run `qwen2.5:1.5b` or `qwen2.5:3b` locally (`http://127.0.0.1:11434/api/generate`).
- **Option B — Offline HuggingFace / ONNX Grammar Model:** Run a lightweight seq2seq grammar model (e.g., `vennify/t5-base-grammar-correction` or `prithivida/grammar_error_correcter_v1`) locally in Python.
- **Option C — Free-Tier Cloud LLM:** Gemini API (`gemini-2.5-flash`) or Groq free tier via `LLM_API_KEY`.
