import { Dialect, LocalLinter } from "./vendor/harper/index.js";
import { slimBinary } from "./vendor/harper/slimBinary.js";

const DEFAULT_API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";

let harperLinter = null;
let harperDialect = Dialect.American;

async function getHarper(lang) {
  const targetDialect = lang === "en-GB" ? Dialect.British : Dialect.American;
  if (!harperLinter) {
    harperLinter = new LocalLinter({ binary: slimBinary, dialect: targetDialect });
    await harperLinter.setup();
    harperDialect = targetDialect;
  } else if (harperDialect !== targetDialect) {
    await harperLinter.setDialect(targetDialect);
    harperDialect = targetDialect;
  }
  return harperLinter;
}

function mapHarperCategory(kind) {
  const k = (kind || "").toLowerCase();
  if (k.includes("spell")) return "Spelling";
  if (k.includes("style") || k.includes("word")) return "Style";
  if (k.includes("readability") || k.includes("concis")) return "Clarity";
  return "Correctness";
}

async function checkWithHarper(text, lang, ignoredWords = []) {
  const dict = new Set((ignoredWords || []).map((w) => String(w).trim().toLowerCase()));
  const linter = await getHarper(lang);
  const lints = await linter.lint(text, { language: "plaintext" });
  const issues = [];
  for (const lint of lints) {
    try {
      const span = lint.span();
      const offset = span.start;
      const length = Math.max(0, span.end - span.start);
      span.free();
      const rawSuggs = lint.suggestions();
      const replacements = [];
      for (const s of rawSuggs) {
        try {
          replacements.push(s.get_replacement_text());
        } finally {
          s.free();
        }
      }
      const slice = text.slice(offset, offset + length).trim().toLowerCase();
      if (length > 0 && !dict.has(slice)) {
        issues.push({
          offset,
          length,
          message: lint.message(),
          replacements: replacements.slice(0, 3),
          rule_id: "HARPER_LOCAL",
          category: mapHarperCategory(lint.lint_kind_pretty()),
        });
      }
    } finally {
      lint.free();
    }
  }
  issues.sort((a, b) => a.offset - b.offset);

  let updated = text;
  let lastStart = Infinity;
  for (const iss of [...issues].sort((a, b) => b.offset - a.offset)) {
    if (iss.replacements.length > 0) {
      const s = iss.offset;
      const e = s + iss.length;
      if (s >= 0 && e <= updated.length && e <= lastStart) {
        updated = updated.slice(0, s) + iss.replacements[0] + updated.slice(e);
        lastStart = s;
      }
    }
  }

  return {
    original: text,
    corrected: updated,
    issues,
    log_id: null,
    engine: "harper-local",
  };
}

async function tryLocalCoedit(text, mode) {
  try {
    const res = await fetch("http://127.0.0.1:8765/rewrite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, mode }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    if (data && data.corrected) {
      return {
        original: text,
        corrected: data.corrected,
        issues: [],
        log_id: null,
        engine: "coedit-local",
      };
    }
  } catch (_) {}
  return null;
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "CHECK_TEXT") {
    chrome.storage.local.get(
      ["writeflow_token", "writeflow_mode", "writeflow_lang", "writeflow_api_base", "writeflow_dict"],
      async ({ writeflow_token, writeflow_mode, writeflow_lang, writeflow_api_base, writeflow_dict }) => {
        const apiBase = writeflow_api_base || DEFAULT_API_BASE;
        const lang = writeflow_lang || msg.lang || "en-US";
        const mode = writeflow_mode || msg.mode || "fluent";
        const fast = msg.fast !== false;
        const dictWords = Array.isArray(writeflow_dict) ? writeflow_dict : [];

        if (fast) {
          try {
            const data = await checkWithHarper(msg.text, lang, dictWords);
            sendResponse({ data });
            return;
          } catch (e) {
            console.warn("Harper local check fallback:", e);
          }
        }

        if (!writeflow_token) {
          if (!fast) {
            const localCoedit = await tryLocalCoedit(msg.text, mode);
            if (localCoedit) {
              sendResponse({ data: localCoedit });
              return;
            }
          }
          sendResponse({ error: "Sign in via WriteFlow popup to use AI Rewrite." });
          return;
        }
        try {
          const res = await fetch(`${apiBase}/check`, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Authorization: `Bearer ${writeflow_token}`,
            },
            body: JSON.stringify({
              text: msg.text,
              mode,
              lang,
              fast,
            }),
          });
          const data = await res.json();
          if (res.ok && Array.isArray(data.issues) && dictWords.length) {
            const dict = new Set(dictWords.map((w) => String(w).toLowerCase()));
            data.issues = data.issues.filter((i) => !dict.has(msg.text.slice(i.offset, i.offset + i.length).toLowerCase()));
          }
          sendResponse(res.ok ? { data } : { error: data.detail || "Check failed" });
        } catch (e) {
          if (!fast) {
            const localCoedit = await tryLocalCoedit(msg.text, mode);
            if (localCoedit) {
              sendResponse({ data: localCoedit });
              return;
            }
          }
          sendResponse({ error: e.message });
        }
      }
    );
    return true;
  }

  if (msg.type === "ADD_DICT_WORD") {
    const clean = (msg.word || "").trim().toLowerCase();
    if (!clean) return;
    chrome.storage.local.get(["writeflow_dict", "writeflow_token", "writeflow_api_base"], ({ writeflow_dict, writeflow_token, writeflow_api_base }) => {
      const list = Array.isArray(writeflow_dict) ? writeflow_dict : [];
      if (!list.includes(clean)) {
        list.push(clean);
        chrome.storage.local.set({ writeflow_dict: list });
      }
      if (writeflow_token) {
        const apiBase = writeflow_api_base || DEFAULT_API_BASE;
        fetch(`${apiBase}/dictionary`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${writeflow_token}`,
          },
          body: JSON.stringify({ word: clean }),
        }).catch(() => {});
      }
    });
  }

  if (msg.type === "FEEDBACK") {
    chrome.storage.local.get(["writeflow_token", "writeflow_api_base"], async ({ writeflow_token, writeflow_api_base }) => {
      if (!writeflow_token || !msg.log_id) return;
      const apiBase = writeflow_api_base || DEFAULT_API_BASE;
      fetch(`${apiBase}/feedback`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${writeflow_token}`,
        },
        body: JSON.stringify({ log_id: msg.log_id, accepted: msg.accepted }),
      }).catch(() => {});
    });
  }

  if (msg.type === "LEARN") {
    chrome.storage.local.get(["writeflow_token", "writeflow_mode", "writeflow_api_base"], async ({ writeflow_token, writeflow_mode, writeflow_api_base }) => {
      if (!writeflow_token || !msg.original || !msg.corrected) return;
      const apiBase = writeflow_api_base || DEFAULT_API_BASE;
      fetch(`${apiBase}/learn`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${writeflow_token}`,
        },
        body: JSON.stringify({
          original: msg.original,
          corrected: msg.corrected,
          mode: writeflow_mode || "fluent",
        }),
      }).catch(() => {});
    });
  }
});
