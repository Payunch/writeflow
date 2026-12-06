(() => {
  let timer = null;
  let activeEl = null;
  let lastText = "";
  let pill = null;

  function ensurePill() {
    if (pill) return pill;
    pill = document.createElement("button");
    pill.type = "button";
    pill.style.cssText = [
      "position:fixed", "z-index:2147483647", "display:none",
      "padding:6px 12px", "border-radius:9999px", "border:none",
      "background:#10b981", "color:#020617", "font:600 12px system-ui,sans-serif",
      "box-shadow:0 4px 14px rgba(0,0,0,0.35)", "cursor:pointer"
    ].join(";");
    document.documentElement.appendChild(pill);
    return pill;
  }

  function getElText(el) {
    if (!el) return "";
    return el.isContentEditable ? (el.innerText || "") : (el.value || "");
  }

  function setElText(el, text) {
    if (!el) return;
    if (el.isContentEditable) {
      el.innerText = text;
    } else {
      el.value = text;
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function isEditable(el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === "TEXTAREA") return true;
    if (el.tagName === "INPUT" && /^(text|search|email|url)$/i.test(el.type || "text")) return true;
    return false;
  }

  document.addEventListener("input", (e) => {
    const el = e.target;
    if (!isEditable(el)) return;
    activeEl = el;
    const text = getElText(el).trim();
    if (text.length < 6 || text === lastText) {
      if (pill) pill.style.display = "none";
      return;
    }
    clearTimeout(timer);
    timer = setTimeout(() => {
      chrome.runtime.sendMessage({ type: "CHECK_TEXT", text, mode: "fluent" }, (resp) => {
        if (!resp || resp.error || !resp.data) return;
        const { corrected, log_id } = resp.data;
        if (!corrected || corrected.trim() === text) {
          if (pill) pill.style.display = "none";
          return;
        }
        const btn = ensurePill();
        const rect = el.getBoundingClientRect();
        btn.style.top = `${Math.max(8, rect.bottom - 34)}px`;
        btn.style.left = `${Math.min(window.innerWidth - 150, Math.max(8, rect.right - 135))}px`;
        btn.textContent = "✨ Fix with WriteFlow";
        btn.style.display = "block";
        btn.onclick = () => {
          lastText = corrected.trim();
          setElText(el, corrected);
          btn.style.display = "none";
          chrome.runtime.sendMessage({ type: "FEEDBACK", log_id, accepted: true });
        };
      });
    }, 600);
  }, true);
})();

