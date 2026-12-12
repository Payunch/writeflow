function getApiBase() {
  return (window.WRITEFLOW_API_BASE || "").replace(/\/+$/, "");
}

function apiUrl(path) {
  const base = getApiBase();
  if (!base) {
    throw new Error("WriteFlow API is not configured yet.");
  }
  if (window.location.protocol === "https:" && !base.startsWith("https://")) {
    throw new Error("WriteFlow requires an HTTPS API endpoint.");
  }
  return `${base}${path}`;
}

let isRegister = false;
let isGuestMode = false;
let currentLogId = null;

const authSection = document.getElementById("auth-section");
const editorSection = document.getElementById("editor-section");
const userBar = document.getElementById("user-bar");
const userEmailEl = document.getElementById("user-email");
const editorError = document.getElementById("editor-error");

const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const consentBox = document.getElementById("consent-box");
const authSubmit = document.getElementById("auth-submit");
const authError = document.getElementById("auth-error");

function setMode(registerMode) {
  isRegister = registerMode;
  authError.classList.add("hidden");
  if (isRegister) {
    tabRegister.className = "flex-1 py-2 rounded-lg text-sm font-medium bg-slate-800 text-white";
    tabLogin.className = "flex-1 py-2 rounded-lg text-sm font-medium text-slate-400 hover:text-white";
    consentBox.classList.remove("hidden");
    authSubmit.textContent = "Create Free Account";
  } else {
    tabLogin.className = "flex-1 py-2 rounded-lg text-sm font-medium bg-slate-800 text-white";
    tabRegister.className = "flex-1 py-2 rounded-lg text-sm font-medium text-slate-400 hover:text-white";
    consentBox.classList.add("hidden");
    authSubmit.textContent = "Login";
  }
}

tabLogin.onclick = () => setMode(false);
tabRegister.onclick = () => setMode(true);

function updateView() {
  const token = localStorage.getItem("writeflow_token");
  const email = localStorage.getItem("writeflow_email");
  const guestBanner = document.getElementById("guest-banner");
  if (token) {
    isGuestMode = false;
    authSection.classList.add("hidden");
    editorSection.classList.remove("hidden");
    if (guestBanner) guestBanner.classList.add("hidden");
    userBar.classList.remove("hidden");
    userBar.classList.add("flex");
    userEmailEl.textContent = email || "";
    syncDictionaryFromServer();
    refreshInsightsData();
  } else if (isGuestMode) {
    authSection.classList.add("hidden");
    editorSection.classList.remove("hidden");
    if (guestBanner) guestBanner.classList.remove("hidden");
    userBar.classList.add("hidden");
  } else {
    authSection.classList.remove("hidden");
    editorSection.classList.add("hidden");
    if (guestBanner) guestBanner.classList.add("hidden");
    userBar.classList.add("hidden");
  }
}

document.getElementById("guest-try-btn").onclick = () => {
  isGuestMode = true;
  updateView();
};

document.getElementById("guest-signup-btn").onclick = () => {
  isGuestMode = false;
  setMode(true);
  updateView();
};

document.getElementById("logout-btn").onclick = () => {
  localStorage.removeItem("writeflow_token");
  localStorage.removeItem("writeflow_email");
  updateView();
};

document.getElementById("auth-form").onsubmit = async (e) => {
  e.preventDefault();
  authError.classList.add("hidden");
  const email = document.getElementById("auth-email").value.trim();
  const password = document.getElementById("auth-password").value;
  const consent = document.getElementById("auth-consent").checked;

  if (isRegister && !consent) {
    authError.textContent = "Please accept the free-tier data improvement notice to continue.";
    authError.classList.remove("hidden");
    return;
  }

  const endpoint = isRegister ? "/auth/register" : "/auth/login";
  const body = isRegister ? { email, password, data_improvement_consent: true } : { email, password };

  try {
    const res = await fetch(apiUrl(endpoint), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Authentication failed");
    localStorage.setItem("writeflow_token", data.access_token);
    localStorage.setItem("writeflow_email", data.email);
    updateView();
  } catch (err) {
    authError.textContent = err.message;
    authError.classList.remove("hidden");
  }
};

let currentIssues = [];
let activeCategory = "ALL";
let undoStack = [];
let autoCheckTimer = null;
let activeCheckSeq = 0;

const inputEl = document.getElementById("input-text");
const backdropEl = document.getElementById("highlight-backdrop");
const modeSelect = document.getElementById("mode-select");
const langSelect = document.getElementById("lang-select");
const undoBtn = document.getElementById("undo-btn");
const autoCheckToggle = document.getElementById("autocheck-toggle");
const checkStatusEl = document.getElementById("check-status");
const issuesListEl = document.getElementById("issues-list");
const issuesCountEl = document.getElementById("issues-count");
const issuesEmptyEl = document.getElementById("issues-empty");
const fixAllBtn = document.getElementById("fix-all-btn");
const catFiltersEl = document.getElementById("cat-filters");
const backendSelect = document.getElementById("backend-select");

if (langSelect) {
  langSelect.value = localStorage.getItem("writeflow_lang") || "en-US";
  langSelect.onchange = () => {
    localStorage.setItem("writeflow_lang", langSelect.value);
    if (inputEl.value.trim()) runCheck();
  };
}

if (backendSelect && window.WRITEFLOW_IS_LOCAL_HOST) {
  backendSelect.classList.remove("hidden");
  backendSelect.value = getApiBase() === window.WRITEFLOW_CLOUD_API_BASE ? "cloud" : "local";
  backendSelect.onchange = () => {
    const next = backendSelect.value === "cloud"
      ? window.WRITEFLOW_CLOUD_API_BASE
      : window.WRITEFLOW_LOCAL_API_BASE;
    localStorage.setItem("writeflow_api_base", next);
    window.WRITEFLOW_API_BASE = next;
    localStorage.removeItem("writeflow_token");
    localStorage.removeItem("writeflow_email");
    updateView();
  };
}

function getLocalDict() {
  try {
    return JSON.parse(localStorage.getItem("writeflow_dict") || "[]");
  } catch {
    return [];
  }
}

function saveLocalDict(words) {
  const unique = [...new Set(words.map((w) => String(w).trim().toLowerCase()).filter(Boolean))].sort();
  localStorage.setItem("writeflow_dict", JSON.stringify(unique));
  return unique;
}

async function syncDictionaryFromServer() {
  const token = localStorage.getItem("writeflow_token");
  if (!token) return getLocalDict();
  try {
    const res = await fetch(apiUrl("/dictionary"), {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      const data = await res.json();
      return saveLocalDict([...(data.words || []), ...getLocalDict()]);
    }
  } catch {}
  return getLocalDict();
}

async function addWordToDictionary(word) {
  const clean = (word || "").trim().toLowerCase();
  if (!clean) return;
  saveLocalDict([...getLocalDict(), clean]);
  const token = localStorage.getItem("writeflow_token");
  if (token) {
    fetch(apiUrl("/dictionary"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ word: clean }),
    }).catch(() => {});
  }
}

