# WriteFlow AI — Competitive Product Roadmap

The goal is not to copy every Grammarly feature at once. First make WriteFlow
excellent for one audience and a small set of high-frequency writing tasks, then
expand using measured quality, retention, and reliability. Treat the completed
items below as reported capabilities, not a substitute for release-by-release
testing.

## Product principles

- **Correct before clever:** suggestions should fix real problems without
  changing the writer's meaning, facts, or voice.
- **Trust is a feature:** explain suggestions, make changes reversible, and
  make text handling and consent understandable.
- **Fast and available:** local checks should work offline; cloud/AI failures
  should be visible and should not silently look like successful rewrites.
- **Prove quality:** compare against a fixed, legally usable evaluation set and
  human review before claiming parity or accuracy.

## Release Testing Plan — Run in Order

Use this as a repeatable test loop: capture the baseline, run one stage, report
the results, fix blockers, and only then move to the next stage. Do not treat a
passing backend suite or live health check as proof that the writing suggestions
are good.

### Stage 0 — Capture a safe baseline

Run from PowerShell in the repository:

```powershell
Set-Location C:\Desktop\JR\writeflow
git rev-parse --short HEAD
git status --short
python --version
```

Record the output before changing files. Preserve any pre-existing worktree
changes; do not use `git clean`, `git reset`, or discard changes to make the
status look clean. Then check only the public live health endpoint:

```powershell
$started = Get-Date
$health = Invoke-RestMethod -Uri "https://writeflow.141.148.222.24.sslip.io/health" -Method Get
$elapsed = (Get-Date) - $started
$health | ConvertTo-Json -Compress
"health_elapsed_ms=$([int]$elapsed.TotalMilliseconds)"
```

**Pass:** health returns `status: ok` and the expected app name. If this fails,
save the status code/error and stop; do not run write operations against
production. Never run registration, password reset, consent changes, account
deletion, or text-learning tests against live production as a smoke test.

### Stage 1 — Run the existing backend regression suite

The backend tests use Python `unittest`; run them from the backend directory:

```powershell
Set-Location C:\Desktop\JR\writeflow\backend
python -m unittest discover -s tests -v
```

If imports fail because dependencies are not installed, create an isolated
environment and install only the repository requirements:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

**Pass:** command exits with code 0 and all discovered tests pass. Report the
full test summary and any traceback. Do not include `.env` values or tokens.

### Stage 2 — Build a small, labeled writing-quality baseline

Before trying to improve model quality, review the synthetic starter set at
`backend/evaluation/starter.jsonl` and the scorer at
`backend/scripts/evaluate_quality.py`. It now contains 100 development examples
and 4 untouched holdout smoke cases. All starter labels are drafts: review them
before treating scores as meaningful. The 4 holdout cases are too few for a
quality claim; after development labels and engine changes are frozen, add a
separate, human-reviewed holdout set of at least 25 cases. Expand to at least
500 cases before making comparative product claims.
Score optional punctuation preferences separately as style; do not count them
as correctness failures. The report's top-level precision/recall exclude
`style` cases; `style_metrics` and `by_category.style` report them separately.

Each case should have: `case_id`, dialect (`en-US` or `en-GB`), category,
input text, expected issue span(s), acceptable suggestion span/replacement
alternatives, and items that must remain unchanged (names, technical terms,
numbers, URLs, quoted text).
Include clean sentences as negative controls. Cover spelling, grammar,
punctuation, agreement/tense, clarity, tone, contractions, technical terms,
names, lists, line breaks, and mixed/multiple issues. Do not use private user
text without explicit permission.

For each case, save WriteFlow's issue list and corrected text, then label each
suggestion as a true positive, false positive, or missed issue. Have a second
person review meaning preservation and tone when practical. Calculate:

- **Precision** = true positive suggestions / all suggestions.
- **Recall** = true positive suggestions / all expected issues.
- **False positives per 1,000 words** = false positives / evaluated words ×
  1,000.
- **Meaning preservation** = reviewer-approved rewrites / reviewed rewrites;
  separately count any critical meaning-changing rewrite.
