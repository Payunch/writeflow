# WriteFlow AI — Master Roadmap

## 1. Mandatory to Achieve (Core Grammarly Parity)
- [~] **Inline Underlines Everywhere:** Completed on Web (`web/`) and `<textarea>` fields in Chrome (`extension/content.js`). `contentEditable` (Gmail/LinkedIn/Slack) and native desktop overlays remain pending.
- [x] **One-Click Word & Sentence Popover:** Implemented in Web, Chrome Extension (`W` badge + popover), and Windows Desktop (`WriteFlow_v12.exe` caret-following `W` badge + Ignore/Personal Dictionary).
- [x] **Fast Local + Cloud Hybrid Engine:** `<5ms` Windows offline rules + 100k+ dictionary, `<10ms` Harper WASM in Chrome, local `grammarly/coedit-large` (`coedit_server.py`), and Oracle `gemma3:4b` with `en-US` / `en-GB` dialect support.
- [x] **Real-Time User Dataset Flywheel:** Consented fixes captured across Web (`/try`, `/check`), Windows (`WriteFlow_v12.exe`), and Extension via `/api/v1/learn` → mined at `/api/v1/rules` → exported via `backend/scripts/export_dataset.py`.

## 2. Normal (High-Value Differentiators)
- [ ] **Personal Mistake-Pattern Predictor:** Weekly writing stats + proactive warnings for each user's top recurring habits.
- [x] **Custom Tone & Audience Profiles:** `fluent`, `professional`, `concise`, `executive` (Email to CEO), `casual` (Slack/Chat), and `academic` presets in Backend, Extension, and Web.
- [~] **Cross-Device Sync:** Backend `GET/PUT /api/v1/preferences` + `UserPreference` table live on Oracle; Windows (`WriteFlow_v12.exe`) syncs `/rules` & `/learn` locally.
- [~] **Android & iOS Custom Keyboard (IME):** Android Kotlin source (`WriteFlowKeyboardService.kt`, `ProcessTextActivity.kt`) exists; APK build & iOS pending.

## 3. Near Impossible (Deep AI & OS-Level Engineering)
- [ ] **Zero-Latency Local Neural GEC (<30ms on CPU):** Quantized custom-trained CoEdIT/T5 model fine-tuned on WriteFlow's own `dataset.jsonl` running natively in C++/Rust/ONNX with zero cloud dependency.
- [ ] **OS-Wide Native Inline Underlines:** Drawing non-intrusive, pixel-accurate underlines directly over *any* native desktop app (Word, Slack, Notepad, Outlook) using OS Accessibility + transparent click-through overlays.
- [ ] **Context-Aware Cross-App Memory:** Understanding who you're replying to (e.g., reading the email thread or Slack message above your cursor) to suggest replies and tone automatically.

## 4. Craziest (Moonshot Vision)
- [ ] **Self-Evolving Personal Writing Twin:** A private, on-device LoRA adapter that learns *your* exact vocabulary, rhythm, and phrasing—completing whole paragraphs in your voice before you finish typing.
- [ ] **Live Voice-to-Polished-Text Stream:** Speak messy thoughts in any language/accent and watch WriteFlow stream clean, formatted, grammar-perfect prose directly into any app in real time.
- [ ] **Zero-UI Predictive Intent:** Detecting what you're trying to say from half-typed fragments (`"still not worked we need make plan..."`) and offering the exact polished sentence with a single `Tab` keystroke—everywhere on every OS.