async function removeWordFromDictionary(word) {
  const clean = (word || "").trim().toLowerCase();
  saveLocalDict(getLocalDict().filter((w) => w !== clean));
  const token = localStorage.getItem("writeflow_token");
  if (token) {
    fetch(apiUrl(`/dictionary/${encodeURIComponent(clean)}`), {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    }).catch(() => {});
  }
}

function pushUndoState() {
  undoStack.push({
    text: inputEl.value,
    start: inputEl.selectionStart ?? inputEl.value.length,
    end: inputEl.selectionEnd ?? inputEl.value.length,
  });
  if (undoStack.length > 30) undoStack.shift();
  if (undoBtn) undoBtn.disabled = undoStack.length === 0;
}

if (undoBtn) {
  undoBtn.onclick = () => {
    const prev = undoStack.pop();
    undoBtn.disabled = undoStack.length === 0;
    if (!prev) return;
    inputEl.value = prev.text;
    inputEl.focus();
    inputEl.setSelectionRange(prev.start, prev.end);
    runCheck();
  };
}

function getLocalPersonalRules() {
  try {
    return JSON.parse(localStorage.getItem("writeflow_personal_rules") || "{}");
  } catch {
    return {};
  }
}

function saveLocalPersonalRules(rules) {
  localStorage.setItem("writeflow_personal_rules", JSON.stringify(rules || {}));
}

function getLocalInsightsState() {
  try {
    return JSON.parse(localStorage.getItem("writeflow_insights") || '{"checks":0,"fixes":0,"words":0,"patterns":{},"modes":{}}');
  } catch {
    return { checks: 0, fixes: 0, words: 0, patterns: {}, modes: {} };
  }
}

function recordLocalCheck(text, mode) {
  const st = getLocalInsightsState();
  st.checks += 1;
  st.words += text.trim() ? text.trim().split(/\s+/).length : 0;
  st.modes[mode] = (st.modes[mode] || 0) + 1;
  localStorage.setItem("writeflow_insights", JSON.stringify(st));
}

function recordLocalPattern(original, replacement) {
  const orig = (original || "").trim();
  const rep = (replacement || "").trim();
  if (!orig || !rep || orig.toLowerCase() === rep.toLowerCase() || orig.split(/\s+/).length > 4) return;
  const st = getLocalInsightsState();
  st.fixes += 1;
  const key = `${orig.toLowerCase()}|||${rep}`;
  st.patterns[key] = (st.patterns[key] || 0) + 1;
  localStorage.setItem("writeflow_insights", JSON.stringify(st));
}

let cachedRecurringPatterns = [];

function escapeRegex(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function updatePredictorBanner(text) {
  const banner = document.getElementById("predictor-banner");
  const textEl = document.getElementById("predictor-text");
  const applyBtn = document.getElementById("predictor-apply-btn");
  if (!banner || !textEl || !applyBtn) return;

  const personal = getLocalPersonalRules();
  const candidates = [
    ...Object.entries(personal).map(([original, replacement]) => ({ original, replacement, count: 0, saved: true })),
    ...cachedRecurringPatterns,
  ];
  const localPatterns = getLocalInsightsState().patterns || {};
  for (const [key, count] of Object.entries(localPatterns)) {
    const [orig, rep] = key.split("|||");
    if (orig && rep && count >= 2 && !candidates.some((c) => c.original.toLowerCase() === orig)) {
      candidates.push({ original: orig, replacement: rep, count });
    }
  }

  for (const cand of candidates) {
    if (!cand.original || !cand.replacement) continue;
    const rx = new RegExp(`\\b${escapeRegex(cand.original)}\\b`, "i");
    const m = rx.exec(text);
    if (m) {
      textEl.textContent = `Mistake-Pattern Predictor: You often replace "${m[0]}" with "${cand.replacement}".`;
      applyBtn.classList.remove("hidden");
      applyBtn.onclick = () => {
        pushUndoState();
        inputEl.value = text.slice(0, m.index) + cand.replacement + text.slice(m.index + m[0].length);
        recordLocalPattern(m[0], cand.replacement);
        banner.classList.add("hidden");
        runCheck();
      };
      banner.classList.remove("hidden");
      return;
    }
  }
  banner.classList.add("hidden");
}

async function savePersonalRule(original, replacement) {
  const orig = (original || "").trim().toLowerCase();
  const rep = (replacement || "").trim();
  if (!orig || !rep) return;
  const rules = getLocalPersonalRules();
  rules[orig] = rep;
  saveLocalPersonalRules(rules);

  const token = localStorage.getItem("writeflow_token");
  if (token) {
    try {
      const getRes = await fetch(apiUrl("/preferences"), {
        headers: { Authorization: `Bearer ${token}` },
      });
      const pref = getRes.ok ? await getRes.json() : { rules: {}, ignored: [] };
      const mergedRules = { ...(pref.rules || {}), [orig]: rep };
      await fetch(apiUrl("/preferences"), {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ rules: mergedRules, ignored: pref.ignored || [] }),
      });
    } catch {}
  }
}

