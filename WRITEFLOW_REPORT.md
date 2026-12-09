# WriteFlow AI — Complete System & Deployment Report

**Live Web App:** `https://writeflow.141.148.222.24.sslip.io/`  
**Live API Base:** `https://writeflow.141.148.222.24.sslip.io/api/v1`  
**Health Check:** `https://writeflow.141.148.222.24.sslip.io/health`

---

## 1. Architecture & Tech Stack (What Is Used)

| Layer | Technology | Location |
| :--- | :--- | :--- |
| **Web Frontend** | HTML5, Tailwind CSS (CDN), Vanilla JS | `/home/paresh/Projects/writeflow-ai/web/` (`index.html`, `app.js`, `config.js`) -> `/var/www/writeflow/` on Oracle |
| **Android Client** | Kotlin, `HttpURLConnection`, `BuildConfig.API_BASE_URL` | `/home/paresh/Projects/writeflow-ai/android/` (`gradle.properties` configured; APK build deferred) |
| **Backend API** | Python 3.11, FastAPI `0.2.0`, Uvicorn, Pydantic v2 | `/home/paresh/Projects/writeflow-ai/backend/` -> `/home/opc/writeflow-backend/` on Oracle (`127.0.0.1:8001` via PM2) |
| **Database** | SQLAlchemy + SQLite (`WAL` mode) | `/home/opc/writeflow-backend/writeflow.db` (ready for PostgreSQL/MySQL via `DATABASE_URL`) |
| **Auth & Security** | `bcrypt` (`passlib`), JWT (`pyjwt`, HS256, 7-day expiry), SHA-256 reset tokens, IP rate limiter | `backend/app/auth.py`, `backend/app/main.py` |
| **Grammar Engine** | LanguageTool HTTP API + `rules.py` + `SpellChecker` + Oracle `gemma3:4b` (Ollama) + local `coedit-large` (`coedit_server.py`) | `backend/app/engine.py`, `desktop/windows/coedit_server.py` |
| **Chrome Extension** | MV3 + `harper.js` WASM (`<10ms` local), inline `<textarea>` underlines, `/learn` capture, 6 tone presets | `extension/` (`writeflow-extension.zip`) |
| **Windows Desktop** | 24/7 tray + Windows Startup, UIAutomation caret-following `W` badge, `<5ms` offline + Windows dictionary, Word Preferences | `desktop/windows/WriteFlow_v12.exe` |
| **Transactional Email** | Resend REST API (`https://api.resend.com/emails`) | `backend/app/main.py` (`/auth/forgot-password`) |
| **Reverse Proxy & SSL** | Nginx + Let's Encrypt Certbot (`sslip.io` free DNS) | `/etc/nginx/conf.d/writeflow.conf` (SSL valid until `2027-03-06`, auto-renew enabled) |

---

## 2. Database Schema (`writeflow.db`)

Managed in `backend/app/db.py` with SQLite `PRAGMA journal_mode=WAL` and `PRAGMA synchronous=NORMAL`:

1. **`users`**
   - `id`, `email` (unique indexed), `password_hash` (bcrypt), `data_improvement_consent` (bool), `consent_accepted_at`, `created_at`
2. **`correction_logs`**
   - `id`, `user_id` (FK -> `users.id`), `original_text`, `corrected_text`, `mode` (`fluent` | `professional` | `concise`), `accepted` (bool), `created_at`
   - Only written when `user.data_improvement_consent` is `True`.
3. **`password_reset_tokens`**
   - `id`, `user_id` (FK -> `users.id` cascade), `token_hash` (SHA-256, unique indexed), `expires_at` (15 minutes), `used` (bool), `created_at`

---

## 3. API Endpoints Implemented

| Method & Path | Purpose | Security / Rate Limit |
| :--- | :--- | :--- |
| `GET /health` | Service health check | Public |
| `POST /api/v1/auth/register` | Create account with explicit consent | `8 req / 60s` per IP, bcrypt hash |
| `POST /api/v1/auth/login` | Email/password login -> JWT | `12 req / 60s` per IP |
| `POST /api/v1/auth/forgot-password` | Send 15-min reset link via Resend | `5 req / 60s` per IP, generic `200` (no email enumeration) |
| `POST /api/v1/auth/reset-password` | Reset password with one-time token | `8 req / 60s` per IP, SHA-256 verified |
| `GET /api/v1/auth/me` | View email, consent status, saved log count | Bearer JWT required |
| `PATCH /api/v1/auth/consent` | Opt in or revoke data-improvement consent | Bearer JWT required |
| `DELETE /api/v1/auth/me` | Permanently delete account, tokens, and logs | Bearer JWT required |
| `POST /api/v1/check` | Grammar & writing check | Bearer JWT required |
| `POST /api/v1/feedback` | Mark suggestion accepted/rejected | Bearer JWT required |

---

## 4. What Is Completed & Verified Live

- **Oracle Cloud Deployment:** `writeflow-backend` running in PM2 (`id 4`, port `8001`), served over HTTPS via Nginx + Certbot on `writeflow.141.148.222.24.sslip.io` alongside existing `dholera-backend` (`200 OK`, untouched).
- **Web UI (`web/index.html`, `web/app.js`, `web/config.js`):**
  - Login & Free Account Registration with consent notice
  - Forgot Password & `?reset_token=...` Password Reset flow
  - **Account & Privacy** modal (consent toggle + permanent account deletion)
  - Text editor with style selector (`fluent`, `professional`, `concise`), issue list, and `Accept & Copy` / `Reject` feedback
- **Android Config:** `android/gradle.properties` set to `WRITEFLOW_API_BASE_URL=https://writeflow.141.148.222.24.sslip.io/api/v1` (ready whenever you rebuild the APK).
- **Live End-to-End Verification Passed:** Verified `GET /`, `GET /health`, `POST /auth/register`, `POST /check` (with consent -> logged), `GET /auth/me`, `PATCH /auth/consent` (`false` -> `/check` not logged), `POST /auth/forgot-password` (`200`), `DELETE /auth/me`, and post-deletion `POST /auth/login` (`401`).
- **Resend Email Configured:** `RESEND_API_KEY` deployed to `/home/opc/writeflow-backend/.env` on Oracle (`RESEND_KEY_LOADED: True`, PM2 restarted, `/health` `200 OK`); local `backend/.env.example` sanitized with real key stored in `backend/.env`.

---

## 5. Remaining Optional Steps

1. **Custom Sender Domain (Optional):** Resend's default `onboarding@resend.dev` delivers test emails to your Resend account email; add a verified domain and set `RESEND_FROM_EMAIL` in `/home/opc/writeflow-backend/.env` to email any user.
2. **Scale Database (When Needed):** Update `DATABASE_URL` in `/home/opc/writeflow-backend/.env` to PostgreSQL/MySQL when moving beyond single-node SQLite WAL.
3. **LLM Rewrite Mode (Optional):** Currently `/check` runs LanguageTool grammar checking (`https://api.languagetool.org/v2/check`). If you want AI style rewriting (`fluent`/`professional`/`concise`) on Oracle without local Ollama, wire a cloud LLM API key in `backend/app/engine.py`.
4. **Android APK:** Run `./gradlew assembleDebug` in `/home/paresh/Projects/writeflow-ai/android` when ready.

