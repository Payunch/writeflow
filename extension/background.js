const API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "CHECK_TEXT") {
    chrome.storage.local.get(["writeflow_token", "writeflow_mode", "writeflow_lang"], async ({ writeflow_token, writeflow_mode, writeflow_lang }) => {
      if (!writeflow_token) {
        sendResponse({ error: "Not signed in" });
        return;
      }
      try {
        const res = await fetch(`${API_BASE}/check`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${writeflow_token}`,
          },
          body: JSON.stringify({
            text: msg.text,
            mode: writeflow_mode || msg.mode || "fluent",
            lang: writeflow_lang || msg.lang || "en-US",
            fast: msg.fast !== false,
          }),
        });
        const data = await res.json();
        sendResponse(res.ok ? { data } : { error: data.detail || "Check failed" });
      } catch (e) {
        sendResponse({ error: e.message });
      }
    });
    return true;
  }

  if (msg.type === "FEEDBACK") {
    chrome.storage.local.get(["writeflow_token"], async ({ writeflow_token }) => {
      if (!writeflow_token || !msg.log_id) return;
      fetch(`${API_BASE}/feedback`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${writeflow_token}`,
        },
        body: JSON.stringify({ log_id: msg.log_id, accepted: msg.accepted }),
      }).catch(() => {});
    });
  }
});

