/* Gemma Studio v10.5.2 — Guided First-Run Setup Wizard (Steps 1–7)
 * Covers: 1-1..1-6 (centered scrollable modal, auto-launch on fresh install/?setup=1,
 * Help -> Re-run Setup Wizard, separated from Advanced Tuning, live status dots + Skip,
 * initial_setup.json persistence) and 2-1..2-9 (Hardware Check, Ollama install/start/remote,
 * Starter Model download, Cloud Gemini key sync, LAN Mesh & RPC binaries, Power/Desktop polish,
 * Summary & Finish).
 */
(() => {
  if (window.__GemmaSetupWizardLoaded) return;
  window.__GemmaSetupWizardLoaded = true;

  const STEP_META = [
    { id: "hardware", label: "Hardware", optional: false },
    { id: "ollama", label: "Ollama Engine", optional: false },
    { id: "model", label: "Starter Model", optional: true },
    { id: "gemini", label: "Cloud Gemini", optional: true },
    { id: "mesh", label: "LAN Mesh & RPC", optional: true },
    { id: "polish", label: "Power & Polish", optional: true },
    { id: "pwa", label: "Thin Client & PWA", optional: true },
    { id: "summary", label: "Finish", optional: false },
  ];

  const state = {
    stepIdx: 0,
    diag: null,
    skipped: new Set(),
    selectedModel: "gemma3:4b",
    ollamaBusy: false,
    modelBusy: false,
    ollamaLog: "",
    modelLog: "",
    geminiMsg: "",
    meshMsg: "",
    sleepChecked: false,
    systemdBusy: false,
    systemdMsg: "",
    retestBusy: false,
    retestMsg: "",
    pwaInfo: null,
    pwaLoading: false,
    pwaCopied: "",
  };

  function el(tag, attrs = {}, html = "") {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (k === "style" && typeof v === "object") Object.assign(node.style, v);
      else if (k === "class") node.className = v;
      else node.setAttribute(k, String(v));
    });
    if (html) node.innerHTML = html;
    return node;
  }

  function injectStyles() {
    if (document.getElementById("gsWizardStyles")) return;
    const style = document.createElement("style");
    style.id = "gsWizardStyles";
    style.textContent = `
      #gsWizardBackdrop {
        position: fixed; inset: 0; z-index: 9500;
        background: rgba(6, 12, 24, 0.78); backdrop-filter: blur(6px);
        display: flex; align-items: center; justify-content: center; padding: 14px;
      }
      #gsWizardBackdrop.hidden { display: none !important; }
      #gsWizardModal {
        width: min(760px, 96vw); max-height: min(90vh, 720px);
        background: #0f1b2e; color: #eef3fb;
        border: 1px solid rgba(120, 170, 255, 0.25); border-radius: 16px;
        box-shadow: 0 24px 64px rgba(0,0,0,0.55);
        display: flex; flex-direction: column; overflow: hidden; font-family: inherit;
      }
      .gsw-head {
        display: flex; align-items: center; justify-content: space-between;
        padding: 14px 18px; border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.02);
      }
      .gsw-steps {
        display: flex; gap: 6px; padding: 10px 16px; overflow-x: auto;
        border-bottom: 1px solid rgba(255,255,255,0.07); background: rgba(0,0,0,0.16);
      }
      .gsw-step-pill {
        display: flex; align-items: center; gap: 6px; padding: 5px 10px;
        border-radius: 999px; font-size: 11.5px; white-space: nowrap; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.12); background: rgba(255,255,255,0.03); color: #b7c6dd;
      }
      .gsw-step-pill.active {
        border-color: #4f8cff; background: rgba(79,140,255,0.18); color: #fff; font-weight: 600;
      }
      .gsw-dot { width: 8px; height: 8px; border-radius: 50%; background: #64748b; display: inline-block; }
      .gsw-dot.ready { background: #22c55e; }
      .gsw-dot.warn { background: #f59e0b; }
      .gsw-dot.skip { background: #64748b; }
      .gsw-body { padding: 18px 20px; overflow-y: auto; flex: 1; font-size: 13px; line-height: 1.48; }
      .gsw-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 10px; padding: 12px 14px; margin-top: 10px;
      }
      .gsw-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 10px; }
      .gsw-foot {
        display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
        padding: 12px 18px; border-top: 1px solid rgba(255,255,255,0.08); background: rgba(0,0,0,0.16);
      }
      .gsw-btn {
        padding: 7px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.18);
        background: rgba(255,255,255,0.06); color: #eef3fb; font-size: 12.5px; cursor: pointer; font-weight: 500;
      }
      .gsw-btn:hover { background: rgba(255,255,255,0.12); }
      .gsw-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gsw-btn.primary:hover { background: #1d4ed8; }
      .gsw-btn:disabled { opacity: 0.55; cursor: not-allowed; }
      .gsw-input {
        width: 100%; box-sizing: border-box; padding: 8px 10px; border-radius: 8px;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(0,0,0,0.28); color: #eef3fb; font-size: 12.5px;
      }
      .gsw-code {
        background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.1);
        border-radius: 8px; padding: 8px 10px; font-family: monospace; font-size: 12px;
        display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px;
      }
      .gsw-muted { color: #9db0cb; font-size: 12px; }
      .gsw-badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 10.5px; background: rgba(79,140,255,0.18); color: #bfdbfe; margin-right: 4px; }
    `;
    document.head.appendChild(style);
  }

  function stepStatus(id) {
    const d = state.diag;
    if (state.skipped.has(id)) return "skip";
    if (!d) return "warn";
    if (id === "hardware") return "ready";
    if (id === "ollama") return d.ollama?.running ? "ready" : "warn";
    if (id === "model") return (d.ollama?.model_count || 0) > 0 ? "ready" : "warn";
    if (id === "gemini") return d.has_gemini_key ? "ready" : "skip";
    if (id === "mesh") return (d.rpc_binaries?.rpc_server?.found && d.rpc_binaries?.llama_server?.found) ? "ready" : "skip";
    if (id === "polish") return "ready";
    return d.ollama?.running ? "ready" : "warn";
  }

  async function fetchDiag() {
    const r = await fetch("/api/setup/diagnostics");
    state.diag = await r.json();
    const rec = (state.diag.recommended_models || []).find((m) => m.recommended);
    if (rec && !state.selectedModel) state.selectedModel = rec.name;
    else if (rec && state.stepIdx === 0) state.selectedModel = rec.name;
    const savedSkipped = state.diag.setup_state?.skipped_steps || [];
    savedSkipped.forEach((s) => state.skipped.add(s));
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsWizardBackdrop");
    if (bd) return bd;
    bd = el("div", { id: "gsWizardBackdrop", class: "hidden" }, `
      <div id="gsWizardModal" role="dialog" aria-modal="true" aria-label="Gemma Studio Setup Wizard">
        <div class="gsw-head">
          <div>
            <strong style="font-size:15px;">Gemma Studio Setup Wizard</strong>
            <div class="gsw-muted" id="gswSubtitle">Step-by-step initial configuration</div>
          </div>
          <button type="button" class="gsw-btn" id="gswCloseBtn">Close</button>
        </div>
        <div class="gsw-steps" id="gswStepsBar"></div>
        <div class="gsw-body" id="gswBody"></div>
        <div class="gsw-foot">
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsw-btn" id="gswBackBtn">← Back</button>
            <button type="button" class="gsw-btn" id="gswSkipBtn">Skip for now</button>
          </div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsw-btn" id="gswRecheckBtn">↻ Re-check</button>
            <button type="button" class="gsw-btn primary" id="gswNextBtn">Next →</button>
          </div>
        </div>
      </div>
    `);
    document.body.appendChild(bd);

    bd.querySelector("#gswCloseBtn").addEventListener("click", () => { bd.classList.add("hidden"); updateOfflineStatusChip(!!state.diag?.ollama?.running); });
    bd.querySelector("#gswBackBtn").addEventListener("click", () => {
      if (state.stepIdx > 0) { state.stepIdx--; render(); }
    });
    bd.querySelector("#gswSkipBtn").addEventListener("click", () => {
      const meta = STEP_META[state.stepIdx];
      if (meta.optional) state.skipped.add(meta.id);
      if (state.stepIdx < STEP_META.length - 1) { state.stepIdx++; render(); }
    });
    bd.querySelector("#gswRecheckBtn").addEventListener("click", async () => {
      await fetchDiag();
      render();
    });
    bd.querySelector("#gswNextBtn").addEventListener("click", async () => {
      if (state.stepIdx < STEP_META.length - 1) {
        state.stepIdx++;
        render();
      } else {
        await completeWizard();
      }
    });
    return bd;
  }

  async function completeWizard() {
    try {
      await fetch("/api/setup/complete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          wizard_completed: true,
          skipped_steps: Array.from(state.skipped),
          selected_model: state.selectedModel,
        }),
      });
    } catch (_) {}
    const bd = document.getElementById("gsWizardBackdrop");
    if (bd) bd.classList.add("hidden");
    const banner = document.getElementById("firstRunBanner");
    if (banner) banner.classList.add("hidden");
    try { sessionStorage.setItem("gs_onboard_dismissed", "1"); } catch (_) {}
    updateOfflineStatusChip(!!state.diag?.ollama?.running);
  }

  function renderStepsBar(bd) {
    const bar = bd.querySelector("#gswStepsBar");
    bar.innerHTML = STEP_META.map((s, i) => {
      const st = stepStatus(s.id);
      return `<button type="button" class="gsw-step-pill ${i === state.stepIdx ? "active" : ""}" data-idx="${i}">
        <span class="gsw-dot ${st}"></span>${i + 1}. ${s.label}
      </button>`;
    }).join("");
    bar.querySelectorAll(".gsw-step-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.stepIdx = Number(btn.getAttribute("data-idx"));
        render();
      });
    });
  }

  function render() {
    const bd = ensureModal();
    renderStepsBar(bd);
    const meta = STEP_META[state.stepIdx];
    const body = bd.querySelector("#gswBody");
    const d = state.diag || {};
    const hw = d.hardware || {};
    const ol = d.ollama || {};
    const pwr = hw.power || {};

    bd.querySelector("#gswSubtitle").textContent = `Step ${state.stepIdx + 1} of ${STEP_META.length}: ${meta.label}${meta.optional ? " (Optional)" : " (Recommended)"} · v${d.version || "10.5.2"}`;
    bd.querySelector("#gswBackBtn").disabled = state.stepIdx === 0;
    bd.querySelector("#gswSkipBtn").style.display = meta.optional ? "inline-block" : "none";
    bd.querySelector("#gswNextBtn").textContent = state.stepIdx === STEP_META.length - 1 ? "Launch Gemma Studio" : "Next →";

    if (meta.id === "hardware") {
      const rec = (d.recommended_models || []).find((m) => m.recommended) || { label: "Gemma 3 4B", name: "gemma3:4b" };
      const pwrTxt = pwr.has_battery ? (pwr.on_ac ? `AC Connected (${pwr.percent ?? "?"}%)` : `On Battery (${pwr.percent ?? "?"}%)`) : "Desktop / AC Power";
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Welcome to Gemma Studio</h3>
        <p class="gsw-muted" style="margin:0;">We scanned your machine so you don't have to dig through Advanced Tuning or ZRAM settings to get started.</p>
        <div class="gsw-grid">
          <div class="gsw-card"><div class="gsw-muted">System / OS</div><strong>${hw.os || "Detecting…"}</strong></div>
          <div class="gsw-card"><div class="gsw-muted">CPU Cores / Arch</div><strong>${hw.cpu?.cores || "?"} cores (${hw.cpu?.arch || "?"})</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Memory (RAM)</div><strong>${hw.ram_gb || "?"} GB</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Free Disk</div><strong>${hw.free_disk_gb || "?"} GB</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Power State</div><strong>${pwrTxt}</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Recommended Model</div><strong>${rec.label}</strong></div>
        </div>
        <div class="gsw-card" style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;border-color:rgba(79,140,255,0.4);background:rgba(79,140,255,0.08);">
          <div><strong>Already set up on another computer?</strong><div class="gsw-muted">Sign in to your encrypted vault or enter a 6-digit code to autofill API keys, OAuth certs &amp; mesh info.</div></div>
          <button type="button" class="gsw-btn primary" id="gswOpenAccountSyncBtn">Sign In / Clone Settings →</button>
        </div>
      `;
      body.querySelector("#gswOpenAccountSyncBtn")?.addEventListener("click", () => {
        if (typeof window.openGemmaAccountSync === "function") window.openGemmaAccountSync("clone");
      });
    } else if (meta.id === "ollama") {
      const statusBadge = ol.running
        ? `<span class="gsw-dot ready"></span> <strong>Ollama is running</strong> at <code>${ol.url}</code> (${ol.model_count || 0} model(s) ready)`
        : ol.installed
          ? `<span class="gsw-dot warn"></span> <strong>Ollama is installed</strong> (${ol.binary_path}) but currently stopped.`
          : `<span class="gsw-dot warn"></span> <strong>Ollama is not installed yet.</strong>`;
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Local Engine — Ollama</h3>
        <div class="gsw-card">${statusBadge}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
          ${!ol.installed ? `<button type="button" class="gsw-btn primary" id="gswInstallOllamaBtn" ${state.ollamaBusy ? "disabled" : ""}>${state.ollamaBusy ? "Installing…" : "Install Ollama"}</button>` : ""}
          ${ol.installed && !ol.running ? `<button type="button" class="gsw-btn primary" id="gswStartOllamaBtn" ${state.ollamaBusy ? "disabled" : ""}>${state.ollamaBusy ? "Starting…" : "Start Ollama"}</button>` : ""}
        </div>
        ${!ol.installed ? `<div class="gsw-code"><span>${ol.install_command || "curl -fsSL https://ollama.com/install.sh | sh"}</span><button type="button" class="gsw-btn" id="gswCopyCmdBtn">Copy</button></div>` : ""}
        ${state.ollamaLog ? `<div class="gsw-card gsw-muted" style="white-space:pre-wrap;">${state.ollamaLog}</div>` : ""}
        <div class="gsw-card" style="margin-top:14px;">
          <div class="gsw-muted" style="margin-bottom:6px;">Optional: Use a remote Ollama server on your LAN instead of installing locally</div>
          <div style="display:flex;gap:8px;">
            <input class="gsw-input" id="gswOllamaUrlInput" value="${ol.url || "http://127.0.0.1:11434"}" placeholder="http://192.168.1.50:11434" />
            <button type="button" class="gsw-btn" id="gswSaveOllamaUrlBtn">Save & Test</button>
          </div>
        </div>
      `;
      body.querySelector("#gswCopyCmdBtn")?.addEventListener("click", () => {
        navigator.clipboard?.writeText(ol.install_command || "curl -fsSL https://ollama.com/install.sh | sh").catch(() => {});
        state.ollamaLog = "Copied command to clipboard. Run it in a terminal, then click Re-check.";
        render();
      });
      body.querySelector("#gswInstallOllamaBtn")?.addEventListener("click", async () => {
        state.ollamaBusy = true;
        state.ollamaLog = "Installing Ollama… (may prompt for terminal if sudo is required)";
        render();
        try {
          const res = await fetch("/api/setup/ollama/install", { method: "POST" }).then((r) => r.json());
          state.ollamaLog = res.ok ? "Ollama installed and running!" : (res.error || "Run the command manually in a terminal, then click Re-check.");
        } catch (err) {
          state.ollamaLog = String(err);
        } finally {
          state.ollamaBusy = false;
          await fetchDiag();
          render();
        }
      });
      body.querySelector("#gswStartOllamaBtn")?.addEventListener("click", async () => {
        state.ollamaBusy = true;
        state.ollamaLog = "Starting Ollama…";
        render();
        try {
          const res = await fetch("/api/setup/ollama/start", { method: "POST" }).then((r) => r.json());
          state.ollamaLog = res.ok ? "Ollama started and responding!" : (res.error || "Could not start Ollama.");
        } catch (err) {
          state.ollamaLog = String(err);
        } finally {
          state.ollamaBusy = false;
          await fetchDiag();
          render();
        }
      });
      body.querySelector("#gswSaveOllamaUrlBtn")?.addEventListener("click", async () => {
        const url = body.querySelector("#gswSaveOllamaUrlBtn") ? body.querySelector("#gswOllamaUrlInput").value.trim() : "";
        const res = await fetch("/api/setup/ollama/url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ollama_url: url }),
        }).then((r) => r.json());
        state.ollamaLog = res.ollama?.running ? `Connected to ${url}` : `Saved ${url} (not reachable yet — check server).`;
        await fetchDiag();
        render();
      });
    } else if (meta.id === "model") {
      const recs = d.recommended_models || [];
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Starter Local Gemma Model</h3>
        <p class="gsw-muted" style="margin:0;">Picked automatically for your ${hw.ram_gb || "?"} GB RAM system. You can download more models anytime later.</p>
        ${!ol.running ? `<div class="gsw-card" style="border-color:rgba(245,158,11,.45);">Ollama isn't running yet. Go back to <strong>Step 2 (Ollama Engine)</strong> to install or start it, or click <strong>Skip for now</strong>.</div>` : ""}
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
          ${recs.map((m) => `
            <label class="gsw-card" style="margin:0;display:flex;align-items:flex-start;gap:10px;cursor:pointer;${state.selectedModel === m.name ? "border-color:#4f8cff;" : ""}">
              <input type="radio" name="gswModelPick" value="${m.name}" ${state.selectedModel === m.name ? "checked" : ""} style="margin-top:3px;" />
              <div style="flex:1;">
                <div><strong>${m.label}</strong> ${m.recommended ? '<span class="gsw-badge">Recommended</span>' : ""} <span class="gsw-muted">~${m.size_gb} GB</span></div>
                <div class="gsw-muted">${m.note}</div>
                <div style="margin-top:4px;">${(m.tags || []).map((t) => `<span class="gsw-badge">${t}</span>`).join("")}</div>
              </div>
            </label>
          `).join("")}
        </div>
        <div style="margin-top:12px;display:flex;gap:8px;align-items:center;">
          <button type="button" class="gsw-btn primary" id="gswPullModelBtn" ${(!ol.running || state.modelBusy) ? "disabled" : ""}>${state.modelBusy ? "Downloading…" : `Download ${state.selectedModel}`}</button>
          <span class="gsw-muted">${(ol.model_count || 0) > 0 ? `Already installed: ${(ol.models || []).join(", ")}` : ""}</span>
        </div>
        ${state.modelLog ? `<div class="gsw-card gsw-muted">${state.modelLog}</div>` : ""}
      `;
      body.querySelectorAll('input[name="gswModelPick"]').forEach((r) => {
        r.addEventListener("change", () => { state.selectedModel = r.value; render(); });
      });
      body.querySelector("#gswPullModelBtn")?.addEventListener("click", async () => {
        state.modelBusy = true;
        state.modelLog = `Pulling ${state.selectedModel} via Ollama…`;
        render();
        try {
          const r = await fetch("/api/models/pull", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model: state.selectedModel }),
          });
          const res = await r.json().catch(() => ({}));
          state.modelLog = r.ok ? `Download started/completed for ${state.selectedModel}. Click Re-check in a moment to confirm.` : (res.error || res.detail || "Pull request returned an error.");
        } catch (err) {
          state.modelLog = String(err);
        } finally {
          state.modelBusy = false;
          await fetchDiag();
          render();
        }
      });
    } else if (meta.id === "gemini") {
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Cloud Gemini API Key (Optional)</h3>
        <p class="gsw-muted" style="margin:0;">Add a Google AI Studio key for Smart Verify, Vision fallback, and Cloud Gemini models. Skip this to stay 100% local.</p>
        <div class="gsw-card">
          <div style="margin-bottom:8px;"><span class="gsw-dot ${d.has_gemini_key ? "ready" : "skip"}"></span> ${d.has_gemini_key ? "<strong>Gemini API key is configured.</strong>" : "No Gemini key configured yet."}</div>
          <div style="display:flex;gap:8px;">
            <input type="password" class="gsw-input" id="gswGeminiKeyInput" placeholder="AIza..." />
            <button type="button" class="gsw-btn primary" id="gswSaveGeminiBtn">Test & Sync</button>
          </div>
          ${state.geminiMsg ? `<div class="gsw-muted" style="margin-top:8px;">${state.geminiMsg}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswSaveGeminiBtn")?.addEventListener("click", async () => {
        const key = body.querySelector("#gswGeminiKeyInput").value.trim();
        if (!key) { state.geminiMsg = "Paste a key first, or click Skip for now."; render(); return; }
        state.geminiMsg = "Saving & syncing live Gemini models…";
        render();
        try {
          await fetch("/api/advisor/config", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ gemini_api_key: key }),
          });
          const sync = await fetch("/api/gemini/models/refresh", { method: "POST" }).then((r) => r.json());
          state.geminiMsg = sync.ok ? `Key saved! Synced ${sync.count} live Gemini model(s).` : (sync.error || "Key saved, but model sync failed.");
        } catch (err) {
          state.geminiMsg = String(err);
        }
        await fetchDiag();
        render();
      });
    } else if (meta.id === "mesh") {
      const rpc = d.rpc_binaries || {};
      const ok = !!(rpc.rpc_server?.found && rpc.llama_server?.found);
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">LAN Mesh & RPC Pool Binaries (Optional)</h3>
        <p class="gsw-muted" style="margin:0;">Skip this on a single device. Enable it to pair with Linux, macOS, Windows, or Android/ARM64 devices nodes over your LAN.</p>
        <div class="gsw-card">
          <div><span class="gsw-dot ${ok ? "ready" : "skip"}"></span> <strong>${ok ? `Installed${rpc.installed_tag ? ` (${rpc.installed_tag})` : ""}` : "Not installed yet"}</strong> <span class="gsw-muted">(${rpc.platform || "detecting…"})</span></div>
          <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
            <button type="button" class="gsw-btn primary" id="gswInstallRpcBtn">${ok ? "Check / Update Binaries" : "Install RPC Binaries"}</button>
            <button type="button" class="gsw-btn" id="gswEnableMeshBtn">Enable LAN Node (:8790)</button>
            <button type="button" class="gsw-btn" id="gswOpenHubFromWizBtn">Open Devices &amp; Bench Hub →</button>
          </div>
          ${state.meshMsg ? `<div class="gsw-muted" style="margin-top:8px;">${state.meshMsg}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswInstallRpcBtn")?.addEventListener("click", async () => {
        state.meshMsg = "Checking/installing compatible llama.cpp binaries…";
        render();
        const res = await fetch("/api/mesh/binaries/install", { method: "POST" }).then((r) => r.json()).catch((e) => ({ ok: false, error: String(e) }));
        state.meshMsg = res.ok ? `Installed from ${res.tag} (${res.asset || ""}).` : (res.error || "Install failed.");
        await fetchDiag();
        render();
      });
      body.querySelector("#gswOpenHubFromWizBtn")?.addEventListener("click", () => { if (typeof window.openGemmaDevicesHub === "function") window.openGemmaDevicesHub(); });
      body.querySelector("#gswEnableMeshBtn")?.addEventListener("click", async () => {
        await fetch("/api/mesh/local-node", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled: true }),
        });
        state.meshMsg = "LAN Node enabled on port :8790.";
        render();
      });
    } else if (meta.id === "polish") {
      const warnBat = pwr.has_battery && !pwr.on_ac;
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Power & Desktop Polish (Optional)</h3>
        <div class="gsw-card">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
            <input type="checkbox" id="gswSleepToggle" ${state.sleepChecked ? "checked" : ""} />
            <strong>Prevent sleep during long AI / overnight runs</strong>
          </label>
          <div class="gsw-muted" style="margin-top:6px;">${warnBat ? "Heads-up: you're on battery power — plug in before overnight runs." : (d.overnight?.headline || "System power state looks good.")}</div>
        </div>
        <div class="gsw-card">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
            <input type="checkbox" id="gswSystemdToggle" ${d.systemd_service?.enabled ? "checked" : ""} ${(!d.systemd_service?.supported || state.systemdBusy) ? "disabled" : ""} />
            <strong>Auto-start background service (Linux <code>systemd --user</code>)</strong>
          </label>
          <div class="gsw-muted" style="margin-top:6px;">
            ${d.systemd_service?.supported
              ? (d.systemd_service?.enabled
                ? `Enabled: <code>${d.systemd_service.unit_name}</code>${d.systemd_service.active ? " (active)" : " (ready on next login)"}.`
                : "Generates <code>~/.config/systemd/user/gemma-studio.service</code> so background restarts stay effortless.")
              : "Available on Linux systems with systemd --user."}
          </div>
          ${state.systemdMsg ? `<div class="gsw-muted" style="margin-top:6px;">${state.systemdMsg}</div>` : ""}
        </div>
        <div class="gsw-card">
          <strong>Desktop Launchers</strong>
          <div class="gsw-muted" style="margin-top:4px;">Optional desktop shortcuts can be installed on Linux for one-click launch and local updates.</div>
        </div>
      `;
      body.querySelector("#gswSleepToggle")?.addEventListener("change", (e) => {
        state.sleepChecked = !!e.target.checked;
      });
      body.querySelector("#gswSystemdToggle")?.addEventListener("change", async (e) => {
        const enable = !!e.target.checked;
        state.systemdBusy = true;
        state.systemdMsg = enable ? "Generating & enabling gemma-studio.service…" : "Disabling gemma-studio.service…";
        render();
        try {
          const res = await fetch("/api/setup/systemd-service", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ enable }),
          }).then((r) => r.json());
          state.systemdMsg = res.ok ? (res.message || "Updated systemd service.") : (res.error || "Could not update systemd service.");
        } catch (err) {
          state.systemdMsg = String(err);
        } finally {
          state.systemdBusy = false;
          await fetchDiag().catch(() => {});
          render();
        }
      });
    } else {
      const checkedAt = d.retested_at ? new Date(d.retested_at).toLocaleTimeString() : "";
      body.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
          <h3 style="margin:0;">You're Ready to Launch</h3>
          <button type="button" class="gsw-btn" id="gswRetestAllBtn" ${state.retestBusy ? "disabled" : ""}>${state.retestBusy ? "Testing…" : "↻ Re-test All"}</button>
        </div>
        <p class="gsw-muted" style="margin:6px 0 0;">Re-check Ollama, models, Gemini key, RPC binaries, and systemd service in one click. You can re-open this wizard anytime from <strong>Help → Setup Wizard</strong>.</p>
        ${state.retestMsg ? `<div class="gsw-card gsw-muted">${state.retestMsg}</div>` : ""}
        <div class="gsw-card">
          ${STEP_META.slice(0, 7).map((s) => {
            const st = stepStatus(s.id);
            const label = st === "ready" ? "Ready" : st === "skip" ? "Skipped" : "Needs attention";
            return `<div style="display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06);">
              <span><span class="gsw-dot ${st}"></span> ${s.label}</span>
              <span class="gsw-muted">${label}</span>
            </div>`;
          }).join("")}
          <div style="display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06);">
            <span><span class="gsw-dot ${d.systemd_service?.enabled ? "ready" : "skip"}"></span> Background Service (systemd --user)</span>
            <span class="gsw-muted">${d.systemd_service?.enabled ? "Enabled" : (d.systemd_service?.supported ? "Off" : "N/A")}</span>
          </div>
          ${checkedAt ? `<div class="gsw-muted" style="margin-top:8px;font-size:11px;">Last verified at ${checkedAt}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswRetestAllBtn")?.addEventListener("click", async () => {
        state.retestBusy = true;
        state.retestMsg = "Re-testing Ollama, models, Gemini key, RPC binaries, and systemd status…";
        render();
        try {
          await fetchDiag();
          const nd = state.diag || {};
          const olOk = !!nd.ollama?.running;
          const mCount = nd.ollama?.model_count || 0;
          const rpcOk = !!(nd.rpc_binaries?.rpc_server?.found && nd.rpc_binaries?.llama_server?.found);
          state.retestMsg = `Re-test complete: Ollama ${olOk ? "online" : "offline"} · ${mCount} model(s) · Gemini key ${nd.has_gemini_key ? "set" : "not set"} · RPC binaries ${rpcOk ? "ready" : "optional/not installed"}.`;
          updateOfflineStatusChip(olOk);
        } catch (err) {
          state.retestMsg = `Re-test failed: ${err}`;
        } finally {
          state.retestBusy = false;
          render();
        }
      });
    }
  }


  // v10.5.2 (3-2): Slim non-blocking topbar status chip when Ollama is offline after skipping/closing wizard
  function updateOfflineStatusChip(ollamaRunning) {
    let chip = document.getElementById("gsOllamaOfflineChip");
    if (ollamaRunning) {
      if (chip) chip.remove();
      return;
    }
    if (!chip) {
      const bar = document.querySelector(".topbar-right") || document.querySelector("header");
      if (!bar) return;
      chip = el("button", {
        type: "button",
        id: "gsOllamaOfflineChip",
        class: "btn tiny-btn",
        title: "Ollama is offline — click to open Setup Wizard Step 2",
        style: {
          borderColor: "rgba(245, 158, 11, 0.65)",
          background: "rgba(245, 158, 11, 0.14)",
          color: "#fde68a",
          whiteSpace: "nowrap",
          flexShrink: "0",
        },
      }, "⚠ Ollama offline · Set up");
      chip.addEventListener("click", () => window.openGemmaSetupWizard(1));
      bar.prepend(chip);
    }
  }

  window.openGemmaSetupWizard = async (startStep = 0) => {
    state.stepIdx = startStep;
    await fetchDiag().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  // Add accessible "Setup Wizard" button in header/top area
  function mountTriggerButton() {
    if (document.getElementById("openSetupWizardBtn")) return;
    const anchor = document.querySelector("#modelSettingsBtn") || document.querySelector("#helpBtn") || document.querySelector("header .top-actions");
    if (!anchor || !anchor.parentNode) return;
    const btn = el("button", {
      type: "button",
      id: "openSetupWizardBtn",
      class: "btn tiny-btn",
      title: "Re-run Guided First-Run Setup Wizard",
    }, "Setup Wizard");
    btn.addEventListener("click", () => window.openGemmaSetupWizard(0));
    anchor.parentNode.insertBefore(btn, anchor);
  }

  // Auto-open on fresh install (wizard_completed === false) or explicit ?setup=1
  async function boot() {
    mountTriggerButton();
    const forceOpen = new URLSearchParams(window.location.search).get("setup") === "1";
    try {
      await fetchDiag();
      const done = !!state.diag?.setup_state?.wizard_completed;
      updateOfflineStatusChip(!!state.diag?.ollama?.running);
      if (forceOpen || !done) {
        state.stepIdx = 0;
        const bd = ensureModal();
        bd.classList.remove("hidden");
        render();
      }
    } catch (_) {}
  }

  setTimeout(boot, 800);
})();
