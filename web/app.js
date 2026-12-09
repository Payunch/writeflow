const API_BASE = (window.WRITEFLOW_API_BASE || "").replace(/\/+$/, "");

function apiUrl(path) {
  if (!API_BASE) {
    throw new Error("WriteFlow API is not configured yet.");
  }
  if (window.location.protocol === "https:" && !API_BASE.startsWith("https://")) {
    throw new Error("WriteFlow requires an HTTPS API endpoint.");
  }
  return `${API_BASE}${path}`;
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
let autoCheckTimer = null;
let activeCheckSeq = 0;

const inputEl = document.getElementById("input-text");
const backdropEl = document.getElementById("highlight-backdrop");
const modeSelect = document.getElementById("mode-select");
const autoCheckToggle = document.getElementById("autocheck-toggle");
const checkStatusEl = document.getElementById("check-status");
const issuesListEl = document.getElementById("issues-list");
const issuesCountEl = document.getElementById("issues-count");
const issuesEmptyEl = document.getElementById("issues-empty");
const fixAllBtn = document.getElementById("fix-all-btn");

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function renderHighlights(text, issues) {
  if (!backdropEl) return;
  if (!text) {
    backdropEl.innerHTML = "";
    return;
  }
  const sorted = [...issues]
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
  inputEl.value = text.slice(0, start) + replacement + text.slice(end);
  sendFeedback(true);
  runCheck();
}

function renderIssues(issues) {
  issuesListEl.innerHTML = "";
  issuesCountEl.textContent = String(issues.length);

  const fixable = issues.filter((i) => i.replacements && i.replacements.length > 0);
  fixAllBtn.classList.toggle("hidden", fixable.length === 0);
  fixAllBtn.textContent = `Fix All (${fixable.length})`;

  if (!issues.length) {
    issuesEmptyEl.textContent = inputEl.value.trim()
      ? "Great writing! No spelling, grammar, or clarity issues found."
      : "No issues detected yet. Type at least a few words to begin.";
    issuesEmptyEl.classList.remove("hidden");
    return;
  }
  issuesEmptyEl.classList.add("hidden");

  const text = inputEl.value;
  issues.forEach((iss, idx) => {
    const li = document.createElement("li");
    li.className = "p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2";

    const top = document.createElement("div");
    top.className = "flex items-center justify-between gap-2";

    const cat = iss.category || "Correctness";
    const badge = document.createElement("span");
    badge.className = `wf-badge wf-badge-${cat.toLowerCase()}`;
    badge.textContent = cat;
    top.appendChild(badge);

    const dismissBtn = document.createElement("button");
    dismissBtn.className = "wf-dismiss-btn";
    dismissBtn.title = "Dismiss suggestion";
    dismissBtn.textContent = "×";
    dismissBtn.onclick = () => {
      currentIssues = currentIssues.filter((_, i) => i !== idx);
      renderHighlights(inputEl.value, currentIssues);
      renderIssues(currentIssues);
    };
    top.appendChild(dismissBtn);
    li.appendChild(top);

    const snippet = text.slice(iss.offset, iss.offset + iss.length);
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

async function runCheck() {
  const seq = ++activeCheckSeq;
  const btn = document.getElementById("check-btn");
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
    brandMark.classList.remove("is-generating");
    brandMark.setAttribute("aria-busy", "false");
    return;
  }
  if (!navigator.onLine) {
    checkStatusEl.textContent = "Offline";
    btn.disabled = false;
    brandMark.classList.remove("is-generating");
    brandMark.setAttribute("aria-busy", "false");
    return;
  }

  btn.disabled = true;
  brandMark.classList.add("is-generating");
  brandMark.setAttribute("aria-busy", "true");
  checkStatusEl.textContent = "Checking...";
  editorError.classList.add("hidden");

  try {
    const token = localStorage.getItem("writeflow_token");
    const endpoint = token ? "/check" : "/try";
    const headers = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const payload = token
      ? { text: rawText, mode: modeSelect.value }
      : { text: rawText.slice(0, 1000), lang: "en-US", data_improvement_consent: true };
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

    currentLogId = data.log_id;
    currentIssues = data.issues || [];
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
    editorError.textContent = err.message || "Could not check text";
    editorError.classList.remove("hidden");
    checkStatusEl.textContent = "Error";
  } finally {
    if (seq === activeCheckSeq) {
      btn.disabled = false;
      brandMark.classList.remove("is-generating");
      brandMark.setAttribute("aria-busy", "false");
    }
  }
}

document.getElementById("check-btn").onclick = runCheck;
modeSelect.onchange = () => {
  if (inputEl.value.trim()) runCheck();
};

inputEl.addEventListener("scroll", () => {
  if (backdropEl) backdropEl.scrollTop = inputEl.scrollTop;
});

inputEl.addEventListener("input", () => {
  renderHighlights(inputEl.value, []);
  renderStats(null, inputEl.value);
  clearTimeout(autoCheckTimer);
  if (!autoCheckToggle.checked) return;
  if (!inputEl.value.trim()) {
    runCheck();
    return;
  }
  checkStatusEl.textContent = "Typing...";
  autoCheckTimer = setTimeout(runCheck, 900);
});

document.getElementById("clear-btn").onclick = () => {
  inputEl.value = "";
  runCheck();
  inputEl.focus();
};

fixAllBtn.onclick = () => {
  let updated = inputEl.value;
  let lastStart = Infinity;
  const sorted = [...currentIssues]
    .filter((i) => i.replacements && i.replacements.length > 0)
    .sort((a, b) => b.offset - a.offset);
  for (const iss of sorted) {
    const start = iss.offset;
    const end = start + iss.length;
    if (start >= 0 && end <= updated.length && end <= lastStart) {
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

updateView();

// Offline / Online status handling
const offlineBanner = document.getElementById("offline-banner");
const checkBtn = document.getElementById("check-btn");
function syncOnlineStatus() {
  const online = navigator.onLine;
  if (offlineBanner) offlineBanner.classList.toggle("hidden", online);
  if (checkBtn) {
    checkBtn.disabled = !online;
    checkBtn.title = online ? "" : "You are offline. Writing checks require an internet connection.";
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

