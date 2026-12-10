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

**Privacy clarification:** correction logs currently contain the original and
corrected text and are linked to a user ID. They are not anonymized at collection
time. Registration currently requires accepting data-improvement consent; users
can revoke it later. Do not describe this data as anonymous, or promise a
retention/deletion behavior beyond what has been verified across the database,
exports, and backups.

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
| `POST /api/v1/check` | Grammar & writing check (`fast` + `lang` + 6 tone modes) | Bearer JWT required |
| `POST /api/v1/try` | Guest Try-Now fast check (no account) | `6 req / 60s` per IP |
| `POST /api/v1/feedback` | Mark suggestion accepted/rejected | Bearer JWT required |
| `POST /api/v1/learn` | Sync accepted local/offline fix to dataset | Bearer JWT required |
| `GET /api/v1/rules` | Curated + community-mined offline rules | Public |
| `GET /api/v1/stats` | Aggregate user & dataset counts | Public |
| `GET/PUT /api/v1/preferences` | Cross-device personal dictionary & rules sync | Bearer JWT required |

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

## 6. Product Readiness for Grammarly-Level Competition

The implementation provides a useful foundation, but feature presence is not
the same as competitive quality. The following are the highest-value gaps to
close before making parity claims:

1. **Correction quality evidence:** This report does not include a versioned,
   human-reviewed evaluation set or measured precision, recall, meaning
   preservation, false-positive rate, and latency. Build that baseline and
   publish results for each engine change.
2. **Visible failure handling:** The checking path has rule-based fallbacks,
   while rewrite quality can depend on configured model services. Add clear
   user-visible errors and monitoring so a provider outage cannot appear to be a
   successful rewrite.
3. **Trustworthy editing UX:** Validate applying and undoing suggestions,
   preserving selection/cursor, keyboard navigation, and accessibility in the
   actual editors WriteFlow claims to support. Track editor support individually.
4. **Privacy-first learning:** Make data-improvement collection optional and
   separate from account registration before scaling the feedback dataset.
   Document purpose, retention, access, revocation, and deletion, and test the
   complete lifecycle.
5. **Focused positioning:** Choose one initial audience and writing workflow.
   Improve the end-to-end experience and retention for that group before
   investing in OS-wide overlays, cross-app context, or a personal writing model.

Recommended release gates: high precision for high-confidence fixes, no
human-reviewed meaning-changing errors in the release sample, agreed p95
latency, and a tested compatibility matrix for supported editors. Set numeric
targets from a measured baseline; do not present targets as achieved results.

## 7. Icon Studio & Generation Feedback (Source Changes)

- `web/icon-studio.html` adds a responsive, browser-local icon generator with
  animated/static SVG exports, platform previews, PNG sizes from 16px through
  1024px, and a multi-size Windows `.ico`.
- The studio is linked from the web editor, Chrome extension popup, Windows tray
  menu, and Android app. Linux Tauri uses the web UI and receives the same entry
  after the web frontend is deployed.
- The WriteFlow mark animates during web checks, extension AI rewrites, Windows
  AI rewrites, Android keyboard rewrites, and Android text-selection rewrites.
  Reduced-motion preferences are respected in the web and extension clients.
- The Windows client is at `desktop/windows/WriteFlow_v18.exe` (White-Mode card + 1-click Fluent/Professional/Concise),
  and `writeflow-extension.zip` was regenerated with `contentEditable` + `safeSendMessage` updates.
- The Oracle web frontend is live at `https://writeflow.141.148.222.24.sslip.io/` (including `/icon-studio.html`).
- Backend suite passes **32/32 tests**, and the 50-case final holdout (`46` non-style cases) scored **1.0000 precision**, **0.9444 recall**, **0 FP/1,000 words**.
- The Android APK remains unbuilt; no Gradle installation or wrapper is present in this workspace.

