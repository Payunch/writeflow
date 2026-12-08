import { Dialect, LocalLinter } from "./vendor/harper/index.js";
import { slimBinary } from "./vendor/harper/slimBinary.js";

const API_BASE = "https://writeflow.141.148.222.24.sslip.io/api/v1";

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

async function checkWithHarper(text, lang) {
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
      if (length > 0) {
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

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "CHECK_TEXT") {
    chrome.storage.local.get(
      ["writeflow_token", "writeflow_mode", "writeflow_lang"],
      async ({ writeflow_token, writeflow_mode, writeflow_lang }) => {
        const lang = writeflow_lang || msg.lang || "en-US";
        const fast = msg.fast !== false;

        if (fast) {
          try {
            const data = await checkWithHarper(msg.text, lang);
            sendResponse({ data });
            return;
          } catch (e) {
            console.warn("Harper local check fallback:", e);
          }
        }

        if (!writeflow_token) {
          sendResponse({ error: "Sign in via WriteFlow popup to use AI Rewrite." });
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
              lang,
              fast,
            }),
          });
          const data = await res.json();
          sendResponse(res.ok ? { data } : { error: data.detail || "Check failed" });
        } catch (e) {
          sendResponse({ error: e.message });
        }
      }
    );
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

  if (msg.type === "LEARN") {
    chrome.storage.local.get(["writeflow_token", "writeflow_mode"], async ({ writeflow_token, writeflow_mode }) => {
      if (!writeflow_token || !msg.original || !msg.corrected) return;
      fetch(`${API_BASE}/learn`, {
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
