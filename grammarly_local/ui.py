"""
HTML/CSS/JS Template for Grammarly Local Sovereign Studio.
Features an exact Grammarly layout:
- Left: Live document editor with color-coded underlines
- Right: Real-time suggestion cards with 1-click replacements
- Overall Score circular ring indicator (0-100)
- Readability metrics & Tone detection badges
- 1-Click Fix All & Paraphrase Tabs (Formal, Concise, Confident, Casual)
"""

GRAMMARLY_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Grammarly Local — Sovereign AI Writing Assistant</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg-dark: #0b0f19;
      --bg-card: rgba(17, 24, 39, 0.85);
      --bg-card-hover: rgba(31, 41, 55, 0.9);
      --border-color: rgba(255, 255, 255, 0.08);
      --border-active: rgba(16, 185, 129, 0.4);
      --text-main: #f9fafb;
      --text-muted: #9ca3af;
      --correctness: #ef4444;
      --correctness-bg: rgba(239, 68, 68, 0.12);
      --clarity: #06b6d4;
      --clarity-bg: rgba(6, 182, 212, 0.12);
      --engagement: #a855f7;
      --engagement-bg: rgba(168, 85, 247, 0.12);
      --delivery: #10b981;
      --delivery-bg: rgba(16, 185, 129, 0.12);
      --accent: #10b981;
      --accent-glow: rgba(16, 185, 129, 0.3);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', sans-serif;
      background: var(--bg-dark);
      color: var(--text-main);
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      overflow-x: hidden;
      background-image: radial-gradient(circle at 15% 15%, rgba(16, 185, 129, 0.05), transparent 40%),
                        radial-gradient(circle at 85% 85%, rgba(6, 182, 212, 0.05), transparent 40%);
    }

    /* Header */
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 14px 28px;
      border-bottom: 1px solid var(--border-color);
      background: rgba(11, 15, 25, 0.8);
      backdrop-filter: blur(16px);
      position: sticky;
      top: 0;
      z-index: 50;
    }

    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none;
      color: inherit;
    }
    .brand-icon {
      width: 38px;
      height: 38px;
      border-radius: 10px;
      background: linear-gradient(135deg, #10b981, #06b6d4);
      display: flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 22px;
      color: #0b0f19;
      box-shadow: 0 0 15px var(--accent-glow);
    }
    .brand-title {
      font-size: 18px;
      font-weight: 700;
      letter-spacing: -0.3px;
    }
    .brand-tag {
      font-size: 11px;
      font-weight: 600;
      background: rgba(16, 185, 129, 0.15);
      color: #10b981;
      border: 1px solid rgba(16, 185, 129, 0.3);
      padding: 2px 8px;
      border-radius: 20px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }

    .header-actions {
      display: flex;
      align-items: center;
      gap: 14px;
    }

    .btn {
      padding: 8px 16px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
      border: none;
      outline: none;
      font-family: inherit;
    }
    .btn-primary {
      background: #10b981;
      color: #0b0f19;
      box-shadow: 0 4px 14px var(--accent-glow);
    }
    .btn-primary:hover {
      background: #059669;
      transform: translateY(-1px);
    }
    .btn-outline {
      background: transparent;
      color: var(--text-main);
      border: 1px solid var(--border-color);
    }
    .btn-outline:hover {
      background: rgba(255, 255, 255, 0.05);
      border-color: rgba(255, 255, 255, 0.2);
    }

    /* Main Container Split View */
    .app-body {
      display: flex;
      flex: 1;
      height: calc(100vh - 67px);
      overflow: hidden;
    }

    /* Left Editor Area */
    .editor-pane {
      flex: 1;
      display: flex;
      flex-direction: column;
      padding: 24px 32px;
      overflow-y: auto;
      border-right: 1px solid var(--border-color);
    }

    .toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
    }
    .doc-meta {
      display: flex;
      align-items: center;
      gap: 16px;
      font-size: 12px;
      color: var(--text-muted);
    }
    .doc-meta span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }

    .editor-wrapper {
      position: relative;
      flex: 1;
      display: flex;
      flex-direction: column;
    }

    textarea#editor {
      width: 100%;
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text-main);
      font-family: 'Inter', sans-serif;
      font-size: 17px;
      line-height: 1.8;
      resize: none;
      padding: 8px 0;
      white-space: pre-wrap;
      word-wrap: break-word;
    }
    textarea#editor::placeholder {
      color: rgba(156, 163, 175, 0.4);
    }

    /* Right Assistant Sidebar */
    .assistant-pane {
      width: 440px;
      display: flex;
      flex-direction: column;
      background: rgba(17, 24, 39, 0.6);
      backdrop-filter: blur(12px);
      overflow-y: auto;
      border-left: 1px solid var(--border-color);
    }

    /* Performance Score Card */
    .score-banner {
      padding: 20px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid var(--border-color);
      background: rgba(255, 255, 255, 0.02);
    }
    .score-dial {
      position: relative;
      width: 68px;
      height: 68px;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .score-dial svg {
      transform: rotate(-90deg);
      width: 68px;
      height: 68px;
    }
    .score-dial circle {
      fill: none;
      stroke-width: 6;
      stroke-linecap: round;
    }
    .score-bg {
      stroke: rgba(255, 255, 255, 0.08);
    }
    .score-fill {
      stroke: #10b981;
      stroke-dasharray: 175.9;
      stroke-dashoffset: 20;
      transition: stroke-dashoffset 0.6s ease, stroke 0.4s ease;
    }
    .score-text {
      position: absolute;
      font-size: 18px;
      font-weight: 800;
      color: var(--text-main);
    }
    .score-details h3 {
      font-size: 15px;
      font-weight: 700;
      margin-bottom: 4px;
    }
    .score-details p {
      font-size: 12px;
      color: var(--text-muted);
    }

    /* Category Filter Tabs */
    .category-tabs {
      display: flex;
      padding: 12px 18px;
      gap: 8px;
      border-bottom: 1px solid var(--border-color);
      overflow-x: auto;
    }
    .tab-pill {
      padding: 6px 12px;
      border-radius: 20px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 6px;
      border: 1px solid var(--border-color);
      background: transparent;
      color: var(--text-muted);
      transition: all 0.2s ease;
      white-space: nowrap;
    }
    .tab-pill:hover, .tab-pill.active {
      color: var(--text-main);
      background: rgba(255, 255, 255, 0.06);
      border-color: rgba(255, 255, 255, 0.2);
    }
    .tab-pill.active.correctness { border-color: var(--correctness); color: var(--correctness); background: var(--correctness-bg); }
    .tab-pill.active.clarity { border-color: var(--clarity); color: var(--clarity); background: var(--clarity-bg); }
    .tab-pill.active.delivery { border-color: var(--delivery); color: var(--delivery); background: var(--delivery-bg); }

    /* Rewrite Studio Section */
    .rewrite-section {
      padding: 16px 20px;
      border-bottom: 1px solid var(--border-color);
      background: rgba(16, 185, 129, 0.02);
    }
    .rewrite-title {
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      color: var(--text-muted);
      margin-bottom: 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .rewrite-modes {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 6px;
    }
    .mode-btn {
      padding: 6px 8px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--border-color);
      color: var(--text-muted);
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      text-align: center;
      transition: all 0.2s ease;
    }
    .mode-btn:hover {
      background: rgba(255, 255, 255, 0.08);
      color: var(--text-main);
      border-color: rgba(255, 255, 255, 0.2);
    }

    /* Cards Stream */
    .cards-container {
      flex: 1;
      padding: 16px 20px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .issue-card {
      background: var(--bg-card);
      border: 1px solid var(--border-color);
      border-radius: 12px;
      padding: 16px;
      transition: all 0.2s ease;
      position: relative;
    }
    .issue-card:hover {
      border-color: rgba(255, 255, 255, 0.18);
      transform: translateY(-1px);
    }
    .issue-card.correctness { border-left: 4px solid var(--correctness); }
    .issue-card.clarity { border-left: 4px solid var(--clarity); }
    .issue-card.engagement { border-left: 4px solid var(--engagement); }
    .issue-card.delivery { border-left: 4px solid var(--delivery); }

    .card-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
    }
    .badge {
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 6px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .badge.correctness { background: var(--correctness-bg); color: var(--correctness); }
    .badge.clarity { background: var(--clarity-bg); color: var(--clarity); }
    .badge.engagement { background: var(--engagement-bg); color: var(--engagement); }
    .badge.delivery { background: var(--delivery-bg); color: var(--delivery); }

    .card-content {
      font-size: 13px;
      line-height: 1.5;
      color: var(--text-muted);
      margin-bottom: 12px;
    }
    .diff-display {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
      font-size: 14px;
      font-family: 'JetBrains Mono', monospace;
    }
    .diff-orig {
      color: #ef4444;
      text-decoration: line-through;
      background: rgba(239, 68, 68, 0.1);
      padding: 2px 6px;
      border-radius: 4px;
    }
    .diff-arrow {
      color: var(--text-muted);
    }
    .diff-rep {
      color: #10b981;
      font-weight: 600;
      background: rgba(16, 185, 129, 0.1);
      padding: 2px 6px;
      border-radius: 4px;
    }

    .card-actions {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .accept-pill {
      background: #10b981;
      color: #0b0f19;
      font-weight: 700;
      font-size: 12px;
      padding: 6px 14px;
      border-radius: 6px;
      border: none;
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .accept-pill:hover {
      background: #059669;
      transform: translateY(-1px);
    }
    .dismiss-btn {
      background: transparent;
      color: var(--text-muted);
      border: 1px solid var(--border-color);
      font-size: 12px;
      padding: 5px 10px;
      border-radius: 6px;
      cursor: pointer;
    }
    .dismiss-btn:hover {
      color: var(--text-main);
      background: rgba(255, 255, 255, 0.05);
    }

    /* Tone & Readability Drawer */
    .analytics-footer {
      padding: 14px 20px;
      border-top: 1px solid var(--border-color);
      background: rgba(11, 15, 25, 0.5);
      display: flex;
      flex-direction: column;
      gap: 8px;
      font-size: 12px;
    }
    .tone-strip {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .tone-badge {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 8px;
      border-radius: 12px;
      font-size: 11px;
      font-weight: 600;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid var(--border-color);
    }

    /* Empty state */
    .empty-state {
      text-align: center;
      padding: 40px 20px;
      color: var(--text-muted);
    }
    .empty-state-icon {
      font-size: 40px;
      margin-bottom: 12px;
    }

    /* Pulse animation */
    @keyframes pulse-ring {
      0% { transform: scale(0.95); opacity: 0.8; }
      50% { transform: scale(1.05); opacity: 1; }
      100% { transform: scale(0.95); opacity: 0.8; }
    }
  </style>
</head>
<body>

  <!-- Top Navigation Bar -->
  <header>
    <a href="/grammarly" class="brand">
      <div class="brand-icon">G</div>
      <div>
        <div style="display: flex; align-items: center; gap: 8px;">
          <span class="brand-title">Grammarly Local</span>
          <span class="brand-tag">100% Offline & Sovereign</span>
        </div>
        <div style="font-size: 11px; color: var(--text-muted);">Air-Gapped Neural Writing Suite • Zero Cloud Leaks</div>
      </div>
    </a>

    <div class="header-actions">
      <a href="/" class="btn btn-outline" style="text-decoration: none;">
        <span>🖥️ Cyber-Deck Console</span>
      </a>
      <button class="btn btn-outline" onclick="copyCleanText()">
        <span>📋 Copy Clean Text</span>
      </button>
      <button class="btn btn-primary" onclick="fixAllSuggestions()">
        <span>✨ Fix All (<span id="total-issues-btn">0</span>)</span>
      </button>
    </div>
  </header>

  <!-- App Body Split Pane -->
  <div class="app-body">
    
    <!-- Left Document Editor -->
    <div class="editor-pane">
      <div class="toolbar">
        <div class="doc-meta">
          <span>📝 <strong id="word-count">0</strong> words</span>
          <span>⏱️ <strong id="read-time">0s</strong> read</span>
          <span>🎙️ <strong id="speak-time">0s</strong> speak</span>
          <span>📊 Grade: <strong id="grade-level">5th</strong></span>
        </div>
        <div style="font-size: 12px; color: #10b981; display: flex; align-items: center; gap: 6px;">
          <span style="width: 8px; height: 8px; border-radius: 50%; background: #10b981; box-shadow: 0 0 8px #10b981;"></span>
          LanguageTool 6.8 + Sovereign Rules Active
        </div>
      </div>

      <div class="editor-wrapper">
        <textarea id="editor" spellcheck="false" placeholder="Paste or type your draft here to experience real-time local Grammarly checking..."></textarea>
      </div>
    </div>

    <!-- Right Grammarly Assistant Sidebar -->
    <div class="assistant-pane">
      
      <!-- Performance Score Gauge -->
      <div class="score-banner">
        <div class="score-details">
          <h3>Overall Score</h3>
          <p id="score-label">Analyzed in real-time</p>
        </div>
        <div class="score-dial">
          <svg viewBox="0 0 68 68">
            <circle class="score-bg" cx="34" cy="34" r="28" />
            <circle class="score-fill" id="score-circle" cx="34" cy="34" r="28" />
          </svg>
          <div class="score-text" id="score-number">100</div>
        </div>
      </div>

      <!-- Quick Rewrite Studio -->
      <div class="rewrite-section">
        <div class="rewrite-title">
          <span>AI Rewrite Studio</span>
          <span style="font-size: 10px; color: #10b981;">Local Transform</span>
        </div>
        <div class="rewrite-modes">
          <button class="mode-btn" style="border-color: rgba(16, 185, 129, 0.4); background: rgba(16, 185, 129, 0.15); color: #10b981; font-weight: 700;" onclick="loadPremiumPhrasings()">🌟 Premium Phrasings</button>
          <button class="mode-btn" onclick="rewriteText('formal')">👔 Formal</button>
          <button class="mode-btn" onclick="rewriteText('concise')">⚡ Concise</button>
          <button class="mode-btn" onclick="rewriteText('confident')">🎯 Confident</button>
          <button class="mode-btn" onclick="rewriteText('casual')">☕ Casual</button>
        </div>
      </div>

      <!-- Category Filter Tabs -->
      <div class="category-tabs">
        <button class="tab-pill active" onclick="filterCategory('all', this)">All (<span id="cnt-all">0</span>)</button>
        <button class="tab-pill correctness" onclick="filterCategory('Correctness', this)">🔴 Correctness (<span id="cnt-corr">0</span>)</button>
        <button class="tab-pill clarity" onclick="filterCategory('Clarity', this)">🔵 Clarity (<span id="cnt-clar">0</span>)</button>
        <button class="tab-pill delivery" onclick="filterCategory('Delivery', this)">🟢 Delivery (<span id="cnt-deliv">0</span>)</button>
      </div>

      <!-- Suggestion Cards Stream -->
      <div class="cards-container" id="cards-stream">
        <div class="empty-state">
          <div class="empty-state-icon">🎉</div>
          <p><strong>Your writing is looking great!</strong></p>
          <p style="font-size: 12px; margin-top: 6px;">No grammar, spelling, or stylistic issues detected.</p>
        </div>
      </div>

      <!-- Tone & Readability Drawer -->
      <div class="analytics-footer">
        <div style="display: flex; justify-content: space-between; color: var(--text-muted);">
          <span>Readability Ease: <strong id="ease-score" style="color: var(--text-main);">100</strong>/100</span>
          <span>Formality: <strong id="formality-badge" style="color: var(--text-main);">Neutral</strong></span>
        </div>
        <div class="tone-strip" id="tone-badges">
          <div class="tone-badge">🎯 Confident</div>
          <div class="tone-badge">👔 Professional</div>
        </div>
      </div>

    </div>

  </div>

  <script>
    let currentIssues = [];
    let debounceTimer = null;
    let activeFilter = 'all';

    const defaultSample = "He have two apple and their is a error. In order to make a decision, I think that maybe we should go.";

    const editor = document.getElementById('editor');
    editor.value = defaultSample;

    editor.addEventListener('input', () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runAnalysis, 350);
    });

    async function runAnalysis() {
      const text = editor.value;
      if (!text.trim()) {
        resetToEmpty();
        return;
      }

      try {
        const res = await fetch('/api/grammarly/check', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        });
        const data = await res.json();
        renderAnalysis(data);
      } catch (err) {
        console.error("Analysis failed:", err);
      }
    }

    function renderAnalysis(data) {
      currentIssues = data.issues || [];
      
      // Update Performance Score
      const score = data.score || 100;
      document.getElementById('score-number').innerText = score;
      const circle = document.getElementById('score-circle');
      const circumference = 175.9;
      const offset = circumference - (score / 100) * circumference;
      circle.style.strokeDashoffset = offset;
      circle.style.stroke = score >= 85 ? '#10b981' : (score >= 65 ? '#f59e0b' : '#ef4444');

      document.getElementById('score-label').innerText = 
        score >= 90 ? "Excellent work" : (score >= 75 ? "Looking good" : "Needs revision");

      // Update Word / Time Counts
      const read = data.readability || {};
      document.getElementById('word-count').innerText = read.word_count || 0;
      document.getElementById('read-time').innerText = (read.reading_time_sec || 0) + 's';
      document.getElementById('speak-time').innerText = (read.speaking_time_sec || 0) + 's';
      document.getElementById('grade-level').innerText = read.readability_label ? read.readability_label.split('(')[0] : '5th';
      document.getElementById('ease-score').innerText = read.flesch_reading_ease || 100;

      // Update Tones
      const tone = data.tone || {};
      document.getElementById('formality-badge').innerText = tone.formality || 'Neutral';
      const toneContainer = document.getElementById('tone-badges');
      toneContainer.innerHTML = '';
      (tone.tones || []).forEach(t => {
        const badge = document.createElement('div');
        badge.className = 'tone-badge';
        badge.innerText = `${t.emoji} ${t.label}`;
        badge.style.borderColor = t.color;
        badge.style.color = t.color;
        toneContainer.appendChild(badge);
      });

      // Update Counts
      const counts = data.counts || {};
      document.getElementById('cnt-all').innerText = counts.total || 0;
      document.getElementById('cnt-corr').innerText = counts.correctness || 0;
      document.getElementById('cnt-clar').innerText = counts.clarity || 0;
      document.getElementById('cnt-deliv').innerText = counts.delivery || 0;
      document.getElementById('total-issues-btn').innerText = counts.total || 0;

      renderCards();
    }

    function renderCards() {
      const container = document.getElementById('cards-stream');
      container.innerHTML = '';

      const filtered = activeFilter === 'all' 
        ? currentIssues 
        : currentIssues.filter(i => i.category.toLowerCase() === activeFilter.toLowerCase());

      if (filtered.length === 0) {
        container.innerHTML = `
          <div class="empty-state">
            <div class="empty-state-icon">🎉</div>
            <p><strong>Your writing is looking great!</strong></p>
            <p style="font-size: 12px; margin-top: 6px;">No issues in this category.</p>
          </div>
        `;
        return;
      }

      filtered.forEach((issue, idx) => {
        const card = document.createElement('div');
        const catClass = issue.category.toLowerCase();
        card.className = `issue-card ${catClass}`;

        const rep = (issue.replacements && issue.replacements.length > 0) ? issue.replacements[0] : '';
        const repDisplay = rep ? `<span class="diff-rep">${escapeHtml(rep)}</span>` : '<span class="diff-rep" style="color: #9ca3af;">(remove)</span>';

        card.innerHTML = `
          <div class="card-header">
            <span class="badge ${catClass}">${issue.category} • ${issue.subcategory || 'Style'}</span>
            <span style="font-size: 11px; color: var(--text-muted); font-family: 'JetBrains Mono', monospace;">#${idx+1}</span>
          </div>
          <div class="diff-display">
            <span class="diff-orig">${escapeHtml(issue.original)}</span>
            <span class="diff-arrow">→</span>
            ${repDisplay}
          </div>
          <div class="card-content">${escapeHtml(issue.message)}</div>
          <div class="card-actions">
            ${rep !== undefined ? `<button class="accept-pill" onclick="acceptIssue('${issue.id}')">Accept '${escapeHtml(rep || 'remove')}'</button>` : ''}
            <button class="dismiss-btn" onclick="dismissIssue('${issue.id}')">Dismiss</button>
          </div>
        `;
        container.appendChild(card);
      });
    }

    function acceptIssue(issueId) {
      const issue = currentIssues.find(i => i.id === issueId);
      if (!issue) return;

      const text = editor.value;
      const start = issue.offset;
      const end = start + issue.length;
      const rep = (issue.replacements && issue.replacements.length > 0) ? issue.replacements[0] : '';

      editor.value = text.slice(0, start) + rep + text.slice(end);
      runAnalysis();
    }

    function dismissIssue(issueId) {
      currentIssues = currentIssues.filter(i => i.id !== issueId);
      document.getElementById('cnt-all').innerText = currentIssues.length;
      document.getElementById('total-issues-btn').innerText = currentIssues.length;
      renderCards();
    }

    async function fixAllSuggestions() {
      const text = editor.value;
      if (!text.trim()) return;

      try {
        const res = await fetch('/api/grammarly/fix-all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        });
        const data = await res.json();
        editor.value = data.fixed;
        runAnalysis();
      } catch (err) {
        console.error("Fix all failed:", err);
      }
    }

    async function rewriteText(mode) {
      const text = editor.value;
      if (!text.trim()) return;

      try {
        const res = await fetch('/api/grammarly/rewrite', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text, mode })
        });
        const data = await res.json();
        editor.value = data.rewritten;
        runAnalysis();
      } catch (err) {
        console.error("Rewrite failed:", err);
      }
    }

    async function loadPremiumPhrasings() {
      const text = editor.value;
      if (!text.trim()) return;

      const container = document.getElementById('cards-stream');
      container.innerHTML = `
        <div style="padding: 24px; text-align: center; color: #10b981;">
          <p style="font-weight: 600; margin-bottom: 6px;">✨ Synthesizing Grammarly Premium Phrasings...</p>
          <p style="font-size: 11px; color: var(--text-muted);">Context-aware fluency, tone, and vocabulary synthesis</p>
        </div>
      `;

      try {
        const res = await fetch('/api/grammarly/premium-phrasing', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text })
        });
        const data = await res.json();
        const phrasings = data.phrasings || [];
        
        container.innerHTML = '';
        if (phrasings.length === 0) {
          container.innerHTML = '<p style="padding: 20px; color: var(--text-muted); text-align: center;">No phrasing alternatives needed.</p>';
          return;
        }

        phrasings.forEach(p => {
          const card = document.createElement('div');
          card.className = 'issue-card';
          card.style.borderLeft = '3px solid #10b981';
          card.innerHTML = `
            <div class="card-header">
              <span class="card-pill delivery">${escapeHtml(p.title)}</span>
              <span style="font-size: 11px; background: rgba(56, 189, 248, 0.15); color: #38bdf8; padding: 2px 8px; border-radius: 12px; font-weight: 600;">${escapeHtml(p.badge)}</span>
            </div>
            <p style="font-size: 12px; color: var(--text-muted); margin-bottom: 8px;">${escapeHtml(p.description)}</p>
            <div style="background: rgba(0,0,0,0.3); padding: 12px; border-radius: 8px; font-size: 13px; line-height: 1.5; margin-bottom: 10px; border: 1px solid rgba(255,255,255,0.06); color: #f9fafb;">
              ${escapeHtml(p.text)}
            </div>
            <button class="rep-pill" style="width: 100%; text-align: center; justify-content: center; padding: 8px 12px; font-weight: 700;" onclick="applyFullRewrite(${JSON.stringify(p.text)})">
              ✨ Apply This Phrasing
            </button>
          `;
          container.appendChild(card);
        });
      } catch (err) {
        console.error("Premium phrasing failed:", err);
      }
    }

    function applyFullRewrite(newText) {
      editor.value = newText;
      runAnalysis();
    }


    function copyCleanText() {
      navigator.clipboard.writeText(editor.value).then(() => {
        alert("✨ Clean text copied to clipboard!");
      });
    }

    function filterCategory(cat, el) {
      activeFilter = cat;
      document.querySelectorAll('.tab-pill').forEach(b => b.classList.remove('active'));
      el.classList.add('active');
      renderCards();
    }

    function resetToEmpty() {
      currentIssues = [];
      document.getElementById('score-number').innerText = '100';
      document.getElementById('word-count').innerText = '0';
      document.getElementById('read-time').innerText = '0s';
      document.getElementById('speak-time').innerText = '0s';
      document.getElementById('total-issues-btn').innerText = '0';
      document.getElementById('cards-stream').innerHTML = `
        <div class="empty-state">
          <div class="empty-state-icon">✍️</div>
          <p><strong>Ready to write</strong></p>
          <p style="font-size: 12px; margin-top: 6px;">Type or paste anything to begin live grammar checking.</p>
        </div>
      `;
    }

    function escapeHtml(str) {
      if (!str) return '';
      return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    // Initial run
    runAnalysis();
  </script>
</body>
</html>
"""