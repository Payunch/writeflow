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
  if (token) {
    authSection.classList.add("hidden");
    editorSection.classList.remove("hidden");
    userBar.classList.remove("hidden");
    userBar.classList.add("flex");
    userEmailEl.textContent = email || "";
  } else {
    authSection.classList.remove("hidden");
    editorSection.classList.add("hidden");
    userBar.classList.add("hidden");
  }
}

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

document.getElementById("check-btn").onclick = async () => {
  const text = document.getElementById("input-text").value.trim();
  const mode = document.getElementById("mode-select").value;
  if (!text) return;

  const btn = document.getElementById("check-btn");
  btn.disabled = true;
  btn.textContent = "Checking...";
  editorError.classList.add("hidden");

  try {
    const res = await fetch(apiUrl("/check"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("writeflow_token")}`,
      },
      body: JSON.stringify({ text, mode }),
    });
    if (res.status === 401) {
      localStorage.removeItem("writeflow_token");
      updateView();
      return;
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Could not check text");
    currentLogId = data.log_id;
    document.getElementById("output-text").textContent = data.corrected || "";
    document.getElementById("feedback-actions").classList.remove("hidden");

    const issuesBox = document.getElementById("issues-box");
    const issuesList = document.getElementById("issues-list");
    issuesList.innerHTML = "";
    if (data.issues && data.issues.length > 0) {
      issuesBox.classList.remove("hidden");
      data.issues.forEach((iss) => {
        const li = document.createElement("li");
        li.className = "p-2 rounded-lg bg-slate-950 border border-slate-800 text-slate-300";
        li.textContent = iss.message;
        if (iss.replacements && iss.replacements.length) {
          const replacement = document.createElement("strong");
          replacement.className = "text-emerald-400";
          replacement.textContent = ` → ${iss.replacements[0]}`;
          li.appendChild(replacement);
        }
        issuesList.appendChild(li);
      });
    } else {
      issuesBox.classList.add("hidden");
    }
  } catch (err) {
    editorError.textContent = err.message || "Could not check text";
    editorError.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = "Check & Fix";
  }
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
  setTimeout(() => (document.getElementById("accept-btn").textContent = "Accept & Copy"), 1500);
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