- **Latency** = p50 and p95 from at least 30 repeated requests per test size
  (short, medium, and near the supported input limit); record network/provider
  conditions.

Keep detection quality and full-text rewrite quality as separate results.
Acceptance rate is useful product feedback but is not a correctness label.
Record engine/model/configuration and evaluation-set version for every run.
Never tune on the holdout set.

To score the starter set, run from `C:\Desktop\JR\writeflow\backend`:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_quality.py --split development --allow-external-provider --output .\evaluation\report-development-100-punctuation-pass.json
```

The explicit provider flag sends the synthetic examples to the configured
LanguageTool endpoint. Use it only with synthetic or approved text. The runner
measures suggestion spans/replacements and elapsed time, and reports
suggestions and LanguageTool success/error status per case so fallback-only
results are visible and remaining misses can be traced to rule IDs and replacements.
The report includes totals and category breakdowns, and labels the starter
examples as drafts; review and correct their labels before using the scores.
Run `--split holdout` only after the development labels and engine are frozen.

**Initial gate:** report the baseline even if it is poor. Fix any critical
meaning-changing suggestion before proceeding to a wider user pilot. Set numeric
release targets after seeing the baseline; do not present targets as achieved
measurements.

### Stage 3 — Exercise the web and extension user flows

Use a local build or a dedicated test account/environment, never production
accounts or real private writing. Test each supported browser/editor separately.

For each client, verify:

1. Empty input, clean text, misspelling, grammar issue, multiple issues,
   punctuation, long text, and rapid typing.
2. Suggestions point to the correct text; apply one, reject one, undo, and
   confirm the text and caret/selection remain correct.
3. Names, URLs, email addresses, code, technical terms, and US/UK spellings
   are not incorrectly changed.
4. Loading, offline, timeout, unauthorized, and server-error states are
   understandable and do not look like a successful rewrite.
5. Keyboard-only operation, focus order, zoom, and screen-reader labels for the
   main editor and suggestion controls.
6. Extension behavior in a `<textarea>`, a standard text input, and each
   explicitly supported `contentEditable` site. Record browser/version and site;
   do not infer support for all Gmail/Slack/Docs editors from one test.

Capture a screenshot or short recording for reproducible UI failures, after
removing emails, private text, and account details.

### Stage 4 — Exercise installed desktop and Android builds

Run these only on test devices/accounts and record OS, app/build version, and
network state.

- **Windows:** launch, startup/tray behavior, offline and online checks, caret
  positioning, apply/ignore/dictionary actions, Word and each claimed app,
  restart/recovery, and CPU/memory over a 30-minute idle-and-typing run.
- **Android:** build and install the APK; test first launch, permissions,
  keyboard enable/selection, typing and applying a fix, app switching,
  connectivity loss/recovery, restart, and uninstall. Confirm no text is sent
  unexpectedly and explain any required permissions in the report. The
  repository currently has no Android Gradle wrapper; from the Android
  directory, use an already-installed Gradle with
  `gradle testDebugUnitTest assembleDebug`, or set up a trusted wrapper before
  attempting this stage.
- **Linux:** from `C:\Desktop\JR\writeflow\desktop\linux\atspi`, run
  `python -m unittest discover -s tests -v`, then manually verify supported
  applications and accessibility behavior in a Linux environment.

Do not mark a platform supported based only on a successful build; record build,
installation, and user-flow results separately.

### Stage 5 — Safe release and small pilot

Before release, verify the release commit, backend test result, benchmark
version/results, client compatibility matrix, and rollback plan. Check only
non-destructive production signals first (health, logs/metrics, latency, error
rate). Test account lifecycle and text persistence only in staging.

Run a small opt-in pilot with the chosen audience. Ask participants to report
usefulness, incorrect suggestions, missed issues, latency, and editor failures.
Collect no writing samples unless participants explicitly consent. Review
quality and reliability before expanding the pilot; pause if private text is
handled unexpectedly or critical meaning changes occur.

## Results to Send Back

For the first checkpoint, send **Stage 0 and Stage 1 only**:

```text
Commit:
Pre-existing worktree changes (filenames/status only):
Python version:
Backend test summary (passed/failed and full failure text):
Live health result:
Health elapsed time:
```

For later stages, include the evaluation-set version and size, category counts,
TP/FP/FN, false positives per 1,000 words, meaning-preservation results,
latency p50/p95, client/device versions, and reproducible failures. Redact
tokens, passwords, `.env` contents, private keys, emails, IPs, account data, and
private writing. Do not upload databases, user text, or generated datasets
unless they are approved, non-sensitive test data.

## Phase 0 — Choose a wedge and establish a baseline

**Priority: start here.**

- Pick one initial audience and workflow (for example, non-native English
  professionals writing email, students polishing essays, or support teams
  replying to customers). Interview 10–15 people in that audience and observe
  their current editing workflow.
- Write down what WriteFlow will and will not do for that audience. Avoid
  claiming it is a Grammarly replacement until test results support that claim.
- Create a versioned evaluation set of at least 500 representative sentences,
  with licensed or consented text, human-verified corrections, dialect labels,
  and categories such as spelling, grammar, punctuation, clarity, and tone.
- Measure each suggestion against the same set: precision, recall, meaning
  preservation, false positives per 1,000 words, and p50/p95 response time.
  Keep a separate set for regression tests and never tune on it.
- Establish baseline product metrics: successful checks, suggestion acceptance
  and rejection, repeat weekly use, latency, and failures. Collect analytics
  only with clear disclosure and consent.

**Exit gate:** a chosen audience, a repeatable evaluation command/report, and
baseline metrics that can be compared between releases.

## Phase 1 — Make core corrections trustworthy

**Priority: P0.**

- Separate issue detection from full-text rewriting. Show localized suggestions
  with category, reason, and one-click apply/undo; do not silently replace text.
- Add confidence levels and suppress low-confidence suggestions rather than
  surfacing noisy fixes. Protect names, technical terms, quotations, numbers,
  URLs, and dialect-specific usage.
- Test overlapping issues, cursor/selection preservation, undo, long text,
  pasted text, and rapid typing. Add regression cases for every confirmed bug.
- Add robust timeouts, retries only where safe, clear offline/error states, and
  provider health/latency monitoring. Never present unchanged text as a
  successful AI rewrite when the rewrite provider failed.
- Improve the deterministic fallback and spelling candidate ranking using the
  evaluation set; use accepted edits as evidence, not as automatic truth.

**Exit gate:** meet release targets agreed from the baseline—for example,
suggestion precision of at least 95% on high-confidence grammar/spelling fixes,
no critical meaning changes in the human-reviewed sample, and p95 latency within
the UX budget. Publish the exact test method with each result.

## Phase 2 — Deliver a focused, polished workflow

**Priority: P0.**

- Complete the browser extension for the target sites, including `contentEditable`
  editors. Validate underlines, popovers, selection, and keyboard navigation on
  real sites; do not claim support for an editor until tested there.
- Make the web editor accessible and polished: keyboard-first interactions,
  screen-reader labels, clear empty/loading/error states, and reliable undo.
- Finish one platform end-to-end before spreading effort across every OS.
  Stabilize the Chrome extension and web experience first; then ship Android.
- Add document-level goals that users can control: audience, formality,
  preferred dialect, and words to preserve. Keep these separate from correctness
  fixes so tone rewrites are never mistaken for required corrections.

**Exit gate:** a tested compatibility matrix for supported editors and devices,
and completion of the main check-and-apply flow without blocking defects.

## Phase 3 — Privacy, personalization, and learning

**Priority: P1; do before scaling user-data collection.**

- Make model-improvement data collection optional and separate from account
  access. Explain whether original and corrected text are stored, for how long,
  who can access it, and how to opt out or delete it.
- Minimize stored text, enforce retention/deletion consistently, and verify
  deletion across logs, exports, backups, and derived datasets before promising
  complete erasure.
- Build a personal dictionary, ignore list, dialect preference, and recurring
  mistake insights from the user's own activity, with controls to reset them.
- Treat user corrections as noisy feedback. Require review, privacy filtering,
  and evaluation before turning repeated edits into shared rules or training
  data; prevent one user's private phrases from leaking to others.
- Add useful weekly writing insights only after enough reliable data exists;
  make every insight explainable and dismissible.

**Exit gate:** documented data lifecycle, tested opt-out/deletion behavior, and
personalization that demonstrably improves held-out user examples without
increasing false positives.

## Phase 4 — Expand capability and reach

**Priority: P2, driven by user demand and evaluation results.**

- Improve context-aware clarity and tone suggestions while preserving meaning.
  Use side-by-side previews and user approval for substantial rewrites.
- Add more languages and dialects only with language-specific evaluation data,
  reviewers, and clear support labels.
- Ship Android keyboard integration after the Android app is built, tested, and
  has an explicit privacy UX. Consider iOS only after validating demand and
  platform constraints.
- Explore local neural correction for offline use when model size, latency,
  battery, and quality beat the current fallback on supported hardware.
- Add team or document integrations only when the initial individual workflow
  has strong retention and reliability.

## Reported capabilities to verify per release

- Web and extension checking, suggestion popovers, and several tone presets.
- Fast local checking and a server-side rewrite path.
- Account, feedback, consent, preferences, and correction-learning endpoints.
- Windows desktop and Android source code.
- **CoEdIT LoRA fine-tuning & serving pipeline** (**implemented**, **pipeline unit-tested**; training not yet executed):
  - `backend/scripts/export_dataset.py` exports consented, PII-scrubbed pairs with mode prefixes aligned to `desktop/windows/coedit_server.py`.
  - `backend/scripts/finetune_coedit.py` supports dataset validation, train/val splitting, `--dry-run` checks, and LoRA training (`r`, `alpha`, `dropout`, gradient accumulation).
  - `desktop/windows/coedit_server.py` auto-detects `backend/models/coedit-lora` (or `COEDIT_LORA_DIR`) and loads `PeftModel` adapters with safe fallback to the base model.
  - **Remaining before release:** populate non-empty `backend/dataset.jsonl` from consented/reviewed data, install `datasets`, `peft`, and `accelerate` on a GPU environment, train, and evaluate against the holdout set (`backend/scripts/evaluate_rewrites.py`).
- **OS-wide native inline underlines** (**implemented in source**, **pending per-app live UI verification**):
  - Windows (`desktop/windows/WriteFlow.cs` -> `WriteFlow_v21.exe`): click-through `WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE` per-pixel alpha `InlineUnderlineOverlayForm` drawing category-colored squiggly underlines via UIA `TextPattern` (`FindText` + `GetBoundingRectangles`) and Win32 `EM_POSFROMCHAR` fallback, with tray toggle (`Show Inline Underlines (OS-Wide)`).
  - Linux (`desktop/linux/atspi/writeflow_atspi/`): click-through translucent PyQt5 `InlineUnderlineOverlay` using AT-SPI2 `getRangeExtents` / `getCharacterExtents` with tray toggle (`Show inline underlines`).
  - **Remaining before claiming full app support:** manual Stage 4 verification per target app (Notepad, Word, Edge/Chrome, Slack/Electron, GTK/Qt Linux editors), DPI scaling, scrolling, and caret-preservation checks.

For each item, track status as **implemented**, **tested**, or **released**.
These are different milestones: source code or a live endpoint alone does not
prove that a user-facing feature is reliable or competitive.

## Defer until evidence supports the investment

- Broad compatibility guarantees for OS-wide overlays across every native application (maintain an explicit tested app matrix before expanding claims).
- A private personal language model or writing twin.
- Reading surrounding messages or documents to infer conversational context.
- Voice-to-polished-text streaming and predictive completion everywhere.

These are expensive, privacy-sensitive projects. Revisit them only after core
correction quality, user trust, retention, and platform stability are strong.
