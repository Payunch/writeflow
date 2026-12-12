(() => {
  let timer = null;
  let activeEl = null;
  let currentData = null;
  let host = null;
  let shadow = null;
  let badgeBtn = null;
  let panel = null;
  let overlay = null;
  let panelOpen = false;
  let undoHistory = [];
  let panelError = "";

  function safeSendMessage(msg, cb) {
    try {
      if (!chrome || !chrome.runtime || !chrome.runtime.id) return;
      chrome.runtime.sendMessage(msg, (resp) => {
        if (chrome.runtime.lastError) return;
        if (cb) cb(resp);
      });
    } catch (_) {}
  }

  function ensureUI() {
    if (host) return;
    host = document.createElement("div");
    host.id = "writeflow-ext-root";
    host.style.cssText = "position:fixed;z-index:2147483647;top:0;left:0;pointer-events:none;";
    shadow = host.attachShadow({ mode: "open" });
    shadow.innerHTML = `
      <style>
        * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
        .badge {
          position: fixed; pointer-events: auto; display: none;
          align-items: center; gap: 5px; padding: 4px 10px;
          border-radius: 9999px; border: 1px solid rgba(255,255,255,0.12);
          background: #0f172a; color: #f8fafc; font-size: 12px; font-weight: 700;
          box-shadow: 0 6px 18px rgba(0,0,0,0.45); cursor: pointer;
          transition: transform 0.18s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }
        .badge:hover { transform: scale(1.06); }
        .badge.has-issues { border-color: rgba(244,63,94,0.55); animation: wf-pulse 2.2s ease-in-out infinite; }
        @keyframes wf-pulse {
          0%, 100% { box-shadow: 0 6px 18px rgba(0,0,0,0.45), 0 0 0 0 rgba(244,63,94,0.35); }
          50% { box-shadow: 0 6px 18px rgba(0,0,0,0.45), 0 0 0 6px rgba(244,63,94,0); }
        }
        .badge .dot {
          width: 16px; height: 16px; border-radius: 9999px;
          display: inline-flex; align-items: center; justify-content: center;
          font-size: 10px; font-weight: 800; color: #020617; background: #10b981;
        }
        .badge.has-issues .dot { background: #f43f5e; color: #fff; }
        .panel {
          position: fixed; pointer-events: auto; display: none;
          width: 320px; max-height: 360px; overflow-y: auto;
          background: #0f172a; color: #f1f5f9; border: 1px solid #334155;
          border-radius: 14px; padding: 12px;
          box-shadow: 0 14px 36px rgba(0,0,0,0.55);
        }
        .head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
        .title { font-size: 12px; font-weight: 700; color: #10b981; }
        .actions { display: flex; gap: 6px; align-items: center; }
        .btn-fixall {
          display: inline-flex; align-items: center; gap: 5px;
          background: #10b981; color: #020617; border: 0; border-radius: 6px;
          padding: 4px 8px; font-size: 11px; font-weight: 700; cursor: pointer;
        }
        .wf-ai-mark {
          width: 15px; height: 15px; display: inline-flex;
          align-items: center; justify-content: center;
          border-radius: 5px; background: rgba(2,6,23,.18); font-size: 10px;
        }
        .btn-fixall.is-generating .wf-ai-mark { animation: wf-mark-spin .9s linear infinite; }
        @keyframes wf-mark-spin { to { transform: rotate(360deg); } }
        @media (prefers-reduced-motion: reduce) {
          .btn-fixall.is-generating .wf-ai-mark { animation: none; }
        }
        .btn-close {
          background: transparent; color: #94a3b8; border: 0; font-size: 15px; cursor: pointer;
        }
        .card {
          background: #020617; border: 1px solid #1e293b; border-radius: 10px;
          padding: 8px 10px; margin-bottom: 8px;
        }
        .cat {
          display: inline-block; font-size: 10px; font-weight: 700;
          padding: 1px 6px; border-radius: 9999px; margin-bottom: 4px;
          background: rgba(244,63,94,0.2); color: #fda4af;
        }
        .cat.Clarity { background: rgba(56,189,248,0.2); color: #7dd3fc; }
        .cat.Style { background: rgba(245,158,11,0.2); color: #fcd34d; }
        .cat.Delivery { background: rgba(168,85,247,0.2); color: #d8b4fe; }
        .cat.Learned { background: rgba(16,185,129,0.2); color: #6ee7b7; }
        .card-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
        .dict-btn {
          background: transparent; color: #94a3b8; border: 1px solid #334155;
          border-radius: 5px; padding: 1px 6px; font-size: 10px; cursor: pointer;
        }
        .dict-btn:hover { color: #f8fafc; border-color: #64748b; }
        .err-banner { font-size: 11px; color: #fda4af; background: rgba(244,63,94,0.14); border-radius: 6px; padding: 6px 8px; margin-bottom: 8px; }
        .msg { font-size: 11.5px; color: #cbd5e1; margin: 4px 0 6px; line-height: 1.4; }
        .rep-btn {
          background: rgba(16,185,129,0.18); color: #6ee7b7;
          border: 1px solid rgba(16,185,129,0.45); border-radius: 6px;
          padding: 3px 8px; font-size: 11px; font-weight: 600; cursor: pointer;
          margin-right: 4px; margin-bottom: 2px;
        }
        .rep-btn:hover { background: rgba(16,185,129,0.3); }
        .empty { font-size: 12px; color: #94a3b8; padding: 6px 0; }
        .overlay {
          position: fixed; pointer-events: none; display: none;
          overflow: hidden; white-space: pre-wrap; word-wrap: break-word;
          color: transparent; background: transparent;
        }
        .mk { color: transparent; border-radius: 2px; }
        .mk-Spelling, .mk-Correctness { border-bottom: 2px wavy #f43f5e; background: rgba(244,63,94,0.12); }
        .mk-Clarity { border-bottom: 2px wavy #38bdf8; background: rgba(56,189,248,0.12); }
        .mk-Style { border-bottom: 2px wavy #f59e0b; background: rgba(245,158,11,0.12); }
        .mk-Delivery { border-bottom: 2px wavy #a855f7; background: rgba(168,85,247,0.12); }
        .mk-Learned { border-bottom: 2px wavy #10b981; background: rgba(16,185,129,0.12); }
      </style>
      <div class="overlay"></div>
      <button class="badge" type="button"><span class="dot">W</span><span class="lbl">✓</span></button>
      <div class="panel"></div>
    `;
    document.documentElement.appendChild(host);
    overlay = shadow.querySelector(".overlay");
    badgeBtn = shadow.querySelector(".badge");
    panel = shadow.querySelector(".panel");

    badgeBtn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      panelOpen = !panelOpen;
      if (panelOpen) panelError = "";
      renderPanel();
    });
  }

  function getElText(el) {
    if (!el) return "";
    return el.isContentEditable ? (el.innerText || "") : (el.value || "");
  }

  function findTextRange(el, startOffset, endOffset) {
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let pos = 0;
    let startNode = null, startPos = 0, endNode = null, endPos = 0;
    let node;
    while ((node = walker.nextNode())) {
      const len = node.nodeValue.length;
      if (!startNode && pos + len >= startOffset) {
        startNode = node;
        startPos = Math.max(0, startOffset - pos);
      }
      if (pos + len >= endOffset) {
        endNode = node;
        endPos = Math.max(0, endOffset - pos);
        break;
      }
      pos += len;
    }
    if (!startNode || !endNode) return null;
    const range = document.createRange();
    range.setStart(startNode, startPos);
    range.setEnd(endNode, endPos);
    return range;
  }

  function setElText(el, text) {
    if (!el) return;
    if (el.isContentEditable) {
      el.focus();
      const sel = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(el);
      sel.removeAllRanges();
      sel.addRange(range);
      if (!document.execCommand("insertText", false, text)) {
        el.innerText = text;
        el.dispatchEvent(new Event("input", { bubbles: true }));
      }
    } else {
      el.value = text;
      el.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }

  function replaceElSpan(el, startOffset, length, replacement) {
    if (!el) return false;
    if (el.isContentEditable) {
      const range = findTextRange(el, startOffset, startOffset + length);
      if (!range) return false;
      el.focus();
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
      if (!document.execCommand("insertText", false, replacement)) {
        range.deleteContents();
        range.insertNode(document.createTextNode(replacement));
        el.dispatchEvent(new Event("input", { bubbles: true }));
      }
      return true;
    }
    const text = el.value || "";
    el.value = text.slice(0, startOffset) + replacement + text.slice(startOffset + length);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    return true;
  }

  function isEditable(el) {
    if (!el) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === "TEXTAREA") return true;
    if (el.tagName === "INPUT" && /^(text|search|email|url)$/i.test(el.type || "text")) return true;
    return false;
  }

  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function renderInlineUnderlines() {
    if (!overlay || !activeEl) {
      if (overlay) overlay.style.display = "none";
      return;
    }
    const issues = currentData?.issues || [];
    const rect = activeEl.getBoundingClientRect();
    if (!issues.length || rect.width === 0 || rect.height === 0) {
      overlay.style.display = "none";
      return;
    }

    if (activeEl.isContentEditable) {
      overlay.style.top = "0px";
      overlay.style.left = "0px";
      overlay.style.width = `${window.innerWidth}px`;
      overlay.style.height = `${window.innerHeight}px`;
      overlay.style.padding = "0";
      let html = "";
      for (const iss of issues) {
        if (!iss.length) continue;
        const range = findTextRange(activeEl, iss.offset, iss.offset + iss.length);
        if (!range) continue;
        const cat = iss.category || "Correctness";
        for (const r of range.getClientRects()) {
          if (r.width <= 0 || r.height <= 0) continue;
          html += `<span class="mk mk-${cat}" style="position:fixed;left:${r.left}px;top:${r.top}px;width:${r.width}px;height:${r.height}px;pointer-events:none;"></span>`;
        }
      }
      overlay.innerHTML = html;
      overlay.style.display = html ? "block" : "none";
      return;
    }

    if (activeEl.tagName !== "TEXTAREA") {
      overlay.style.display = "none";
      return;
    }
    const cs = window.getComputedStyle(activeEl);
    overlay.style.top = `${rect.top}px`;
    overlay.style.left = `${rect.left}px`;
    overlay.style.width = `${rect.width}px`;
    overlay.style.height = `${rect.height}px`;
    overlay.style.padding = cs.padding;
    overlay.style.font = cs.font;
    overlay.style.lineHeight = cs.lineHeight;
    overlay.style.letterSpacing = cs.letterSpacing;
    overlay.style.borderRadius = cs.borderRadius;

    const text = activeEl.value || "";
    const sorted = [...issues].filter((i) => i.length > 0).sort((a, b) => a.offset - b.offset);
    let html = "";
    let cursor = 0;
    for (const iss of sorted) {
      const start = Math.max(cursor, iss.offset);
      const end = Math.min(text.length, iss.offset + iss.length);
      if (start >= end) continue;
      html += escapeHtml(text.slice(cursor, start));
      html += `<span class="mk mk-${iss.category || "Correctness"}">${escapeHtml(text.slice(start, end))}</span>`;
      cursor = end;
    }
    html += escapeHtml(text.slice(cursor));
    overlay.innerHTML = html;
    overlay.scrollTop = activeEl.scrollTop;
    overlay.scrollLeft = activeEl.scrollLeft;
    overlay.style.display = "block";
  }

  function positionUI() {
    if (!activeEl || !badgeBtn) return;
    renderInlineUnderlines();
    const rect = activeEl.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) {
      badgeBtn.style.display = "none";
      panel.style.display = "none";
      return;
    }
    const top = Math.min(window.innerHeight - 36, Math.max(8, rect.bottom - 30));
    const left = Math.min(window.innerWidth - 78, Math.max(8, rect.right - 72));
    badgeBtn.style.top = `${top}px`;
    badgeBtn.style.left = `${left}px`;
    badgeBtn.style.display = "inline-flex";

    if (panelOpen) {
      const pTop = rect.top > 260 ? Math.max(8, rect.top - 260) : Math.min(window.innerHeight - 280, rect.bottom + 8);
      const pLeft = Math.min(window.innerWidth - 332, Math.max(8, rect.right - 320));
      panel.style.top = `${pTop}px`;
      panel.style.left = `${pLeft}px`;
      panel.style.display = "block";
    } else {
      panel.style.display = "none";
    }
  }

  function applyIssue(issue, rep) {
    if (!activeEl) return;
    const text = getElText(activeEl);
    const start = issue.offset;
    const end = start + issue.length;
    if (start < 0 || end > text.length) return;
    const origSlice = text.slice(start, end);
    undoHistory.push({ el: activeEl, text });
    if (undoHistory.length > 20) undoHistory.shift();
    if (!replaceElSpan(activeEl, start, issue.length, rep)) return;
    if (currentData?.log_id) {
      safeSendMessage({ type: "FEEDBACK", log_id: currentData.log_id, accepted: true });
    } else {
      safeSendMessage({ type: "LEARN", original: origSlice, corrected: rep });
    }
    panelOpen = false;
    scheduleCheck(activeEl);
  }

  function applyAll() {
    if (!activeEl || !currentData) return;
    const issues = currentData.issues || [];
    const origText = getElText(activeEl);
    let updated = origText;
    let lastStart = Infinity;
    const sorted = [...issues]
      .filter((i) => i.replacements && i.replacements.length)
      .sort((a, b) => b.offset - a.offset);
    if (sorted.length) {
      for (const iss of sorted) {
        const s = iss.offset;
        const e = s + iss.length;
        if (s >= 0 && e <= updated.length && e <= lastStart) {
          updated = updated.slice(0, s) + iss.replacements[0] + updated.slice(e);
          lastStart = s;
        }
      }
    } else if (currentData.corrected) {
      updated = currentData.corrected;
    }
    if (updated !== origText) {
      undoHistory.push({ el: activeEl, text: origText });
      if (undoHistory.length > 20) undoHistory.shift();
    }
    setElText(activeEl, updated);
    if (currentData.log_id) {
      safeSendMessage({ type: "FEEDBACK", log_id: currentData.log_id, accepted: true });
    } else if (updated !== origText) {
      safeSendMessage({ type: "LEARN", original: origText, corrected: updated });
    }
    scheduleCheck(activeEl);
  }

  function renderPanel() {
    if (!panel || !currentData) return;
    const issues = currentData.issues || [];
    const fixableCount = issues.filter((i) => i.replacements && i.replacements.length).length;

    panel.innerHTML = "";
    const head = document.createElement("div");
    head.className = "head";
    const title = document.createElement("span");
    title.className = "title";
    title.textContent = issues.length ? `WriteFlow • ${issues.length} suggestion${issues.length === 1 ? "" : "s"}` : "WriteFlow • Looking good";
    head.appendChild(title);

    const actions = document.createElement("div");
    actions.className = "actions";
    const aiBtn = document.createElement("button");
    aiBtn.className = "btn-fixall";
    aiBtn.style.background = "#38bdf8";
    aiBtn.type = "button";
    aiBtn.setAttribute("aria-label", "Rewrite text with WriteFlow AI");
    const aiMark = document.createElement("span");
    aiMark.className = "wf-ai-mark";
    aiMark.setAttribute("aria-hidden", "true");
    aiMark.textContent = "W";
    const aiLabel = document.createElement("span");
    aiLabel.textContent = "AI Rewrite";
    aiBtn.append(aiMark, aiLabel);
    aiBtn.onclick = () => {
      if (!activeEl) return;
      panelError = "";
      aiBtn.disabled = true;
      aiBtn.classList.add("is-generating");
      aiBtn.setAttribute("aria-busy", "true");
      aiLabel.textContent = "Rewriting...";
      const origText = getElText(activeEl);
      const text = origText.trim();
      safeSendMessage({ type: "CHECK_TEXT", text, fast: false }, (resp) => {
        aiBtn.disabled = false;
        aiBtn.classList.remove("is-generating");
        aiBtn.setAttribute("aria-busy", "false");
        aiLabel.textContent = "AI Rewrite";
        if (resp && resp.data && resp.data.corrected) {
          undoHistory.push({ el: activeEl, text: origText });
          if (undoHistory.length > 20) undoHistory.shift();
          setElText(activeEl, resp.data.corrected);
          if (resp.data.log_id) {
            safeSendMessage({ type: "FEEDBACK", log_id: resp.data.log_id, accepted: true });
          }
          panelOpen = false;
          scheduleCheck(activeEl);
        } else if (resp && resp.error) {
          panelError = resp.error;
          renderPanel();
        }
      });
    };
    actions.appendChild(aiBtn);
    const canUndo = undoHistory.some((u) => u.el === activeEl);
    if (canUndo) {
      const undoBtn = document.createElement("button");
      undoBtn.className = "btn-fixall";
      undoBtn.style.background = "#334155";
      undoBtn.style.color = "#f1f5f9";
      undoBtn.type = "button";
      undoBtn.textContent = "Undo";
      undoBtn.onclick = () => {
        for (let i = undoHistory.length - 1; i >= 0; i--) {
          if (undoHistory[i].el === activeEl) {
            const [item] = undoHistory.splice(i, 1);
            setElText(activeEl, item.text);
            scheduleCheck(activeEl);
            break;
          }
        }
      };
      actions.appendChild(undoBtn);
    }
    if (fixableCount > 0 || (currentData.corrected && currentData.corrected.trim() !== getElText(activeEl).trim())) {
      const fixAll = document.createElement("button");
      fixAll.className = "btn-fixall";
      fixAll.type = "button";
      fixAll.textContent = fixableCount > 0 ? `Fix All (${fixableCount})` : "Apply Fix";
      fixAll.onclick = applyAll;
      actions.appendChild(fixAll);
    }
    const closeBtn = document.createElement("button");
    closeBtn.className = "btn-close";
    closeBtn.type = "button";
    closeBtn.textContent = "×";
    closeBtn.onclick = () => {
      panelOpen = false;
      positionUI();
    };
    actions.appendChild(closeBtn);
    head.appendChild(actions);
    panel.appendChild(head);

    const topFix = issues.find((i) => i.replacements && i.replacements.length);
    if (topFix) {
      const pred = document.createElement("div");
      pred.style.cssText = "background:#1e293b;border:1px solid #334155;border-radius:6px;padding:6px 8px;margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#e2e8f0;";
      const origTxt = getElText(activeEl).slice(topFix.offset, topFix.offset + topFix.length);
      const lbl = document.createElement("span");
      lbl.textContent = `Predictor: "${origTxt}" -> "${topFix.replacements[0]}"`;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Apply";
      btn.style.cssText = "background:#10b981;color:#0f172a;border:none;border-radius:4px;padding:2px 8px;font-weight:600;cursor:pointer;margin-left:8px;";
      btn.onclick = () => applyIssue(topFix, topFix.replacements[0]);
      pred.appendChild(lbl);
      pred.appendChild(btn);
      panel.appendChild(pred);
    }

    if (panelError) {
      const errDiv = document.createElement("div");
      errDiv.className = "err-banner";
      errDiv.textContent = panelError;
      panel.appendChild(errDiv);
    }

    if (!issues.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "No grammar or spelling issues detected.";
      panel.appendChild(empty);
    } else {
      const fullText = getElText(activeEl);
      issues.forEach((iss) => {
        const card = document.createElement("div");
        card.className = "card";
        const cardHead = document.createElement("div");
        cardHead.className = "card-head";
        const cat = document.createElement("span");
        cat.className = `cat ${iss.category || "Correctness"}`;
        cat.textContent = iss.category || "Correctness";
        cardHead.appendChild(cat);

        const snippet = fullText.slice(iss.offset, iss.offset + iss.length).trim();
        if (snippet && /^[A-Za-z'-]{2,}$/.test(snippet)) {
          const dictBtn = document.createElement("button");
          dictBtn.type = "button";
          dictBtn.className = "dict-btn";
          dictBtn.textContent = "+ Dictionary";
          dictBtn.onclick = () => {
            safeSendMessage({ type: "ADD_DICT_WORD", word: snippet });
            currentData.issues = (currentData.issues || []).filter((item) => item !== iss);
            renderPanel();
          };
          cardHead.appendChild(dictBtn);
        }
        card.appendChild(cardHead);

        const msg = document.createElement("div");
        msg.className = "msg";
        msg.textContent = iss.message;
        card.appendChild(msg);

        (iss.replacements || []).forEach((rep) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "rep-btn";
          b.textContent = rep === "" ? "Remove" : rep;
          b.onclick = () => applyIssue(iss, rep);
          card.appendChild(b);
        });
        panel.appendChild(card);
      });
    }
    positionUI();
  }

  function scheduleCheck(el) {
    clearTimeout(timer);
    const text = getElText(el).trim();
    if (text.length < 6) {
      if (badgeBtn) badgeBtn.style.display = "none";
      if (panel) panel.style.display = "none";
      return;
    }
    timer = setTimeout(() => {
      safeSendMessage({ type: "CHECK_TEXT", text, mode: "fluent", fast: true }, (resp) => {
        if (!resp || resp.error || !resp.data) return;
        ensureUI();
        currentData = resp.data;
        const count = (currentData.issues || []).length;
        badgeBtn.classList.toggle("has-issues", count > 0);
        shadow.querySelector(".dot").textContent = count > 0 ? String(count) : "✓";
        shadow.querySelector(".lbl").textContent = count > 0 ? "Fix" : "OK";
        positionUI();
        if (panelOpen) renderPanel();
      });
    }, 650);
  }

  document.addEventListener("input", (e) => {
    const el = e.target;
    if (!isEditable(el)) return;
    activeEl = el;
    scheduleCheck(el);
  }, true);

  document.addEventListener("focusin", (e) => {
    if (isEditable(e.target)) {
      activeEl = e.target;
      panelOpen = false;
      if (getElText(activeEl).trim().length >= 6) scheduleCheck(activeEl);
    }
  }, true);

  window.addEventListener("scroll", positionUI, true);
  window.addEventListener("resize", positionUI);
})();
