/* Gemma Studio v10.5.2 — Redesigned Account, Cloud Backup & LAN Copy Modal.
 * Plain-English 3-tab flow with built-in Google Auth Platform OAuth guide,
 * live LAN readiness check + one-click Enable LAN Sharing, peer auto-discovery,
 * non-destructive 6-digit codes with live countdown, and context-aware Tab 3.
 */
(() => {
  const GOOGLE_SCOPES = "openid email profile https://www.googleapis.com/auth/drive.appdata";

  const state = {
    tab: "vault",
    status: null,
    google: null,
    lan: null,
    peers: null,
    scanningPeers: false,
    busy: false,
    msg: "",
    msgType: "info",
    authUrl: "",
    showClientSetup: false,
    selected: new Set(["api_keys", "oauth_certs", "mesh_config", "ui_prefs", "setup_state"]),
    pairInfo: null,
    pairExpiresAt: 0,
    countdownTimer: null,
    pollTimer: null,
    conflict: null,
    pendingPassphrase: "",
  };

  function injectStyles() {
    if (document.getElementById("gsa-styles")) return;
    const s = document.createElement("style");
    s.id = "gsa-styles";
    s.textContent = `
      .gsa-backdrop { position:fixed; inset:0; background:rgba(3,9,18,.74); backdrop-filter:blur(6px); z-index:9990; display:flex; align-items:center; justify-content:center; padding:16px; }
      .gsa-backdrop.hidden { display:none !important; }
      .gsa-modal { width:min(700px,100%); max-height:92vh; overflow-y:auto; background:linear-gradient(160deg,#0f1d2e,#09121e); border:1px solid rgba(96,210,255,.35); border-radius:16px; color:#e9f4ff; box-shadow:0 24px 64px rgba(0,0,0,.6); font-family:inherit; }
      .gsa-head { display:flex; align-items:center; justify-content:space-between; padding:14px 18px; border-bottom:1px solid rgba(255,255,255,.08); }
      .gsa-head h3 { margin:0; font-size:16px; font-weight:700; }
      .gsa-close { background:transparent; border:1px solid rgba(255,255,255,.2); color:#e9f4ff; border-radius:8px; width:30px; height:30px; cursor:pointer; font-size:16px; }
      .gsa-tabs { display:flex; gap:6px; padding:12px 18px 0; flex-wrap:wrap; }
      .gsa-tab { background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); color:#b9d3ee; padding:7px 13px; border-radius:999px; font-size:12.5px; cursor:pointer; font-weight:600; }
      .gsa-tab.active { background:rgba(46,196,255,.2); border-color:#2ec4ff; color:#fff; }
      .gsa-body { padding:14px 18px 18px; }
      .gsa-card { background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.09); border-radius:12px; padding:13px 14px; margin-top:11px; }
      .gsa-banner { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; border-radius:10px; padding:10px 12px; font-size:12.5px; margin-bottom:10px; }
      .gsa-banner.ok { background:rgba(24,201,100,.14); border:1px solid rgba(24,201,100,.4); color:#b6f8d2; }
      .gsa-banner.warn { background:rgba(255,193,7,.14); border:1px solid rgba(255,193,7,.45); color:#ffe49a; }
      .gsa-row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
      @media (max-width:600px) { .gsa-row { grid-template-columns:1fr; } }
      .gsa-input { width:100%; box-sizing:border-box; background:#07101b; border:1px solid rgba(255,255,255,.18); color:#eef7ff; border-radius:8px; padding:8px 10px; font-size:13px; margin-top:4px; }
      .gsa-textarea { width:100%; box-sizing:border-box; min-height:76px; background:#07101b; border:1px solid rgba(255,255,255,.18); color:#eef7ff; border-radius:8px; padding:8px 10px; font-size:11.5px; font-family:monospace; margin-top:6px; }
      .gsa-btn { background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.22); color:#eef7ff; border-radius:8px; padding:8px 13px; font-size:12.5px; font-weight:600; cursor:pointer; }
      .gsa-btn:hover { background:rgba(255,255,255,.17); }
      .gsa-btn.primary { background:linear-gradient(135deg,#2ec4ff,#1f8fe5); border-color:#53d1ff; color:#041522; }
      .gsa-btn.google { background:#fff; border-color:#dadce0; color:#1f1f1f; font-weight:700; display:inline-flex; align-items:center; gap:8px; padding:9px 16px; }
      .gsa-btn.google:hover { background:#f1f5f9; }
      .gsa-btn.danger { background:rgba(240,68,56,.18); border-color:rgba(240,68,56,.5); color:#ffb4ae; }
      .gsa-btn.sm { padding:5px 10px; font-size:11.5px; }
      .gsa-btn:disabled { opacity:.55; cursor:not-allowed; }
      .gsa-muted { font-size:12px; color:#9db8d4; line-height:1.45; }
      .gsa-steps { margin:8px 0 0; padding-left:18px; font-size:12px; color:#d2e6f9; line-height:1.58; }
      .gsa-steps li { margin-bottom:4px; }
      .gsa-steps code { background:rgba(255,255,255,.1); padding:1px 5px; border-radius:4px; font-size:11.5px; }
      .gsa-msg { margin-top:11px; padding:9px 12px; border-radius:8px; font-size:12.5px; }
      .gsa-msg.ok { background:rgba(24,201,100,.15); border:1px solid rgba(24,201,100,.4); color:#b2f7cf; }
      .gsa-msg.err { background:rgba(240,68,56,.16); border:1px solid rgba(240,68,56,.48); color:#ffbcb6; }
      .gsa-msg.warn { background:rgba(255,193,7,.14); border:1px solid rgba(255,193,7,.45); color:#ffe49a; }
      .gsa-msg.info { background:rgba(46,196,255,.12); border:1px solid rgba(46,196,255,.35); color:#b8e9ff; }
      .gsa-code-box { font-size:30px; letter-spacing:8px; font-weight:800; text-align:center; padding:12px; border-radius:10px; background:#07101b; border:1px dashed #2ec4ff; margin-top:10px; color:#fff; }
      .gsa-cats { display:grid; grid-template-columns:1fr 1fr; gap:6px; margin-top:8px; }
      @media (max-width:520px) { .gsa-cats { grid-template-columns:1fr; } }
      .gsa-cat { display:flex; align-items:center; gap:7px; font-size:12.5px; color:#d7ebff; cursor:pointer; }
      .gsa-pill { display:inline-block; padding:2px 9px; border-radius:999px; font-size:11.5px; font-weight:600; }
      .gsa-pill.ok { background:rgba(24,201,100,.2); color:#a8f7c9; border:1px solid rgba(24,201,100,.4); }
      .gsa-pill.off { background:rgba(255,255,255,.1); color:#b8cce0; border:1px solid rgba(255,255,255,.16); }
      .gsa-peer-chip { display:inline-flex; align-items:center; gap:6px; background:rgba(46,196,255,.14); border:1px solid rgba(46,196,255,.4); color:#d8f2ff; border-radius:999px; padding:5px 11px; font-size:12px; cursor:pointer; margin:4px 6px 0 0; }
      .gsa-peer-chip:hover { background:rgba(46,196,255,.26); }
      .gsa-kv { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:7px 0; border-bottom:1px solid rgba(255,255,255,.06); font-size:13px; }
      .gsa-kv:last-child { border-bottom:none; }
      details.gsa-adv summary { cursor:pointer; font-size:12.5px; font-weight:600; color:#9db8d4; }
    `;
    document.head.appendChild(s);
  }

  function notifyToast(msg, kind = "info") {
    if (typeof window.GemmaToast === "function") {
      window.GemmaToast(msg, kind === "ok" ? "ok" : kind === "err" ? "err" : kind === "warn" ? "warn" : "info");
    }
  }
  function setMsg(text, type = "info") {
    state.msg = text;
    state.msgType = type;
  }

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function safeJson(resp) {
    const text = await resp.text();
    try { return JSON.parse(text); } catch { return { ok: false, error: text || `HTTP ${resp.status}` }; }
  }

  function snapshotLocalStorage() {
    const out = {};
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (!k || k.startsWith("gemma_tmp_") || k === "debug") continue;
        const v = localStorage.getItem(k);
        if (typeof v === "string" && v.length < 8192) out[k] = v;
      }
    } catch {}
    return out;
  }

  function applyLocalStorage(ls) {
    if (!ls || typeof ls !== "object") return 0;
    let count = 0;
    try {
      for (const [k, v] of Object.entries(ls)) {
        if (!k || typeof v !== "string") continue;
        localStorage.setItem(k, v);
        count++;
      }
    } catch {}
    return count;
  }

  function formatParitySummary(sum) {
    if (!sum || typeof sum !== "object") return "";
    const parts = [];
    if (sum.has_gemini_key) parts.push(`Gemini key ✓ (${sum.api_keys_count} key field(s))`);
    else if (sum.api_keys_count > 0) parts.push(`${sum.api_keys_count} API setting(s) ✓`);
    if (Array.isArray(sum.oauth_files) && sum.oauth_files.length) parts.push(`OAuth files (${sum.oauth_files.length}) ✓`);
    if (sum.mesh_nodes_count > 0) parts.push(`Mesh nodes (${sum.mesh_nodes_count} total) ✓`);
    if (sum.ui_prefs_count > 0 || sum.local_storage_keys > 0) parts.push(`UI prefs (${sum.local_storage_keys || sum.ui_prefs_count}) ✓`);
    if (sum.setup_synced) parts.push("Setup state ✓");
    return parts.join(" · ");
  }

  async function fetchStatus() {
    const [accRes, gRes, lanRes] = await Promise.all([
      fetch("/api/account/status").then((r) => r.json()).catch(() => ({})),
      fetch("/api/account/google/status").then((r) => r.json()).catch(() => ({})),
      fetch("/api/account/lan/status").then((r) => r.json()).catch(() => null),
    ]);
    state.status = accRes || {};
    state.google = gRes || {};
    state.lan = lanRes;
  }

  function stopCountdown() {
    if (state.countdownTimer) {
      clearInterval(state.countdownTimer);
      state.countdownTimer = null;
    }
  }

  function startCountdown() {
    stopCountdown();
    state.countdownTimer = setInterval(() => {
      const el = document.getElementById("gsaPairCountdown");
      if (!el || !state.pairExpiresAt) { stopCountdown(); return; }
      const left = Math.max(0, Math.floor((state.pairExpiresAt - Date.now()) / 1000));
      if (left <= 0) {
        el.textContent = "Expired — generate a new code";
        stopCountdown();
      } else {
        const m = Math.floor(left / 60);
        const s = String(left % 60).padStart(2, "0");
        el.textContent = `Expires in ${m}:${s}`;
      }
    }, 1000);
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsaBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsaBackdrop";
    bd.className = "gsa-backdrop hidden";
    bd.innerHTML = `
      <div class="gsa-modal" role="dialog" aria-modal="true" aria-label="Account & Device Sync">
        <div class="gsa-head">
          <h3>Account &amp; Device Sync</h3>
          <button type="button" class="gsa-close" id="gsaCloseBtn" aria-label="Close">×</button>
        </div>
        <div class="gsa-tabs">
          <button type="button" class="gsa-tab" data-tab="vault">1. Google Cloud Backup</button>
          <button type="button" class="gsa-tab" data-tab="clone">2. Copy Setup to Device</button>
          <button type="button" class="gsa-tab" data-tab="security">3. Status &amp; Reset</button>
        </div>
        <div class="gsa-body" id="gsaBody"></div>
      </div>
    `;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#gsaCloseBtn").addEventListener("click", closeModal);
    bd.querySelectorAll(".gsa-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.tab;
        state.msg = "";
        state.conflict = null;
        render();
      });
    });
    return bd;
  }

  function closeModal() {
    const bd = document.getElementById("gsaBackdrop");
    if (bd) bd.classList.add("hidden");
    stopCountdown();
    if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
  }

  function render() {
    const bd = ensureModal();
    bd.querySelectorAll(".gsa-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === state.tab));
    const body = bd.querySelector("#gsaBody");
    const st = state.status || {};
    const g = state.google || {};
    const lan = state.lan;
    const msgHtml = state.msg ? `<div class="gsa-msg ${state.msgType}">${esc(state.msg)}</div>` : "";
    const catLabels = [
      ["api_keys", "API Keys (Gemini, etc.)"],
      ["oauth_certs", "Saved OAuth Config"],
      ["mesh_config", "LAN Mesh Nodes"],
      ["ui_prefs", "Theme & Layout"],
      ["setup_state", "Setup Wizard Progress"],
    ];

    if (state.tab === "vault") {
      const needsCred = !g.has_client_config;
      const showSetup = state.showClientSetup || (needsCred && !g.signed_in);
      const catsHtml = catLabels.map(([k, lbl]) => `
        <label class="gsa-cat">
          <input type="checkbox" class="gsa-cat-cb" value="${k}" ${state.selected.has(k) ? "checked" : ""} />
          <span>${esc(lbl)}</span>
        </label>
      `).join("");

      body.innerHTML = `
        <div class="gsa-card" style="margin-top:0;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:14.5px;">Optional Cloud Backup (Google Drive)</strong>
              <div class="gsa-muted" style="margin-top:2px;">Saves an encrypted copy of your settings inside your own private Google Drive app folder.</div>
            </div>
            <span class="gsa-pill ${g.signed_in ? "ok" : "off"}">${g.signed_in ? esc(g.email || "Connected") : "Not connected"}</span>
          </div>

          ${g.signed_in ? `
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
              <button type="button" class="gsa-btn primary" id="gsaGoogleSyncBtn" ${state.busy ? "disabled" : ""}>Back Up Now</button>
              <button type="button" class="gsa-btn" id="gsaGooglePullBtn" ${state.busy ? "disabled" : ""}>Restore from Drive</button>
              <button type="button" class="gsa-btn danger" id="gsaGoogleOutBtn" ${state.busy ? "disabled" : ""}>Sign Out</button>
            </div>
          ` : `
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:12px;">
              <button type="button" class="gsa-btn google" id="gsaGoogleStartBtn" ${state.busy ? "disabled" : ""}>
                <svg width="16" height="16" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.27c0-.85-.08-1.68-.22-2.48H12v4.69h6.45a5.51 5.51 0 0 1-2.39 3.62v3h3.87c2.26-2.08 3.57-5.15 3.57-8.83z"/><path fill="#34A853" d="M12 24c3.24 0 5.95-1.07 7.93-2.9l-3.87-3c-1.07.72-2.44 1.15-4.06 1.15-3.13 0-5.78-2.11-6.73-4.95H1.28v3.11A12 12 0 0 0 12 24z"/><path fill="#FBBC05" d="M5.27 14.3a7.2 7.2 0 0 1 0-4.6V6.59H1.28a12 12 0 0 0 0 10.82l3.99-3.11z"/><path fill="#EA4335" d="M12 4.75c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.59l3.99 3.11c.95-2.84 3.6-4.95 6.73-4.95z"/></svg>
                Sign in with Google
              </button>
              <button type="button" class="gsa-btn sm" id="gsaToggleCredBtn">${showSetup ? "Hide Setup Guide" : (g.has_client_config ? "Replace credentials.json" : "How to get credentials.json")}</button>
            </div>
            ${state.authUrl ? `<div style="margin-top:8px;"><a class="gsa-btn primary sm" href="${esc(state.authUrl)}" target="_blank" rel="noopener" style="text-decoration:none;">Open Google Sign-In →</a></div>` : ""}
          `}
          <div class="gsa-stepper" aria-label="Google Sign-In Progress">
            <div class="gsa-step-pill ${g.has_client_config ? "done" : "active"}">${g.has_client_config ? "✓" : "1"} credentials.json</div>
            <div class="gsa-step-pill ${g.signed_in ? "done" : (g.has_client_config ? "active" : "")}">${g.signed_in ? "✓" : "2"} Sign In</div>
            <div class="gsa-step-pill ${g.signed_in ? "done" : ""}">${g.signed_in ? "✓" : "3"} Sync Ready</div>
          </div>
        </div>

        ${showSetup ? `
          <div class="gsa-card" style="border-color:rgba(46,196,255,.35);">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
              <strong>One-Time Setup: Get your Google <code>credentials.json</code></strong>
              <a class="gsa-btn sm" href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener" style="text-decoration:none;">Open Google Cloud →</a>
            </div>
            <ol class="gsa-steps">
              <li>Search <strong>Google Drive API</strong> in the top bar and click <strong>Enable</strong>.</li>
              <li>Under <strong>Google Auth Platform → Branding</strong>, enter an app name (e.g. <code>Gemma Studio</code>) and your Gmail, then save.</li>
              <li>Open <strong>Audience</strong> → pick <strong>External</strong> → under <strong>Test users</strong>, click <strong>+ Add users</strong> and add your Gmail.</li>
              <li>Open <strong>Data Access → Add or remove scopes</strong> and add these 4 scopes:
                <div style="margin-top:4px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                  <code>${GOOGLE_SCOPES}</code>
                  <button type="button" class="gsa-btn sm" id="gsaCopyScopesBtn">Copy Scopes</button>
                </div>
              </li>
              <li>Open <strong>Clients → + Create client</strong> → pick <strong>Desktop app</strong> (<em>not Web application</em>) → click <strong>Create</strong> → <strong>Download JSON</strong>.</li>
            </ol>
            <div class="gsa-dropzone" id="gsaCredDropZone">
              <div style="font-size:12.5px;font-weight:600;color:#e2e8f0;">Drag &amp; drop <code>credentials.json</code> here</div>
              <div style="font-size:11.5px;color:var(--muted,#94a3b8);margin-top:3px;">or choose a file, or paste the JSON directly below (works on Wayland/Bazzite without a file dialog)</div>
              <div style="margin-top:9px;display:flex;justify-content:center;align-items:center;gap:8px;flex-wrap:wrap;">
                <input type="file" id="gsaCredFile" accept=".json,application/json" style="font-size:12px;" />
              </div>
              <div id="gsaCredLiveStatus"></div>
            </div>
            <textarea class="gsa-textarea" id="gsaCredJson" placeholder='Paste downloaded credentials.json here (starts with {"installed":{...}}) — validates instantly'></textarea>
            <div style="margin-top:8px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <button type="button" class="gsa-btn primary sm" id="gsaSaveCredBtn">Save credentials.json</button>
              <span id="gsaCredReadyHint" style="font-size:11.5px;color:var(--muted,#94a3b8);"></span>
            </div>
          </div>
        ` : ""}

        <div class="gsa-card">
          <strong style="font-size:13px;">What gets backed up or copied</strong>
          <div class="gsa-cats">${catsHtml}</div>
        </div>

        ${msgHtml}

        <details class="gsa-card gsa-adv">
          <summary>Advanced: Offline Encrypted File Backup (no Google account needed)</summary>
          <div class="gsa-muted" style="margin-top:6px;">Encrypts your selected settings into a local file you can keep on a USB stick or synced folder.</div>
          <div class="gsa-row" style="margin-top:8px;">
            <label><span class="gsa-muted">Profile Label</span><input type="text" class="gsa-input" id="gsaLabelInput" value="${esc(st.account_label || "")}" placeholder="Home Setup" /></label>
            <label><span class="gsa-muted">Backup Passphrase (6+ chars)</span><input type="password" class="gsa-input" id="gsaPassInput" placeholder="At least 6 characters" /></label>
          </div>
          <label style="display:block;margin-top:8px;"><span class="gsa-muted">Optional Sync Folder</span><input type="text" class="gsa-input" id="gsaSyncDirInput" value="${esc(st.sync_folder || "")}" placeholder="~/Syncthing/gemma-vault" /></label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <button type="button" class="gsa-btn primary sm" id="gsaSaveVaultBtn" ${state.busy ? "disabled" : ""}>Save Encrypted Backup</button>
            <button type="button" class="gsa-btn sm" id="gsaPullVaultBtn" ${state.busy ? "disabled" : ""}>Restore Offline Backup</button>
            ${st.vault_exists ? `<a class="gsa-btn sm" href="/api/account/vault/download" download="profile_vault.gsvault" style="text-decoration:none;">Download .gsvault</a>` : ""}
          </div>
        </details>
      `;

      body.querySelectorAll(".gsa-cat-cb").forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) state.selected.add(cb.value);
          else state.selected.delete(cb.value);
        });
      });
      body.querySelector("#gsaToggleCredBtn")?.addEventListener("click", () => {
        state.showClientSetup = !showSetup;
        render();
      });
      body.querySelector("#gsaCopyScopesBtn")?.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(GOOGLE_SCOPES);
          setMsg("Copied all 4 Google scopes to clipboard!", "ok");
        } catch {
          setMsg("Select and copy the scopes line above.", "warn");
        }
        render();
      });
      const inspectCredText = (text, labelName = "pasted JSON", sizeBytes = 0) => {
        const dz = body.querySelector("#gsaCredDropZone");
        const stEl = body.querySelector("#gsaCredLiveStatus");
        const saveBtn = body.querySelector("#gsaSaveCredBtn");
        const hint = body.querySelector("#gsaCredReadyHint");
        const trimmed = (text || "").trim();
        if (!trimmed) {
          if (dz) dz.classList.remove("loaded-ok", "loaded-err");
          if (stEl) stEl.innerHTML = "";
          if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
          if (hint) hint.textContent = "";
          return false;
        }
        try {
          const parsed = JSON.parse(trimmed);
          if (parsed.web && !parsed.installed) {
            if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
            if (stEl) stEl.innerHTML = `<div class="gsa-file-status warn"><span>!</span><span><strong>Wrong client type:</strong> This is a <em>Web application</em> JSON. Create a <strong>Desktop app</strong> client instead.</span></div>`;
            if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
            if (hint) hint.textContent = "";
            notifyToast("Wrong JSON type — download a 'Desktop app' OAuth client.", "warn");
            return false;
          }
          if (!parsed.installed || !parsed.installed.client_id) {
            if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
            if (stEl) stEl.innerHTML = `<div class="gsa-file-status err"><span>✕</span><span>Missing <code>installed.client_id</code>. Make sure this is the full Google OAuth JSON.</span></div>`;
            if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
            return false;
          }
          const cid = String(parsed.installed.client_id);
          const masked = cid.length > 26 ? `${cid.slice(0, 12)}…${cid.slice(-22)}` : cid;
          const szTxt = sizeBytes ? ` · ${(sizeBytes / 1024).toFixed(1)} KB` : "";
          if (dz) { dz.classList.remove("loaded-err"); dz.classList.add("loaded-ok"); }
          if (stEl) stEl.innerHTML = `<div class="gsa-file-status ok"><span>✓</span><span><strong>${esc(labelName)} loaded${szTxt}</strong> · Desktop app · <code>${esc(masked)}</code></span></div>`;
          if (saveBtn) { saveBtn.classList.add("ready-pulse"); saveBtn.textContent = "Ready to Save →"; }
          if (hint) hint.textContent = "Validated locally — click Save to continue.";
          notifyToast(`Loaded ${labelName} (Desktop app OAuth)`, "ok");
          return true;
        } catch {
          if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
          if (stEl) stEl.innerHTML = `<div class="gsa-file-status err"><span>✕</span><span>Not valid JSON yet — paste the entire contents of <code>credentials.json</code>.</span></div>`;
          if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
          return false;
        }
      };

      const handleCredFile = async (f) => {
        if (!f) return;
        const text = await f.text();
        const ta = body.querySelector("#gsaCredJson");
        if (ta) ta.value = text;
        inspectCredText(text, f.name || "credentials.json", f.size || text.length);
      };

      const dzEl = body.querySelector("#gsaCredDropZone");
      if (dzEl) {
        ["dragenter", "dragover"].forEach((evName) => {
          dzEl.addEventListener(evName, (ev) => {
            ev.preventDefault(); ev.stopPropagation();
            dzEl.classList.add("dragover");
          });
        });
        ["dragleave", "drop"].forEach((evName) => {
          dzEl.addEventListener(evName, (ev) => {
            ev.preventDefault(); ev.stopPropagation();
            dzEl.classList.remove("dragover");
          });
        });
        dzEl.addEventListener("drop", (ev) => {
          const f = ev.dataTransfer?.files?.[0];
          if (f) handleCredFile(f);
        });
      }
      body.querySelector("#gsaCredFile")?.addEventListener("change", (ev) => {
        handleCredFile(ev.target.files?.[0]);
      });
      body.querySelector("#gsaCredJson")?.addEventListener("input", (ev) => {
        inspectCredText(ev.target.value, "pasted JSON", ev.target.value.length);
      });
      body.querySelector("#gsaSaveCredBtn")?.addEventListener("click", async () => {
        const txt = body.querySelector("#gsaCredJson")?.value.trim() || "";
        if (!txt) { setMsg("Paste or choose your downloaded credentials.json first.", "err"); render(); return; }
        try {
          const parsed = JSON.parse(txt);
          if (parsed.web && !parsed.installed) {
            setMsg("That file is a 'Web application' OAuth client. In Google Cloud → Clients → + Create client, pick 'Desktop app' and download that JSON instead.", "err");
            render();
            return;
          }
        } catch {
          setMsg("That text isn't valid JSON. Copy the entire downloaded credentials.json file.", "err");
          render();
          return;
        }
        const saveBtnEl = body.querySelector("#gsaSaveCredBtn");
        if (saveBtnEl) { saveBtnEl.disabled = true; saveBtnEl.classList.remove("ready-pulse"); saveBtnEl.textContent = "Saving…"; }
        const r = await fetch("/api/account/google/client-config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ credentials_json: txt }),
        });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          state.showClientSetup = false;
          setMsg("Saved Desktop OAuth credentials! Click Sign in with Google now.", "ok");
          await fetchStatus();
        } else {
          setMsg(res.error || "Could not save credentials.json.", "err");
        }
        render();
      });
      body.querySelector("#gsaGoogleStartBtn")?.addEventListener("click", async () => {
        state.busy = true; state.authUrl = ""; setMsg("Starting Google sign-in…"); render();
        try {
          const r = await fetch("/api/account/google/start", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ open_browser: true }),
          });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.authUrl = res.auth_url || "";
            if (state.authUrl) { try { window.open(state.authUrl, "_blank", "noopener"); } catch {} }
            setMsg("Finish signing in in your browser — or click Open Google Sign-In above if no tab opened.", "ok");
            if (state.pollTimer) clearInterval(state.pollTimer);
            state.pollTimer = setInterval(async () => {
              await fetchStatus();
              if (state.google?.signed_in || !state.google?.in_progress) {
                clearInterval(state.pollTimer); state.pollTimer = null; state.authUrl = "";
                if (state.google?.signed_in) setMsg(`Connected as ${state.google.email}!`, "ok");
                render();
              }
            }, 2000);
          } else {
            if (res.needs_client_config) state.showClientSetup = true;
            setMsg(res.error || `Could not start Google sign-in (HTTP ${r.status}).`, "err");
          }
        } catch (err) {
          setMsg(`Sign-in could not start: ${err.message || err}`, "err");
        } finally {
          state.busy = false;
          await fetchStatus().catch(() => {});
          render();
        }
      });
      body.querySelector("#gsaGoogleSyncBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Backing up to Google Drive…"); render();
        const r = await fetch("/api/account/google/sync", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected) }) });
        const res = await safeJson(r);
        state.busy = false;
        setMsg(r.ok && res.ok ? `Backed up to Google Drive (${res.cipher}).` : (res.error || "Drive backup failed."), r.ok && res.ok ? "ok" : "err");
        if (r.ok && res.ok) await fetchStatus();
        render();
      });
      body.querySelector("#gsaGooglePullBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Restoring from Google Drive…"); render();
        const r = await fetch("/api/account/google/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected) }) });
        const res = await safeJson(r);
        state.busy = false;
        if (r.ok && res.ok && res.local_storage) applyLocalStorage(res.local_storage);
        const _ps = r.ok && res.ok ? formatParitySummary(res.parity_summary) : "";
        setMsg(r.ok && res.ok ? (res.empty ? res.message : `Restored! ${_ps || `${res.applied_count} category(ies)`}`) : (res.error || "Drive restore failed."), r.ok && res.ok ? "ok" : "err");
        if (r.ok && res.ok) await fetchStatus();
        render();
      });
      body.querySelector("#gsaGoogleOutBtn")?.addEventListener("click", async () => {
        await fetch("/api/account/google/signout", { method: "POST" });
        await fetchStatus();
        setMsg("Signed out of Google on this device.", "ok");
        render();
      });
      body.querySelector("#gsaSaveVaultBtn")?.addEventListener("click", async () => {
        const account_label = body.querySelector("#gsaLabelInput").value.trim();
        const passphrase = body.querySelector("#gsaPassInput").value;
        const sync_folder = body.querySelector("#gsaSyncDirInput").value.trim();
        if (passphrase.length < 6) { setMsg("Enter a passphrase with at least 6 characters.", "err"); render(); return; }
        state.busy = true; setMsg("Saving encrypted local backup…"); render();
        try {
          const r = await fetch("/api/account/vault/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ account_label, passphrase, sync_folder, categories: Array.from(state.selected) }) });
          const res = await safeJson(r);
          setMsg(r.ok && res.ok ? `Saved local encrypted backup (${res.cipher}).` : (res.error || "Could not save backup."), r.ok && res.ok ? "ok" : "err");
          if (r.ok && res.ok) await fetchStatus();
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
      body.querySelector("#gsaPullVaultBtn")?.addEventListener("click", async () => {
        const passphrase = body.querySelector("#gsaPassInput")?.value || "";
        if (!passphrase) { setMsg("Enter your backup passphrase first.", "err"); render(); return; }
        state.busy = true; setMsg("Restoring local backup…"); render();
        try {
          const r = await fetch("/api/account/vault/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ passphrase, categories: Array.from(state.selected), force: true }) });
          const res = await safeJson(r);
          setMsg(r.ok && res.ok ? `Restored ${res.applied_count} category(ies).` : (res.error || "Could not unlock backup."), r.ok && res.ok ? "ok" : "err");
          if (r.ok && res.ok) await fetchStatus();
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
    } else if (state.tab === "clone") {
      const lanReady = !lan || lan.lan_ready !== false;
      const lanBanner = lanReady
        ? `<div class="gsa-banner ok"><span><strong>Ready for LAN connections</strong> · listening on <code>${esc(lan?.runtime_host || "0.0.0.0")}:${esc(lan?.port || 8420)}</code></span></div>`
        : `<div class="gsa-banner warn"><span><strong>Local-only mode:</strong> ${esc(lan.reason || "Other devices cannot connect yet.")}</span><button type="button" class="gsa-btn primary sm" id="gsaEnableLanBtn" ${state.busy ? "disabled" : ""}>Enable LAN Sharing</button></div>`;

      const peersHtml = state.peers === null
        ? ""
        : (state.peers.length === 0
          ? `<div class="gsa-muted" style="margin-top:6px;">No other Gemma Studio devices answered on your LAN yet. You can still type the address manually below.</div>`
          : `<div style="margin-top:6px;">${state.peers.map((p) => `<button type="button" class="gsa-peer-chip" data-url="${esc(p.host_url)}">${esc(p.name)} · <code>${esc(p.ip)}</code>${p.version ? ` (v${esc(p.version)})` : ""}</button>`).join("")}</div>`);

      body.innerHTML = `
        ${lanBanner}
        <div class="gsa-card" style="margin-top:0;">
          <strong>Share setup from any existing device (A, B, C, D… N)</strong>
          <div class="gsa-muted" style="margin-top:3px;">Generates a temporary 6-digit code. Each new device joins the same mesh additively—never overwriting existing peers—so you can pair as many computers as you have.</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <button type="button" class="gsa-btn primary" id="gsaGenQuickBtn" ${state.busy ? "disabled" : ""}>Generate 6-Digit Code</button>
            ${state.pairInfo ? `<button type="button" class="gsa-btn" id="gsaCopyUrlBtn">Copy Address</button>` : ""}
          </div>
          ${state.pairInfo ? `
            <div class="gsa-code-box">${esc(state.pairInfo.code)}</div>
            <div class="gsa-muted" style="text-align:center;margin-top:5px;">
              Address: <code>${esc(state.pairInfo.host_url)}</code> · <strong id="gsaPairCountdown">Expires in 10:00</strong>
            </div>
          ` : ""}
        </div>

        <div class="gsa-card">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <strong>Join a new device onto your cluster</strong>
            <button type="button" class="gsa-btn sm" id="gsaScanPeersBtn" ${state.scanningPeers ? "disabled" : ""}>${state.scanningPeers ? "Scanning LAN…" : "Find Nearby Devices"}</button>
          </div>
          ${peersHtml}
          <div class="gsa-row" style="margin-top:8px;">
            <label>
              <span class="gsa-muted">Other Device Address</span>
              <input type="text" class="gsa-input" id="gsaPeerUrl" placeholder="http://192.168.1.50:8420" />
            </label>
            <label>
              <span class="gsa-muted">6-Digit Code</span>
              <input type="text" class="gsa-input" id="gsaPeerCode" maxlength="6" placeholder="123456" />
            </label>
          </div>
          <button type="button" class="gsa-btn primary" id="gsaCloneBtn" style="margin-top:10px;" ${state.busy ? "disabled" : ""}>Copy Setup Here</button>
        </div>
        ${msgHtml}
      `;

      body.querySelector("#gsaEnableLanBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Updating service to allow LAN connections (0.0.0.0:8420)…"); render();
        try {
          const r = await fetch("/api/account/lan/enable", { method: "POST" });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.lan = res.readiness;
            setMsg("LAN sharing enabled! Service restarted on 0.0.0.0:8420.", "ok");
          } else {
            setMsg(res.detail || "Could not update service automatically.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; await fetchStatus().catch(() => {}); render(); }
      });

      body.querySelector("#gsaGenQuickBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Generating 6-digit code…"); render();
        try {
          const r = await fetch("/api/account/pair/create-quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected), local_storage: snapshotLocalStorage() }) });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.pairInfo = res;
            state.pairExpiresAt = Date.now() + (Number(res.expires_in_seconds || 600) * 1000);
            setMsg("Code ready! Enter the address & 6-digit code on the new device (works for B, C, D… N).", "ok");
          } else {
            setMsg(res.error || "Could not create pairing code.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); if (state.pairInfo) startCountdown(); }
      });

      body.querySelector("#gsaCopyUrlBtn")?.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(state.pairInfo.host_url);
          setMsg(`Copied ${state.pairInfo.host_url}`, "ok");
        } catch { setMsg("Copy the address shown below the code.", "warn"); }
        render();
      });

      body.querySelector("#gsaScanPeersBtn")?.addEventListener("click", async () => {
        state.scanningPeers = true; state.peers = null; render();
        try {
          const r = await fetch("/api/account/pair/discover");
          const res = await safeJson(r);
          state.peers = Array.isArray(res.peers) ? res.peers : [];
        } catch { state.peers = []; }
        finally { state.scanningPeers = false; render(); }
      });

      body.querySelectorAll(".gsa-peer-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          const inp = body.querySelector("#gsaPeerUrl");
          if (inp) inp.value = chip.dataset.url || "";
        });
      });

      body.querySelector("#gsaCloneBtn")?.addEventListener("click", async () => {
        const peer_url = body.querySelector("#gsaPeerUrl").value.trim();
        const code = body.querySelector("#gsaPeerCode").value.trim();
        if (!peer_url || !code) { setMsg("Enter both the other device's address and the 6-digit code.", "err"); render(); return; }
        state.busy = true; setMsg("Checking connection & copying setup over LAN…"); render();
        try {
          const r = await fetch("/api/account/pair/clone-from-peer", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ peer_url, code, passphrase: code, categories: Array.from(state.selected) }),
          });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            applyLocalStorage(res.local_storage);
            const summary = formatParitySummary(res.parity_summary);
            setMsg(`Full parity synced & mutually paired with ${res.source_device || peer_url}! ${summary ? "— " + summary : ""}`, "ok");
            await fetchStatus();
          } else {
            setMsg(res.error || "Could not copy setup from that device.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
    } else {
      const storageLabel = g.signed_in
        ? "Google Drive (hidden app folder)"
        : (st.vault_exists ? "Encrypted backup file on this computer" : "None yet (no backup saved)");
      const acctLabel = g.signed_in ? esc(g.email) : (st.account_label ? esc(st.account_label) : "Not connected");
      const lastBackup = st.last_synced_at ? new Date(st.last_synced_at).toLocaleString() : "Never";

      body.innerHTML = `
        <div class="gsa-card" style="margin-top:0;">
          <div class="gsa-kv"><span class="gsa-muted">Cloud Account</span><strong>${acctLabel}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Where Backups Are Stored</span><strong>${storageLabel}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Local Backup Lock</span><strong>${st.unlocked ? "Unlocked (RAM only)" : "Locked"}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Encryption</span><strong>${esc(st.cipher_backend || "aes-256-gcm")}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Last Backup</span><strong>${lastBackup}</strong></div>
        </div>

        <div class="gsa-card">
          <div class="gsa-muted">This does <strong>not</strong> delete your Google Drive backups or your chats. It only resets what is stored on this computer.</div>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:10px;font-size:12.5px;">
            <input type="checkbox" id="gsaWipeCb" />
            <span>Also delete saved local API keys &amp; OAuth files from this computer</span>
          </label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
            ${st.unlocked ? `<button type="button" class="gsa-btn" id="gsaLockBtn">Lock Backup Key</button>` : ""}
            ${g.signed_in ? `<button type="button" class="gsa-btn" id="gsaGoogleOutBtn3">Sign Out of Google</button>` : ""}
            <button type="button" class="gsa-btn danger" id="gsaUnlinkBtn">Reset Local Saved Credentials</button>
          </div>
        </div>
        ${msgHtml}
      `;
      body.querySelector("#gsaLockBtn")?.addEventListener("click", async () => {
        await fetch("/api/account/lock", { method: "POST" });
        await fetchStatus();
        setMsg("Backup key locked and cleared from memory.", "ok");
        render();
      });
      body.querySelector("#gsaGoogleOutBtn3")?.addEventListener("click", async () => {
        await fetch("/api/account/google/signout", { method: "POST" });
        await fetchStatus();
        setMsg("Signed out of Google on this computer.", "ok");
        render();
      });
      body.querySelector("#gsaUnlinkBtn")?.addEventListener("click", async () => {
        const wipe = !!body.querySelector("#gsaWipeCb")?.checked;
        await fetch("/api/account/google/signout", { method: "POST" }).catch(() => {});
        const r = await fetch("/api/account/unlink", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ wipe_local_secrets: wipe }),
        });
        const res = await safeJson(r);
        await fetchStatus();
        setMsg(wipe ? `Reset & removed ${(res.wiped_files || []).length} local credential file(s).` : "Local sync status reset. Your encrypted backups remain intact.", "ok");
        render();
      });
    }
  }

  window.openGemmaAccountSync = async (tab = "vault") => {
    state.tab = tab;
    state.msg = "";
    state.conflict = null;
    await fetchStatus().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  function mountTriggerButton() {
    if (document.getElementById("openAccountSyncBtn")) return;
    const anchor = document.querySelector("#openSetupWizardBtn") || document.querySelector("#modelSettingsBtn") || document.querySelector("#helpBtn");
    if (!anchor || !anchor.parentNode) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "openAccountSyncBtn";
    btn.className = "btn tiny-btn";
    btn.title = "Google Cloud Backup & Copy Setup Between Devices";
    btn.textContent = "Account & Sync";
    btn.addEventListener("click", () => window.openGemmaAccountSync("vault"));
    anchor.parentNode.insertBefore(btn, anchor);
  }

  setTimeout(mountTriggerButton, 900);
})();