function runOfflineLocalCheck(text) {
  const dict = new Set(getLocalDict());
  const personal = getLocalPersonalRules();
  const issues = [];
  const addIssue = (offset, length, category, message, replacements) => {
    const slice = text.slice(offset, offset + length);
    if (dict.has(slice.toLowerCase())) return;
    if (issues.some((i) => !(offset + length <= i.offset || offset >= i.offset + i.length))) return;
    issues.push({ offset, length, category, message, replacements });
  };
  for (const [origRule, repRule] of Object.entries(personal)) {
    if (!origRule || !repRule) continue;
    const prx = new RegExp(`\\b${escapeRegex(origRule)}\\b`, "gi");
    let pm;
    while ((pm = prx.exec(text)) !== null) {
      const rep = pm[0][0] === pm[0][0].toUpperCase() && repRule[0] === repRule[0].toLowerCase()
        ? repRule[0].toUpperCase() + repRule.slice(1)
        : repRule;
      addIssue(pm.index, pm[0].length, "Learned", `Personal rule: '${pm[0]}' → '${rep}'`, [rep]);
    }
  }
  const rules = [
    [/\b(still\s+not\s+worked)\b/gi, "Correctness", (m) => (m[0] === "S" ? "Still not working" : "still not working"), "Use continuous or present-perfect form."],
    [/\b(wasn't|wasnt|was\s+not|weren't|werent|were\s+not)\s+(worked|work)\b/gi, "Correctness", (m) => (m[0] === "W" ? "Didn't work" : "didn't work"), "Use 'didn't work'."],
    [/\b(he|she|it)\s+don't\b/gi, "Correctness", (m) => `${m.split(/\s+/)[0]} doesn't`, "Subject-verb agreement: use 'doesn't'."],
    [/\b(I|you|we|they)\s+doesn't\b/gi, "Correctness", (m) => `${m.split(/\s+/)[0]} don't`, "Subject-verb agreement: use 'don't'."],
    [/\b(could|should|would)\s+of\b/gi, "Correctness", (m) => `${m.split(/\s+/)[0]} have`, "Use 'have' instead of 'of'."],
    [/\bmore\s+(better|faster|easier|harder|cheaper|simpler|stronger)\b/gi, "Correctness", (m) => m.split(/\s+/)[1], "Avoid double comparative."],
    [/\b(revert|return|reply)\s+back\b/gi, "Clarity", (m) => m.split(/\s+/)[0], "Redundant 'back'."],
    [/\bin order to\b/gi, "Clarity", (m) => (m[0] === "I" ? "To" : "to"), "Wordy phrase. 'To' is more concise."],
    [/\bdue to the fact that\b/gi, "Clarity", (m) => (m[0] === "D" ? "Because" : "because"), "Wordy phrase. Use 'because'."],
    [/\bjust wanted to\b/gi, "Delivery", () => "wanted to", "Confidence: remove 'just' to sound direct."],
    [/\bbasically\b/gi, "Delivery", () => "", "Filler word: consider removing."],
    [/(?<=^|\s)i(?=\s|['’]|$|[.,!?])/g, "Correctness", () => "I", "Capitalize pronoun 'I'."],
    [/\b([a-zA-Z]{2,})\s+\1\b/gi, "Correctness", (m) => m.split(/\s+/)[0], "Repeated word."],
    [/(?<=\S) {2,}(?=\S)/g, "Correctness", () => " ", "Extra space."],
    [/(?<=\S)\s+([,;:.!?])/g, "Correctness", (m) => m.trim(), "Remove space before punctuation."],
  ];
  const typos = {
    teh: "the", recieve: "receive", seperate: "separate", definately: "definitely",
    occured: "occurred", untill: "until", acheive: "achieve", beleive: "believe",
    wierd: "weird", thier: "their", freind: "friend", writting: "writing",
    grammer: "grammar", becuase: "because", dont: "don't", wasnt: "wasn't", didnt: "didn't",
  };
  for (const [rx, cat, repFn, msg] of rules) {
    let m;
    while ((m = rx.exec(text)) !== null) {
      addIssue(m.index, m[0].length, cat, msg, [repFn(m[0])]);
    }
  }
  const wordRx = /\b[a-zA-Z]{2,}\b/g;
  let wm;
  while ((wm = wordRx.exec(text)) !== null) {
    const rep = typos[wm[0].toLowerCase()];
    if (rep) {
      const cased = wm[0][0] === wm[0][0].toUpperCase() ? rep[0].toUpperCase() + rep.slice(1) : rep;
      addIssue(wm.index, wm[0].length, "Spelling", `Possible spelling mistake: '${wm[0]}'`, [cased]);
    }
  }
  issues.sort((a, b) => a.offset - b.offset);
  let corrected = text;
  let lastStart = Infinity;
  for (const iss of [...issues].sort((a, b) => b.offset - a.offset)) {
    const end = iss.offset + iss.length;
    if (end <= lastStart && iss.replacements.length) {
      corrected = corrected.slice(0, iss.offset) + iss.replacements[0] + corrected.slice(end);
      lastStart = iss.offset;
    }
  }
  const words = text.trim() ? text.trim().split(/\s+/).length : 0;
  return {
    original: text,
    corrected,
    issues,
    stats: {
      word_count: words,
      score: Math.max(40, 100 - issues.length * 6),
      readability_label: "Local Offline",
      reading_time_sec: Math.max(1, Math.round((words / 200) * 60)),
    },
    log_id: null,
  };
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function filterIssuesByCategory(issues) {
  if (activeCategory === "ALL") return issues;
  if (activeCategory === "Correctness") {
    return issues.filter((i) => {
      const c = (i.category || "Correctness").toLowerCase();
      return c === "correctness" || c === "spelling";
    });
  }
  return issues.filter((i) => (i.category || "Correctness").toLowerCase() === activeCategory.toLowerCase());
}

function updateCategoryFilterLabels(issues) {
  if (!catFiltersEl) return;
  const counts = {
    ALL: issues.length,
    Correctness: issues.filter((i) => ["correctness", "spelling"].includes((i.category || "Correctness").toLowerCase())).length,
    Clarity: issues.filter((i) => (i.category || "").toLowerCase() === "clarity").length,
    Delivery: issues.filter((i) => (i.category || "").toLowerCase() === "delivery").length,
    Style: issues.filter((i) => (i.category || "").toLowerCase() === "style").length,
  };
  catFiltersEl.querySelectorAll(".wf-filter-pill").forEach((btn) => {
    const cat = btn.dataset.cat;
    btn.classList.toggle("is-active", cat === activeCategory);
    const label = cat === "ALL" ? "All" : cat;
    btn.textContent = counts[cat] ? `${label} (${counts[cat]})` : label;
  });
}

if (catFiltersEl) {
  catFiltersEl.addEventListener("click", (e) => {
    const btn = e.target.closest(".wf-filter-pill");
    if (!btn) return;
    activeCategory = btn.dataset.cat || "ALL";
    renderHighlights(inputEl.value, currentIssues);
    renderIssues(currentIssues);
  });
}

function renderHighlights(text, issues) {
  if (!backdropEl) return;
  if (!text) {
    backdropEl.innerHTML = "";
    return;
  }
  const sorted = [...filterIssuesByCategory(issues)]
    .filter((i) => Number.isInteger(i.offset) && Number.isInteger(i.length) && i.length > 0)
    .sort((a, b) => a.offset - b.offset);

  let html = "";
  let cursor = 0;
  for (const iss of sorted) {
    const start = Math.max(cursor, iss.offset);
    const end = Math.min(text.length, iss.offset + iss.length);
    if (start >= end) continue;
    html += escapeHtml(text.slice(cursor, start));
    const cat = (iss.category || "Correctness").toLowerCase();
    html += `<mark class="wf-mark wf-mark-${cat}">${escapeHtml(text.slice(start, end))}</mark>`;
    cursor = end;
  }
  html += escapeHtml(text.slice(cursor));
  if (text.endsWith("\n")) html += " ";
  backdropEl.innerHTML = html;
  backdropEl.scrollTop = inputEl.scrollTop;
  backdropEl.scrollLeft = inputEl.scrollLeft;
}

function renderStats(stats, text) {
  const words = stats?.word_count ?? (text.trim() ? text.trim().split(/\s+/).length : 0);
  document.getElementById("stat-words").textContent = `${words} word${words === 1 ? "" : "s"}`;
  document.getElementById("stat-score").textContent = stats ? `Score: ${stats.score}/100` : "Score: —";
  document.getElementById("stat-readability").textContent = stats
    ? `Readability: ${stats.readability_label} (~${stats.reading_time_sec}s read)`
    : "Readability: —";
}

function applySingleIssue(issue, replacement) {
  const text = inputEl.value;
  const start = issue.offset;
  const end = start + issue.length;
  if (start < 0 || end > text.length) return;
  const origSlice = text.slice(start, end);
  pushUndoState();
  recordLocalPattern(origSlice, replacement);
  inputEl.value = text.slice(0, start) + replacement + text.slice(end);
  sendFeedback(true);
  runCheck();
}

function renderIssues(issues) {
  updateCategoryFilterLabels(issues);
  const visibleIssues = filterIssuesByCategory(issues);
  issuesListEl.innerHTML = "";
  issuesCountEl.textContent = String(visibleIssues.length);

  const fixable = visibleIssues.filter((i) => i.replacements && i.replacements.length > 0);
  fixAllBtn.classList.toggle("hidden", fixable.length === 0);
  fixAllBtn.textContent = `Fix All (${fixable.length})`;

  if (!visibleIssues.length) {
    issuesEmptyEl.textContent = inputEl.value.trim()
      ? (issues.length ? `No ${activeCategory} suggestions.` : "Great writing! No spelling, grammar, or clarity issues found.")
      : "No issues detected yet. Type at least a few words to begin.";
    issuesEmptyEl.classList.remove("hidden");
    return;
  }
  issuesEmptyEl.classList.add("hidden");

  const text = inputEl.value;
  visibleIssues.forEach((iss) => {
    const li = document.createElement("li");
    li.className = "p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2";

    const top = document.createElement("div");
    top.className = "flex items-center justify-between gap-2";

    const cat = iss.category || "Correctness";
    const badge = document.createElement("span");
    badge.className = `wf-badge wf-badge-${cat.toLowerCase()}`;
    badge.textContent = cat;
    top.appendChild(badge);

    const rightBtns = document.createElement("div");
    rightBtns.className = "flex items-center gap-1.5";
    const snippet = text.slice(iss.offset, iss.offset + iss.length);
    if (cat === "Spelling" && snippet && /^[A-Za-z'-]{2,}$/.test(snippet)) {
      const addDictBtn = document.createElement("button");
      addDictBtn.type = "button";
      addDictBtn.className = "wf-card-action";
      addDictBtn.textContent = "+ Dictionary";
      addDictBtn.onclick = async () => {
        await addWordToDictionary(snippet);
        currentIssues = currentIssues.filter((item) => item !== iss);
        renderHighlights(inputEl.value, currentIssues);
        renderIssues(currentIssues);
      };
      rightBtns.appendChild(addDictBtn);
    }

    const dismissBtn = document.createElement("button");
    dismissBtn.className = "wf-dismiss-btn";
    dismissBtn.title = "Dismiss suggestion";
    dismissBtn.textContent = "×";
    dismissBtn.onclick = () => {
      currentIssues = currentIssues.filter((item) => item !== iss);
      renderHighlights(inputEl.value, currentIssues);
      renderIssues(currentIssues);
    };
    rightBtns.appendChild(dismissBtn);
    top.appendChild(rightBtns);
    li.appendChild(top);

    if (snippet) {
      const ctx = document.createElement("div");
      ctx.className = "text-xs text-slate-400";
      ctx.innerHTML = `<span style="text-decoration:line-through;color:#fda4af;">${escapeHtml(snippet)}</span>`;
      li.appendChild(ctx);
    }

    const msg = document.createElement("p");
    msg.className = "text-xs text-slate-300";
    msg.textContent = iss.message;
    li.appendChild(msg);

    if (iss.replacements && iss.replacements.length) {
      const actions = document.createElement("div");
      actions.className = "flex flex-wrap gap-2";
      iss.replacements.forEach((rep) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "wf-pill-btn";
        b.textContent = rep === "" ? "Remove" : rep;
        b.onclick = () => applySingleIssue(iss, rep);
        actions.appendChild(b);
      });
      li.appendChild(actions);
    }

    issuesListEl.appendChild(li);
  });
}

async function runCheck(useAiRewrite = false) {
  const seq = ++activeCheckSeq;
  const btn = document.getElementById("check-btn");
  const aiBtn = document.getElementById("ai-rewrite-btn");
  const brandMark = document.getElementById("brand-mark");
  const rawText = inputEl.value;
  if (!rawText.trim()) {
    currentIssues = [];
    renderHighlights("", []);
    renderIssues([]);
    renderStats(null, "");
    document.getElementById("output-text").textContent = "";
    document.getElementById("feedback-actions").classList.add("hidden");
    checkStatusEl.textContent = "Ready";
    btn.disabled = false;
    if (aiBtn) aiBtn.disabled = false;
    brandMark.classList.remove("is-generating");
    brandMark.setAttribute("aria-busy", "false");
    return;
  }
  if (!navigator.onLine) {
    const localData = runOfflineLocalCheck(rawText);
    currentLogId = null;
    currentIssues = localData.issues;
    renderHighlights(inputEl.value, currentIssues);
    renderIssues(currentIssues);
    renderStats(localData.stats, inputEl.value);
    document.getElementById("output-text").textContent = localData.corrected || "";
    document.getElementById("feedback-actions").classList.remove("hidden");
    checkStatusEl.textContent = currentIssues.length
      ? `${currentIssues.length} local fix${currentIssues.length === 1 ? "" : "es"}`
      : "✓ Offline OK";
    btn.disabled = false;
    if (aiBtn) aiBtn.disabled = false;
    brandMark.classList.remove("is-generating");
    brandMark.setAttribute("aria-busy", "false");
    return;
  }

  btn.disabled = true;
  if (aiBtn) aiBtn.disabled = true;
  brandMark.classList.add("is-generating");
  brandMark.setAttribute("aria-busy", "true");
  checkStatusEl.textContent = useAiRewrite ? "AI Rewriting..." : "Checking...";
  editorError.classList.add("hidden");
  recordLocalCheck(rawText, modeSelect.value);
  updatePredictorBanner(rawText);

  try {
    const token = localStorage.getItem("writeflow_token");
    const endpoint = token ? "/check" : "/try";
    const lang = langSelect ? langSelect.value : "en-US";
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const payload = token
      ? { text: rawText, mode: modeSelect.value, lang, fast: !useAiRewrite }
      : { text: rawText.slice(0, 1000), lang, data_improvement_consent: true };
    const res = await fetch(apiUrl(endpoint), {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
    });
    if (seq !== activeCheckSeq) return;
    if (res.status === 401) {
      localStorage.removeItem("writeflow_token");
      updateView();
      return;
    }
    const data = await res.json();
    if (seq !== activeCheckSeq) return;
    if (!res.ok) throw new Error(data.detail || "Could not check text");

    const localDict = new Set(getLocalDict());
    currentLogId = data.log_id;
    currentIssues = (data.issues || []).filter((iss) => {
      const slice = inputEl.value.slice(iss.offset, iss.offset + iss.length).toLowerCase();
      return !(iss.category === "Spelling" && localDict.has(slice));
    });
    renderHighlights(inputEl.value, currentIssues);
    renderIssues(currentIssues);
    renderStats(data.stats, inputEl.value);

    document.getElementById("output-text").textContent = data.corrected || "";
    document.getElementById("feedback-actions").classList.remove("hidden");
    checkStatusEl.textContent = currentIssues.length
      ? `${currentIssues.length} suggestion${currentIssues.length === 1 ? "" : "s"}`
      : "✓ Looking good";
  } catch (err) {
    if (seq !== activeCheckSeq) return;
    const localData = runOfflineLocalCheck(rawText);
    currentLogId = null;
    currentIssues = localData.issues;
    renderHighlights(inputEl.value, currentIssues);
    renderIssues(currentIssues);
    renderStats(localData.stats, inputEl.value);
    document.getElementById("output-text").textContent = localData.corrected || "";
    document.getElementById("feedback-actions").classList.remove("hidden");
    editorError.textContent = `${err.message || "Backend unreachable"} — showing local offline checks.`;
    editorError.classList.remove("hidden");
    checkStatusEl.textContent = "Local Fallback";
  } finally {
    if (seq === activeCheckSeq) {
      btn.disabled = false;
      if (aiBtn) aiBtn.disabled = false;
      brandMark.classList.remove("is-generating");
      brandMark.setAttribute("aria-busy", "false");
    }
  }
}

document.getElementById("check-btn").onclick = () => runCheck(false);
const aiRewriteBtn = document.getElementById("ai-rewrite-btn");
if (aiRewriteBtn) {
  aiRewriteBtn.onclick = () => runCheck(true);
}
modeSelect.onchange = () => {
  if (inputEl.value.trim()) runCheck(false);
};

inputEl.addEventListener("scroll", () => {
  if (backdropEl) {
    backdropEl.scrollTop = inputEl.scrollTop;
    backdropEl.scrollLeft = inputEl.scrollLeft;
  }
});

if (typeof ResizeObserver !== "undefined" && backdropEl) {
  new ResizeObserver(() => {
    backdropEl.style.height = `${inputEl.clientHeight}px`;
  }).observe(inputEl);
}

inputEl.addEventListener("input", () => {
  renderHighlights(inputEl.value, []);
  renderStats(null, inputEl.value);
  updatePredictorBanner(inputEl.value);
  clearTimeout(autoCheckTimer);
  if (!autoCheckToggle.checked) return;
  if (!inputEl.value.trim()) {
    runCheck();
    return;
  }
  checkStatusEl.textContent = "Typing...";
  autoCheckTimer = setTimeout(() => runCheck(false), 650);
});

document.getElementById("clear-btn").onclick = () => {
  if (inputEl.value) pushUndoState();
  inputEl.value = "";
  runCheck();
  inputEl.focus();
};

fixAllBtn.onclick = () => {
  let updated = inputEl.value;
  let lastStart = Infinity;
  const sorted = [...filterIssuesByCategory(currentIssues)]
    .filter((i) => i.replacements && i.replacements.length > 0)
    .sort((a, b) => b.offset - a.offset);
  if (!sorted.length) return;
  pushUndoState();
  for (const iss of sorted) {
    const start = iss.offset;
    const end = start + iss.length;
    if (start >= 0 && end <= updated.length && end <= lastStart) {
      recordLocalPattern(updated.slice(start, end), iss.replacements[0]);
      updated = updated.slice(0, start) + iss.replacements[0] + updated.slice(end);
      lastStart = start;
    }
  }
  inputEl.value = updated;
  sendFeedback(true);
  runCheck();
};

document.getElementById("apply-rewrite-btn").onclick = async () => {
  const corrected = document.getElementById("output-text").textContent;
  if (!corrected) return;
  pushUndoState();
  inputEl.value = corrected;
  await sendFeedback(true);
  runCheck();
};

async function sendFeedback(accepted) {
  if (!currentLogId) return;
  await fetch(apiUrl("/feedback"), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${localStorage.getItem("writeflow_token")}`,
    },
    body: JSON.stringify({ log_id: currentLogId, accepted }),
  });
}

document.getElementById("accept-btn").onclick = async () => {
  const corrected = document.getElementById("output-text").textContent;
  await navigator.clipboard.writeText(corrected);
  await sendFeedback(true);
  document.getElementById("accept-btn").textContent = "Copied!";
  setTimeout(() => (document.getElementById("accept-btn").textContent = "Copy"), 1500);
};

document.getElementById("reject-btn").onclick = async () => {
  await sendFeedback(false);
  document.getElementById("feedback-actions").classList.add("hidden");
};

// Forgot & Reset Password (Resend)
const authForm = document.getElementById("auth-form");
const forgotForm = document.getElementById("forgot-form");
const resetForm = document.getElementById("reset-form");
const urlParams = new URLSearchParams(window.location.search);
const resetToken = urlParams.get("reset_token");

if (resetToken) {
  authForm.classList.add("hidden");
  resetForm.classList.remove("hidden");
}

document.getElementById("forgot-link").onclick = () => {
  authForm.classList.add("hidden");
  forgotForm.classList.remove("hidden");
};

document.getElementById("back-to-login").onclick = () => {
  forgotForm.classList.add("hidden");
  authForm.classList.remove("hidden");
};

forgotForm.onsubmit = async (e) => {
  e.preventDefault();
  const msgEl = document.getElementById("forgot-msg");
  const email = document.getElementById("forgot-email").value.trim();
  msgEl.classList.remove("hidden");
  msgEl.className = "text-xs text-slate-400";
  msgEl.textContent = "Sending reset link...";
  try {
    const res = await fetch(apiUrl("/auth/forgot-password"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    const data = await res.json();
    msgEl.className = "text-xs text-emerald-400";
    msgEl.textContent = data.message || "Check your inbox for the reset link.";
  } catch (err) {
    msgEl.className = "text-xs text-rose-400";
    msgEl.textContent = err.message;
  }
};

resetForm.onsubmit = async (e) => {
  e.preventDefault();
  const msgEl = document.getElementById("reset-msg");
  const newPassword = document.getElementById("reset-password").value;
  msgEl.classList.remove("hidden");
  try {
    const res = await fetch(apiUrl("/auth/reset-password"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: resetToken, new_password: newPassword }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Reset failed");
    msgEl.className = "text-xs text-emerald-400";
    msgEl.textContent = data.message;
    setTimeout(() => {
      window.history.replaceState({}, document.title, "/");
      resetForm.classList.add("hidden");
      authForm.classList.remove("hidden");
    }, 1500);
  } catch (err) {
    msgEl.className = "text-xs text-rose-400";
    msgEl.textContent = err.message;
  }
};

// Account & Privacy Modal
const privacyModal = document.getElementById("privacy-modal");
const consentToggle = document.getElementById("privacy-consent-toggle");
const privacyStatus = document.getElementById("privacy-status");

document.getElementById("privacy-btn").onclick = async () => {
  privacyModal.classList.remove("hidden");
  privacyStatus.classList.add("hidden");
  const res = await fetch(apiUrl("/auth/me"), {
    headers: { Authorization: `Bearer ${localStorage.getItem("writeflow_token")}` },
  });
  if (res.ok) {
    const me = await res.json();
    consentToggle.checked = !!me.data_improvement_consent;
    document.getElementById("privacy-stats").textContent =
      `Signed in as ${me.email} • Saved improvement logs: ${me.saved_logs_count}`;
  }
};

document.getElementById("close-privacy").onclick = () => privacyModal.classList.add("hidden");

consentToggle.onchange = async () => {
  const res = await fetch(apiUrl("/auth/consent"), {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${localStorage.getItem("writeflow_token")}`,
    },
    body: JSON.stringify({ data_improvement_consent: consentToggle.checked }),
  });
  if (res.ok) {
    privacyStatus.textContent = consentToggle.checked ? "Consent enabled." : "Consent revoked — future checks will not be logged.";
    privacyStatus.classList.remove("hidden");
  }
};

document.getElementById("delete-account-btn").onclick = async () => {
  if (!confirm("Permanently delete your account and all saved logs? This cannot be undone.")) return;
  const res = await fetch(apiUrl("/auth/me"), {
    method: "DELETE",
    headers: { Authorization: `Bearer ${localStorage.getItem("writeflow_token")}` },
  });
  if (res.ok) {
    localStorage.removeItem("writeflow_token");
    localStorage.removeItem("writeflow_email");
    privacyModal.classList.add("hidden");
    updateView();
  }
};

// Writing Insights & Mistake-Pattern Predictor Modal
const insightsModal = document.getElementById("insights-modal");
const insightsBtn = document.getElementById("insights-btn");

function buildLocalInsightsPayload() {
  const st = getLocalInsightsState();
  const patterns = Object.entries(st.patterns || {})
    .map(([k, count]) => {
      const [original, replacement] = k.split("|||");
      return { original, replacement, count };
    })
    .filter((p) => p.original && p.replacement)
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const topModes = Object.entries(st.modes || {})
    .map(([mode, count]) => ({ mode, count }))
    .sort((a, b) => b.count - a.count);
  return {
    total_checks: st.checks || 0,
    accepted_fixes: st.fixes || 0,
    total_words_checked: st.words || 0,
    acceptance_rate: st.checks ? Math.round(((st.fixes || 0) / st.checks) * 1000) / 10 : 0,
    recurring_patterns: patterns,
    top_modes: topModes,
    watch_out_tip: patterns.length
      ? `Top local pattern: '${patterns[0].original}' → '${patterns[0].replacement}' (${patterns[0].count}×).`
      : "Apply suggestions in the editor to build your personal mistake-pattern predictor.",
  };
}

function renderInsights(data) {
  document.getElementById("ins-checks").textContent = String(data.total_checks || 0);
  document.getElementById("ins-fixes").textContent = String(data.accepted_fixes || 0);
  document.getElementById("ins-words").textContent = String(data.total_words_checked || 0);
  document.getElementById("ins-rate").textContent = `${data.acceptance_rate || 0}%`;
  document.getElementById("insights-tip").textContent = data.watch_out_tip || "";

  cachedRecurringPatterns = data.recurring_patterns || [];
  const patEl = document.getElementById("insights-patterns");
  patEl.innerHTML = "";
  const savedRules = getLocalPersonalRules();
  if (!cachedRecurringPatterns.length) {
    patEl.innerHTML = `<li class="text-slate-400">No recurring patterns recorded yet.</li>`;
  } else {
    cachedRecurringPatterns.forEach((p) => {
      const li = document.createElement("li");
      li.className = "flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800";
      const left = document.createElement("span");
      left.innerHTML = `<span class="text-rose-300" style="text-decoration:line-through;">${escapeHtml(p.original)}</span> → <span class="text-emerald-300 font-semibold">${escapeHtml(p.replacement)}</span> <span class="text-slate-400">(${p.count}×)</span>`;
      const btn = document.createElement("button");
      btn.type = "button";
      const already = Boolean(savedRules[p.original.toLowerCase()]);
      btn.className = already ? "wf-card-action" : "wf-pill-btn";
      btn.textContent = already ? "Saved" : "Save Rule";
      btn.disabled = already;
      btn.onclick = async () => {
        await savePersonalRule(p.original, p.replacement);
        btn.textContent = "Saved";
        btn.disabled = true;
        btn.className = "wf-card-action";
        if (inputEl.value.trim()) updatePredictorBanner(inputEl.value);
      };
      li.append(left, btn);
      patEl.appendChild(li);
    });
  }

  const modesEl = document.getElementById("insights-modes");
  modesEl.innerHTML = "";
  const modes = data.top_modes || [];
  if (!modes.length) {
    modesEl.innerHTML = `<p class="text-slate-400">No checks recorded yet.</p>`;
  } else {
    const maxCount = Math.max(...modes.map((m) => m.count), 1);
    modes.forEach((m) => {
      const wrap = document.createElement("div");
      wrap.className = "space-y-1";
      const row = document.createElement("div");
      row.className = "flex justify-between text-slate-300";
      row.innerHTML = `<span class="capitalize">${escapeHtml(m.mode)}</span><span class="text-slate-400">${m.count}</span>`;
      const track = document.createElement("div");
      track.className = "wf-bar-track";
      const fill = document.createElement("div");
      fill.className = "wf-bar-fill";
      fill.style.width = `${Math.round((m.count / maxCount) * 100)}%`;
      track.appendChild(fill);
      wrap.append(row, track);
      modesEl.appendChild(wrap);
    });
  }
}

async function refreshInsightsData() {
  const token = localStorage.getItem("writeflow_token");
  if (!token) {
    const localData = buildLocalInsightsPayload();
    cachedRecurringPatterns = localData.recurring_patterns;
    return localData;
  }
  try {
    const res = await fetch(apiUrl("/user/stats"), {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.ok) {
      const serverData = await res.json();
      cachedRecurringPatterns = serverData.recurring_patterns || [];
      return serverData;
    }
  } catch {}
  return buildLocalInsightsPayload();
}

if (insightsBtn && insightsModal) {
  insightsBtn.onclick = async () => {
    insightsModal.classList.remove("hidden");
    renderInsights(buildLocalInsightsPayload());
    const data = await refreshInsightsData();
    renderInsights(data);
  };
  document.getElementById("close-insights").onclick = () => insightsModal.classList.add("hidden");
}

// Personal Dictionary Modal
const dictModal = document.getElementById("dict-modal");
const dictListEl = document.getElementById("dict-list");

function renderDictionaryList(words) {
  if (!dictListEl) return;
  dictListEl.innerHTML = "";
  if (!words.length) {
    dictListEl.innerHTML = `<li class="text-slate-400">No custom words added yet.</li>`;
    return;
  }
  words.forEach((word) => {
    const li = document.createElement("li");
    li.className = "flex items-center justify-between px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800";
    const span = document.createElement("span");
    span.textContent = word;
    const del = document.createElement("button");
    del.type = "button";
    del.className = "text-rose-300 hover:text-rose-200";
    del.textContent = "Remove";
    del.onclick = async () => {
      await removeWordFromDictionary(word);
      renderDictionaryList(getLocalDict());
      if (inputEl.value.trim()) runCheck();
    };
    li.append(span, del);
    dictListEl.appendChild(li);
  });
}

const dictBtn = document.getElementById("dict-btn");
if (dictBtn && dictModal) {
  dictBtn.onclick = async () => {
    dictModal.classList.remove("hidden");
    renderDictionaryList(getLocalDict());
    const synced = await syncDictionaryFromServer();
    renderDictionaryList(synced);
  };
  document.getElementById("close-dict").onclick = () => dictModal.classList.add("hidden");
  document.getElementById("dict-form").onsubmit = async (e) => {
    e.preventDefault();
    const wordInput = document.getElementById("dict-word-input");
    const w = wordInput.value.trim();
    if (!w) return;
    await addWordToDictionary(w);
    wordInput.value = "";
    renderDictionaryList(getLocalDict());
    if (inputEl.value.trim()) runCheck();
  };
}

updateView();

// Offline / Online status handling
const offlineBanner = document.getElementById("offline-banner");
const checkBtn = document.getElementById("check-btn");
function syncOnlineStatus() {
  const online = navigator.onLine;
  if (offlineBanner) offlineBanner.classList.toggle("hidden", online);
  if (checkBtn) {
    checkBtn.disabled = false;
    checkBtn.title = online ? "" : "Running local offline checks.";
  }
}
window.addEventListener("online", syncOnlineStatus);
window.addEventListener("offline", syncOnlineStatus);
syncOnlineStatus();

// PWA Install prompt ("Add to Home Screen")
let deferredPrompt = null;
const installBtn = document.getElementById("install-btn");
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferredPrompt = e;
  if (installBtn) installBtn.classList.remove("hidden");
});
if (installBtn) {
  installBtn.onclick = async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
    deferredPrompt = null;
    installBtn.classList.add("hidden");
  };
}

// Register minimal static-shell Service Worker
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch((error) => {
    console.error("WriteFlow service worker registration failed:", error);
  });
}

