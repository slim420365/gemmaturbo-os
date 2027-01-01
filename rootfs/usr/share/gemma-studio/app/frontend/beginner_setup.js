/* Gemma Suite v10.5.2 — Simple/Pro Mode Toggle & Guided Beginner Setup Drawer */
(() => {
  const CSS = `
    body.gemma-simple-mode #closetDashboardPanel,
    body.gemma-simple-mode [data-pro-only="true"] { display: none !important; }
    #gsBeginnerBar {
      position: fixed; right: 14px; bottom: 14px; z-index: 9990;
      display: flex; gap: 6px; align-items: center; font-family: system-ui, sans-serif;
    }
    #gsBeginnerBar button {
      border: 1px solid rgba(148,163,184,.35); border-radius: 999px;
      padding: 6px 12px; font-size: 12px; font-weight: 600; cursor: pointer;
      background: #0f172a; color: #f8fafc; box-shadow: 0 2px 8px rgba(0,0,0,.28);
    }
    #gsBeginnerBar button.gs-active { background: #0f766e; border-color: #14b8a6; }
    #gsBeginnerDrawer {
      position: fixed; right: 14px; bottom: 54px; z-index: 9991;
      width: min(440px, calc(100vw - 28px)); max-height: 75vh; overflow-y: auto;
      background: #0f172a; color: #e2e8f0; border: 1px solid #334155;
      border-radius: 14px; padding: 14px; font-family: system-ui, sans-serif;
      font-size: 12.5px; box-shadow: 0 12px 32px rgba(0,0,0,.45); display: none;
    }
    #gsBeginnerDrawer h4 { margin: 8px 0 4px; color: #5eead4; font-size: 13px; }
    #gsBeginnerDrawer .gs-card {
      background: #1e293b; border: 1px solid #334155; border-radius: 9px;
      padding: 8px 10px; margin: 6px 0;
    }
    #gsBeginnerDrawer code {
      display: block; background: #020617; color: #cbd5e1; padding: 5px 7px;
      border-radius: 6px; font-size: 11px; margin-top: 4px; word-break: break-all;
    }
  `;
  const style = document.createElement("style");
  style.textContent = CSS;
  document.head.appendChild(style);

  function applyMode(mode) {
    window.GemmaSetUiMode = (m) => { applyMode(m); localStorage.setItem('gemma_ui_mode', m); fetch('/api/system/ui-mode', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: m }) }).catch(() => {}); };
    const isSimple = mode === "simple";
    document.body.classList.toggle("gemma-simple-mode", isSimple);
    try { localStorage.setItem("gemma_ui_mode", mode); } catch (_) {}
    const btn = document.getElementById("gsModeBtn");
    if (btn) {
      btn.textContent = isSimple ? "Mode: Simple" : "Mode: Pro";
      btn.classList.toggle("gs-active", isSimple);
    }
  }

  async function toggleMode() {
    const next = document.body.classList.contains("gemma-simple-mode") ? "pro" : "simple";
    applyMode(next);
    try {
      await fetch("/api/system/ui-mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: next }),
      });
    } catch (_) {}
  }

  async function loadDrawerData() {
    const body = document.getElementById("gsDrawerBody");
    if (!body) return;
    body.textContent = "Loading setup recommendations...";
    try {
      const [rec, cards, fw] = await Promise.all([
        fetch("/api/setup/recommend-model").then(r => r.json()),
        fetch("/api/setup/add-device-cards").then(r => r.json()),
        fetch("/api/setup/firewall-check").then(r => r.json()),
      ]);
      const cardHtml = (cards.cards || []).map(c =>
        `<div class="gs-card"><strong>${c.title}</strong> <span style="opacity:.75">(${c.badge})</span><div style="margin-top:3px;opacity:.9">${c.steps}</div><code>${c.command}</code></div>`
      ).join("");
      const fwCmds = (fw.fix_commands || []).map(cmd => `<code>${cmd}</code>`).join("") ||
        `<div style="color:#5eead4">Ports 8420 &amp; 8790 look clear (${fw.firewall}).</div>`;
      body.innerHTML = `
        <h4>Auto-Pick Best Model (${rec.ram_gb} GB RAM · ${rec.free_disk_gb} GB free)</h4>
        <div class="gs-card"><strong>${rec.fast_pick.label}:</strong> ${rec.fast_pick.model} (~${rec.fast_pick.approx_gb} GB)<div>${rec.fast_pick.why}</div><code>${rec.fast_pick.pull_cmd}</code></div>
        <div class="gs-card"><strong>${rec.smart_pick.label}:</strong> ${rec.smart_pick.model} (~${rec.smart_pick.approx_gb} GB)<div>${rec.smart_pick.why}</div><code>${rec.smart_pick.pull_cmd}</code></div>
        <h4>Add a Device</h4>
        ${cardHtml}
        <h4>Firewall &amp; Port Helper (${fw.os} · ${fw.firewall})</h4>
        <div class="gs-card">${fwCmds}</div>
      `;
    } catch (e) {
      body.textContent = "Could not load setup helper: " + e;
    }
  }

  function mount() {
    if (document.getElementById("gsBeginnerBar")) return;
    const bar = document.createElement("div");
    bar.id = "gsBeginnerBar";
    bar.innerHTML = `<button id="gsModeBtn" title="Switch Simple vs Pro UI">Mode: Pro</button><button id="gsQuickBtn">Quick Setup</button>`;
    document.body.appendChild(bar);

    const drawer = document.createElement("div");
    drawer.id = "gsBeginnerDrawer";
    drawer.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><strong>Gemma Suite v10.5.2 Quick Setup</strong><button id="gsCloseBtn" style="background:none;border:none;color:#94a3b8;font-size:16px;cursor:pointer">&times;</button></div><div id="gsDrawerBody"></div>`;
    document.body.appendChild(drawer);

    document.getElementById("gsModeBtn").onclick = toggleMode;
    document.getElementById("gsQuickBtn").onclick = () => {
      const open = drawer.style.display === "block";
      drawer.style.display = open ? "none" : "block";
      if (!open) loadDrawerData();
    };
    document.getElementById("gsCloseBtn").onclick = () => { drawer.style.display = "none"; };

    const saved = (() => { try { return localStorage.getItem("gemma_ui_mode"); } catch (_) { return null; } })();
    if (saved) applyMode(saved);
    fetch("/api/system/ui-mode").then(r => r.json()).then(d => { if (d && d.mode) applyMode(d.mode); }).catch(() => {});
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
