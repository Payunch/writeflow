# WriteFlow AI

**Owner & Creator:** Paresh R Solanki  
**Live Web App:** `https://writeflow.141.148.222.24.sslip.io/`

---

## 1. Core Features (Explained)

1. **Hybrid Spelling, Grammar & Clarity Engine (`backend/app/engine.py`, `rules.py`, `readability.py`)**
   - Combines fast rule-based checks (`LanguageTool` + `rules.py` wordiness/passive-voice/hedge rules + `pyspellchecker`) with AI rewriting (`CoEdIT` locally or cloud `LLM_API_KEY`).
   - Supports 6 writing tones: `fluent`, `professional`, `concise`, `executive`, `casual`, `academic`.

2. **Personal Dictionary (`GET/POST/DELETE /api/v1/dictionary`)**
   - Lets users save custom words, names, and technical terms so WriteFlow stops flagging them. Synced across Web, Chrome Extension, and Windows Desktop.

3. **Writing Insights & Mistake-Pattern Predictor (`GET /api/v1/user/stats`)**
   - Tracks total checks, accepted fixes, words checked, acceptance rate, and recurring mistake patterns—and surfaces a proactive 1-click **Predictor** banner in both the Web App and Chrome Extension.

4. **Privacy-First & DPDP-Compliant (`PATCH /api/v1/auth/consent`, `DELETE /api/v1/auth/me`)**
   - `correction_logs` are only saved when `data_improvement_consent` is `True`.
   - Users can withdraw consent or permanently delete their account and all data in 1 click.

5. **Consented Training Dataset Flywheel (`backend/scripts/export_dataset.py`, `mix_public_gec.py`, `finetune_coedit.py`)**
   - Exports anonymized `(input, output, mode)` JSONL pairs (PII stripped) and mixes with public JFLEG data (`719` pairs ready in `backend/dataset.jsonl`) for CoEdIT LoRA fine-tuning.

6. **Multi-Platform Clients**
   - **Web App (`web/`):** Full editor, Try-Now (no login wall), Insights modal, Personal Dictionary, and offline fallback.
   - **Chrome / Edge Extension (`extension/`):** Inline red/blue underlines, click-to-fix popovers, Predictor banner, Local/Cloud switcher, and `/learn` capture.
   - **Windows Desktop (`desktop/windows/WriteFlow_v21.exe`):** System-tray app, `Ctrl+Shift+G` global hotkey, background AI pre-compute, and OS-wide inline underlines.
   - **Linux Desktop (`desktop/linux/atspi/`):** AT-SPI watcher + Qt inline underline overlay.
   - **Android (`android/`):** Custom Keyboard (`WriteFlowKeyboardService.kt`) + text-selection menu (`ProcessTextActivity.kt`), debug APK built (`app-debug.apk`).

---

## 2. What's Working & Verified

- **Oracle Cloud Production:** `https://writeflow.141.148.222.24.sslip.io/health` returning `{"status":"ok","app":"WriteFlow AI"}`, synced with Git (`git pull` + PM2).
- **Backend Tests:** `46/46` unit tests passing (`unittest discover -s tests -v`).
- **Linux AT-SPI Tests:** `7/7` unit tests passing.
- **Local Windows Stack:** `start_local.ps1` launches CoEdIT (`127.0.0.1:8765`), Web + API (`127.0.0.1:8001`), and `WriteFlow_v21.exe`.
- **Android Debug Build:** `android/app/build/outputs/apk/debug/app-debug.apk` built (`BUILD SUCCESSFUL`).
- **Launch Assets:** `LAUNCH_KIT.md`, `WriteFlow_Promo.mp4`, `LICENSE`, and `CONTRIBUTORS.md` created.

---

## 3. What Remains

1. **CoEdIT LoRA GPU Training:** Run `backend/scripts/train_coedit_gpu.ipynb` on Kaggle (T4 x2 / P100), download `coedit-lora.zip`, and extract to `backend/models/coedit-lora/`.
2. **Android On-Device Testing & Release Signing:** Install `app-debug.apk` on a physical phone/emulator (`adb install -r ...`) and configure `signingConfigs` for `app-release.apk`.
3. **Live Desktop & Browser Manual QA:** Verify `WriteFlow_v21.exe` OS-wide underlines across Notepad/Word/Chrome and reload `extension/` in Chrome to test the Predictor banner.
4. **macOS & iOS Clients:** Not started yet (requires a Mac + Xcode).
5. **Optional Oracle Upgrades:** Add a free `LLM_API_KEY` in `~/writeflow-backend/.env` for cloud sentence rewriting and a verified Resend sender domain (`RESEND_FROM_EMAIL`).
