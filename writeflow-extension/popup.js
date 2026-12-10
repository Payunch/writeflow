const DEFAULT_API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";

const authView = document.getElementById("auth-view");
const activeView = document.getElementById("active-view");
const backendSelect = document.getElementById("backend-select");
const errEl = document.getElementById("err");

function getApiBase(cb) {
  chrome.storage.local.get(["writeflow_api_base"], ({ writeflow_api_base }) => {
    cb(writeflow_api_base || DEFAULT_API_BASE);
  });
}

function refresh() {
  chrome.storage.local.get(
    ["writeflow_token", "writeflow_email", "writeflow_mode", "writeflow_lang", "writeflow_api_base", "writeflow_dict"],
    ({ writeflow_token, writeflow_email, writeflow_mode, writeflow_lang, writeflow_api_base, writeflow_dict }) => {
      backendSelect.value = writeflow_api_base || DEFAULT_API_BASE;
      const dictWords = Array.isArray(writeflow_dict) ? writeflow_dict : [];
      document.getElementById("dict-count").textContent = `Dictionary: ${dictWords.length} word${dictWords.length === 1 ? "" : "s"}`;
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
    }
  );
}

backendSelect.onchange = (e) => {
  chrome.storage.local.set({ writeflow_api_base: e.target.value }, () => {
    chrome.storage.local.remove(["writeflow_token", "writeflow_email"], refresh);
  });
};

document.getElementById("mode-select").onchange = (e) => {
  chrome.storage.local.set({ writeflow_mode: e.target.value });
};

document.getElementById("lang-select").onchange = (e) => {
  chrome.storage.local.set({ writeflow_lang: e.target.value });
};

document.getElementById("clear-dict-btn").onclick = () => {
  chrome.storage.local.set({ writeflow_dict: [] }, refresh);
};

async function auth(endpoint, body) {
  errEl.textContent = "";
  getApiBase(async (apiBase) => {
    try {
      const res = await fetch(`${apiBase}${endpoint}`, {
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
    } catch (err) {
      errEl.textContent = err.message || "Could not reach server";
    }
  });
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
