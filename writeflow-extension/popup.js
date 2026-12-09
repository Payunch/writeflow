const API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";

const authView = document.getElementById("auth-view");
const activeView = document.getElementById("active-view");
const errEl = document.getElementById("err");

function refresh() {
  chrome.storage.local.get(["writeflow_token", "writeflow_email", "writeflow_mode", "writeflow_lang"], ({ writeflow_token, writeflow_email, writeflow_mode, writeflow_lang }) => {
    if (writeflow_token) {
      authView.style.display = "none";
      activeView.style.display = "block";
      document.getElementById("user-label").textContent = `Signed in as ${writeflow_email || ""}`;
      document.getElementById("mode-select").value = writeflow_mode || "fluent";
      document.getElementById("lang-select").value = writeflow_lang || "en-US";
    } else {
      authView.style.display = "block";
      activeView.style.display = "none";
    }
  });
}

document.getElementById("mode-select").onchange = (e) => {
  chrome.storage.local.set({ writeflow_mode: e.target.value });
};

document.getElementById("lang-select").onchange = (e) => {
  chrome.storage.local.set({ writeflow_lang: e.target.value });
};

async function auth(endpoint, body) {
  errEl.textContent = "";
  const res = await fetch(`${API_BASE}${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    errEl.textContent = data.detail || "Authentication failed";
    return;
  }
  chrome.storage.local.set({ writeflow_token: data.access_token, writeflow_email: data.email }, refresh);
}

document.getElementById("login-btn").onclick = () => {
  auth("/auth/login", {
    email: document.getElementById("email").value.trim(),
    password: document.getElementById("password").value,
  });
};

document.getElementById("reg-btn").onclick = () => {
  if (!document.getElementById("consent").checked) {
    errEl.textContent = "Please accept the free-tier notice.";
    return;
  }
  auth("/auth/register", {
    email: document.getElementById("email").value.trim(),
    password: document.getElementById("password").value,
    data_improvement_consent: true,
  });
};

document.getElementById("logout-btn").onclick = () => {
  chrome.storage.local.remove(["writeflow_token", "writeflow_email"], refresh);
};

refresh();

