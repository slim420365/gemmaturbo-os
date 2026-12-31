/* Gemma Suite v12.3.4 — Unified Devices, Mesh & Pairing Hub + Cohesive Settings + Working View/Quick Controls */
(function () {
  "use strict";
  if (window.__GemmaUnifiedHubV1124) return;
  window.__GemmaUnifiedHubV1124 = true;

  const notify = (msg, kind = "info") => {
    if (typeof window.GemmaToast === "function") return window.GemmaToast(msg, kind === "error" ? "err" : (kind === "success" ? "ok" : "info"), 3200);
    if (typeof window.showToast === "function") return window.showToast(msg, kind);
    if (typeof window.toast === "function") return window.toast(msg);
  };

  /* ── 1. Working View Mode (Standard -> Compact -> Focus) ────────────────── */
  const VIEW_MODES = ["standard", "compact", "focus"];
  const VIEW_LABELS = { standard: "Standard", compact: "Compact", focus: "Focus" };

  function getViewMode() {
    const saved = (localStorage.getItem("gemma_view_mode_v1124") || "standard").toLowerCase();
    return VIEW_MODES.includes(saved) ? saved : "standard";
  }

  function applyViewMode(mode, announce = false) {
    const m = VIEW_MODES.includes(mode) ? mode : "standard";
    localStorage.setItem("gemma_view_mode_v1124", m);
    document.documentElement.setAttribute("data-view-mode", m);
    document.body.classList.remove("gs-view-standard", "gs-view-compact", "gs-view-focus");
    document.body.classList.add("gs-view-" + m);
    const sub = document.getElementById("gsMenuModeSub");
    if (sub) sub.textContent = VIEW_LABELS[m] + " → next";
    const setBadge = document.getElementById("gsSettingsViewBadge");
    if (setBadge) setBadge.textContent = VIEW_LABELS[m];
    if (announce) notify("View Mode: " + VIEW_LABELS[m], "success");
  }

  function cycleViewMode() {
    const cur = getViewMode();
    const next = VIEW_MODES[(VIEW_MODES.indexOf(cur) + 1) % VIEW_MODES.length];
    applyViewMode(next, true);
  }
  window.GemmaCycleViewMode = cycleViewMode;

  /* ── 2. Working Toggle Quick Controls Bar (real #quickTuneBtn) ──────────── */
  function toggleQuickControlsBar() {
    const tuneBtn = document.getElementById("quickTuneBtn");
    if (tuneBtn) {
      tuneBtn.click();
      const isActive = tuneBtn.classList.contains("active");
      notify(isActive ? "Quick Controls bar shown" : "Quick Controls bar hidden", "info");
      return;
    }
    const bar = document.getElementById("quickTuneBtn");
    if (bar) {
      bar.classList.toggle("hidden");
      notify(bar.classList.contains("hidden") ? "Quick Controls bar hidden" : "Quick Controls bar shown", "info");
    }
  }
  window.GemmaToggleQuickControls = toggleQuickControlsBar;

  /* ── 3. ONE Unified "Devices, Mesh & Pairing Hub" Modal ─────────────────── */
  function ensureUnifiedHubModal() {
    let ov = document.getElementById("gsUnifiedHubBackdrop");
    if (ov) return ov;
    ov = document.createElement("div");
    ov.id = "gsUnifiedHubBackdrop";
    ov.className = "gs-uhub-backdrop hidden";
    ov.innerHTML = `
      <div class="gs-uhub-modal" role="dialog" aria-label="Devices, Mesh & Pairing Hub">
        <div class="gs-uhub-header">
          <div>
            <h2>Devices, Mesh &amp; Pairing Hub</h2>
            <p class="gs-uhub-sub" id="gsUhubSub">Gemma Suite v12.3.4 · QR Pairing, LAN/USB Mesh, Fit Predictor, USB Kit &amp; Connection Doctor</p>
          </div>
          <button type="button" class="gs-uhub-close" id="gsUhubCloseBtn">✕ Close</button>
        </div>
        <div class="gs-uhub-tabs" role="tablist">
          <button type="button" class="gs-uhub-tab active" data-uhub-tab="pair">1. QR Pairing &amp; Devices</button>
          <button type="button" class="gs-uhub-tab" data-uhub-tab="mesh">2. Mesh, Fit &amp; Power</button>
          <button type="button" class="gs-uhub-tab" data-uhub-tab="usb">3. USB Kit &amp; Gemma Bench</button>
        </div>
        <div class="gs-uhub-body">
          <!-- TAB 1: QR PAIRING & DEVICES -->
          <section class="gs-uhub-pane active" data-uhub-pane="pair">
            <div class="gs-uhub-grid-2">
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>LAN QR (Home Wi-Fi / Android / iPhone)</strong><button type="button" class="gs-uhub-btn-sm" id="uhCopyLanBtn">Copy URL</button></div>
                <div class="gs-uhub-qr" id="uhQrLan">Loading QR…</div>
                <div class="gs-uhub-mono" id="uhLanUrl">—</div>
              </div>
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Tailscale / Remote QR</strong><button type="button" class="gs-uhub-btn-sm" id="uhCopyTsBtn">Copy URL</button></div>
                <div class="gs-uhub-qr" id="uhQrTs">Loading QR…</div>
                <div class="gs-uhub-mono" id="uhTsUrl">—</div>
              </div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>6-Digit Universal Pairing Code &amp; 2-Way Peer Handshake</strong>
                <button type="button" class="gs-uhub-btn-sm" id="uhRefreshPairBtn">↻ New Code</button>
              </div>
              <div class="gs-uhub-pair-row">
                <div class="gs-uhub-code-pill" id="uhPairCode">------</div>
                <input type="text" id="uhPairHostInput" class="gs-uhub-input" placeholder="Peer IP or Tailscale (e.g. 192.168.4.55 or 100.x.x.x)" />
                <input type="text" id="uhPairNameInput" class="gs-uhub-input" style="max-width:160px;" placeholder="Name (optional)" />
                <button type="button" class="gs-uhub-btn-primary" id="uhPairNowBtn">Pair 2-Way</button>
              </div>
              <div class="gs-uhub-hint" id="uhPairResult">Scan a QR code, enter the 6-digit code on Android/handheld, or type a peer IP above for verified 2-way pairing.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>Connected &amp; Paired Mesh Nodes</strong>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="gs-uhub-btn-primary" id="uhScanBtn">🔍 Scan USB / LAN</button>
                </div>
              </div>
              <div id="uhNodesList" class="gs-uhub-nodes">Scanning…</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>Cross-OS Connection Doctor</strong>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="gs-uhub-btn-sm" id="uhRestartOllamaBtn">Restart Ollama</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhRerunDoctorBtn">↻ Re-run Doctor</button>
                </div>
              </div>
              <div id="uhDoctorList" class="gs-uhub-doctor">Checking services…</div>
            </div>
          </section>

          <!-- TAB 2: MESH, FIT & POWER -->
          <section class="gs-uhub-pane" data-uhub-pane="mesh">
            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Compute Mesh Routing Mode</strong><span id="uhMeshBadge" class="gs-uhub-pill">Local Only</span></div>
              <div class="gs-uhub-mode-grid">
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="off">Off (Local)</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="auto">Smart Auto</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="offload">Fast Offload</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="pool">Big Brain Pool</button>
              </div>
              <div class="gs-uhub-hint" id="uhMeshHint">Smart Auto routes to your fastest online Studio peer when a model fits, or pools RAM for 27B+ models.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Model-Size Fit Predictor ("Can My Stack Run This?")</strong></div>
              <div class="gs-uhub-inline-form">
                <input type="number" id="uhFitParams" class="gs-uhub-input" style="max-width:90px;" value="12" min="1" max="200" />
                <span>B params</span>
                <select id="uhFitQuant" class="gs-uhub-input" style="max-width:130px;">
                  <option value="q4" selected>Q4 (4-bit)</option>
                  <option value="q8">Q8 (8-bit)</option>
                  <option value="fp16">FP16 (16-bit)</option>
                </select>
                <input type="number" id="uhFitRam" class="gs-uhub-input" style="max-width:90px;" value="32" min="4" max="512" />
                <span>GB pool</span>
                <button type="button" class="gs-uhub-btn-primary" id="uhFitCheckBtn">Check Fit</button>
              </div>
              <div class="gs-uhub-hint" id="uhFitOut">Enter model size and combined mesh RAM/VRAM to estimate fit.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Wake-on-LAN &amp; Node Thermal Check</strong></div>
              <div class="gs-uhub-inline-form">
                <input type="text" id="uhWolMac" class="gs-uhub-input" style="max-width:180px;" placeholder="AA:BB:CC:DD:EE:FF" />
                <button type="button" class="gs-uhub-btn-sm" id="uhWolBtn">Wake Node (WoL)</button>
                <input type="text" id="uhThermUrl" class="gs-uhub-input" placeholder="http://192.168.4.55:8420" />
                <button type="button" class="gs-uhub-btn-sm" id="uhThermBtn">Poll Thermals</button>
              </div>
              <div class="gs-uhub-hint" id="uhWolOut">Wake sleeping LAN nodes or inspect live temperature and RAM telemetry.</div>
            </div>
          </section>

          <!-- TAB 3: USB KIT & GEMMA BENCH -->
          <section class="gs-uhub-pane" data-uhub-pane="usb">
            <div class="gs-uhub-grid-2">
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Ventoy USB &amp; Offline Pair Kit</strong></div>
                <p class="gs-uhub-hint">Works across Linux (/run/media, /media, /mnt), macOS (/Volumes), and Windows (D:–Z:).</p>
                <div class="gs-uhub-btn-wrap">
                  <button type="button" class="gs-uhub-btn-primary" id="uhVentoySync">🔄 Sync Ventoy USB</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhVentoyPush">💾 Push Model to USB</button>
                  <a class="gs-uhub-btn-sm" href="/api/mesh/export-kit" download="gemma-node-pair-kit.zip" style="text-decoration:none;">📦 Offline Pair Kit (.zip)</a>
                </div>
              </div>
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Gemma Bench Reports</strong></div>
                <p class="gs-uhub-hint">Import diagnostic JSON/HTML/ZIP reports, compare Before vs. After diffs, or generate Customer Health Summaries.</p>
                <div class="gs-uhub-btn-wrap">
                  <button type="button" class="gs-uhub-btn-primary" id="uhBenchImport">📥 Import Bench</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhBenchDiff">⚖️ Diff Reports</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhBenchCust">📄 Customer Summary</button>
                </div>
              </div>
            </div>
          </section>
        </div>
      </div>
    `;
    document.body.appendChild(ov);

    const close = () => ov.classList.add("hidden");
    ov.querySelector("#gsUhubCloseBtn").addEventListener("click", close);
    ov.addEventListener("click", (e) => { if (e.target === ov) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !ov.classList.contains("hidden")) close(); });

    ov.querySelectorAll(".gs-uhub-tab").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        const target = tabBtn.dataset.uhubTab;
        ov.querySelectorAll(".gs-uhub-tab").forEach((b) => b.classList.toggle("active", b.dataset.uhubTab === target));
        ov.querySelectorAll(".gs-uhub-pane").forEach((p) => p.classList.toggle("active", p.dataset.uhubPane === target));
      });
    });

    /* Wire live actions */
    let _lanUrl = "", _tsUrl = "";
    ov.querySelector("#uhCopyLanBtn").addEventListener("click", () => { if (_lanUrl) { navigator.clipboard.writeText(_lanUrl); notify("Copied LAN URL", "success"); } });
    ov.querySelector("#uhCopyTsBtn").addEventListener("click", () => { if (_tsUrl) { navigator.clipboard.writeText(_tsUrl); notify("Copied Tailscale URL", "success"); } });

    async function loadQrAndCode() {
      try {
        const pi = await fetch("/api/system/pwa-info").then((r) => r.json());
        _lanUrl = pi.lan_url || window.location.origin;
        _tsUrl = pi.tailscale_url || "";
        ov.querySelector("#uhLanUrl").textContent = _lanUrl;
        ov.querySelector("#uhTsUrl").textContent = _tsUrl || "Tailscale not detected on this host";
        const lanSvg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(_lanUrl)}`).then((r) => r.text());
        ov.querySelector("#uhQrLan").innerHTML = lanSvg;
        if (_tsUrl) {
          const tsSvg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(_tsUrl)}`).then((r) => r.text());
          ov.querySelector("#uhQrTs").innerHTML = tsSvg;
        } else {
          ov.querySelector("#uhQrTs").innerHTML = '<div class="gs-uhub-hint">Enable Tailscale for remote QR access.</div>';
        }
      } catch (_) {}
      try {
        const up = await fetch("/api/pair/universal").then((r) => r.json());
        if (up && up.code) ov.querySelector("#uhPairCode").textContent = String(up.code);
      } catch (_) {}
    }

    async function loadNodes(force = false) {
      const box = ov.querySelector("#uhNodesList");
      if (force) box.innerHTML = '<div class="gs-uhub-hint">Scanning LAN &amp; USB-C peers…</div>';
      try {
        const d = await fetch(`/api/mesh/status?force=${force ? "true" : "false"}`).then((r) => r.json());
        const cfg = d.config || {};
        const mode = cfg.mode || "off";
        ov.querySelectorAll(".gs-uhub-mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.uhMode === mode));
        const badge = ov.querySelector("#uhMeshBadge");
        if (badge) badge.textContent = mode === "off" ? "Local Only" : (mode.toUpperCase() + " · " + ((d.summary && d.summary.healthy_enabled) || 0) + " online");
        const nodes = d.nodes || [];
        if (!nodes.length) {
          box.innerHTML = '<div class="gs-uhub-hint">No nodes paired yet. Click <strong>Scan USB / LAN</strong> or enter a peer IP above.</div>';
          return;
        }
        box.innerHTML = nodes.map((n) => `
          <div class="gs-uhub-node-row">
            <div>
              <strong>${n.name}</strong> <span class="gs-uhub-pill">${n.link_type || "LAN"}</span>
              <div class="gs-uhub-hint">${n.host}:${n.port} · ${n.online ? "Online" : "Offline"} · ${n.ram_free_gb || "--"}/${n.ram_total_gb || "--"} GB free${n.measured_tok_s ? ` · ${n.measured_tok_s} tok/s` : (n.measured_ttft_ms ? ` · ${n.measured_ttft_ms}ms` : "")}</div>
            </div>
            <div style="display:flex;gap:6px;">
              ${n.online ? `<button type="button" class="gs-uhub-btn-sm uh-speed-btn" data-id="${n.id}">⚡ Test Speed</button>` : ""}
              ${n.source === "saved" ? `<button type="button" class="gs-uhub-btn-sm uh-del-btn" data-id="${n.id}">Remove</button>` : ""}
            </div>
          </div>
        `).join("");
        box.querySelectorAll(".uh-speed-btn").forEach((sb) => {
          sb.addEventListener("click", async () => {
            sb.disabled = true; sb.textContent = "Testing…";
            try {
              const r = await fetch(`/api/mesh/nodes/${encodeURIComponent(sb.dataset.id)}/benchmark`, { method: "POST" }).then((x) => x.json());
              if (r.ok) notify(r.tok_s ? `⚡ ${r.tok_s} tok/s (${r.ttft_ms}ms TTFT)` : `⚡ Link OK (${r.ttft_ms}ms RTT)`, "success");
              else notify(r.error || "Speed test failed", "error");
            } catch (_) { notify("Speed test failed", "error"); }
            loadNodes(false);
          });
        });
        box.querySelectorAll(".uh-del-btn").forEach((db) => {
          db.addEventListener("click", async () => {
            await fetch(`/api/mesh/nodes/${encodeURIComponent(db.dataset.id)}`, { method: "DELETE" });
            loadNodes(true);
          });
        });
      } catch (_) {
        box.innerHTML = '<div class="gs-uhub-hint">Could not load mesh status.</div>';
      }
    }

    async function loadDoctor() {
      const box = ov.querySelector("#uhDoctorList");
      box.innerHTML = '<div class="gs-uhub-hint">Running diagnostics…</div>';
      try {
        const d = await fetch("/api/system/connection-doctor").then((r) => r.json());
        const checks = d.checks || [];
        if (!checks.length) { box.innerHTML = '<div class="gs-uhub-hint">All checks OK.</div>'; return; }
        box.innerHTML = checks.map((c) => `
          <div class="gs-uhub-doc-row">
            <div><strong>${c.name || c.title || "Check"}</strong><div class="gs-uhub-hint">${c.detail || c.message || ""}</div></div>
            <span class="gs-uhub-pill">${(c.status || "OK").toUpperCase()}</span>
          </div>
        `).join("");
      } catch (_) {
        box.innerHTML = '<div class="gs-uhub-hint">Connection Doctor unavailable.</div>';
      }
    }

    ov.querySelector("#uhRefreshPairBtn").addEventListener("click", loadQrAndCode);
    ov.querySelector("#uhScanBtn").addEventListener("click", () => loadNodes(true));
    ov.querySelector("#uhRerunDoctorBtn").addEventListener("click", loadDoctor);
    ov.querySelector("#uhRestartOllamaBtn").addEventListener("click", async () => {
      notify("Restarting Ollama…", "info");
      await fetch("/api/ollama/watchdog/restart-now", { method: "POST" }).catch(() => {});
      setTimeout(loadDoctor, 1500);
    });

    ov.querySelector("#uhPairNowBtn").addEventListener("click", async () => {
      const host = (ov.querySelector("#uhPairHostInput").value || "").trim();
      const name = (ov.querySelector("#uhPairNameInput").value || "").trim();
      const out = ov.querySelector("#uhPairResult");
      if (!host) { out.textContent = "Enter a peer IP or Tailscale hostname first."; return; }
      out.textContent = "Running 2-way handshake with " + host + "…";
      try {
        const r = await fetch("/api/mesh/pair-peer", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ host, name }),
        }).then((x) => x.json());
        if (r.ok) {
          out.textContent = `✓ Paired with ${r.name || host} (${r.mutual ? "verified 2-way" : "1-way"})`;
          notify("Paired with " + (r.name || host), "success");
          loadNodes(true);
        } else {
          out.textContent = r.error || "Could not pair with " + host;
        }
      } catch (_) {
        out.textContent = "Network error while pairing with " + host;
      }
    });

    ov.querySelectorAll(".gs-uhub-mode-btn").forEach((mb) => {
      mb.addEventListener("click", async () => {
        await fetch("/api/mesh/config", {
          method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode: mb.dataset.uhMode }),
        });
        notify("Mesh Mode: " + mb.textContent, "success");
        loadNodes(false);
        document.getElementById("meshScanBtn")?.click();
      });
    });

    ov.querySelector("#uhFitCheckBtn").addEventListener("click", async () => {
      const out = ov.querySelector("#uhFitOut");
      try {
        const r = await fetch("/api/mesh/predict-model-fit", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            params_b: Number(ov.querySelector("#uhFitParams").value || 12),
            quant: ov.querySelector("#uhFitQuant").value || "q4",
            pool_ram_gb: Number(ov.querySelector("#uhFitRam").value || 32),
          }),
        }).then((x) => x.json());
        out.textContent = r.summary || r.recommendation || JSON.stringify(r);
      } catch (_) { out.textContent = "Fit predictor failed."; }
    });

    ov.querySelector("#uhWolBtn").addEventListener("click", async () => {
      const mac = (ov.querySelector("#uhWolMac").value || "").trim();
      const out = ov.querySelector("#uhWolOut");
      if (!mac) { out.textContent = "Enter a MAC address first."; return; }
      const r = await fetch("/api/mesh/wol", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mac }),
      }).then((x) => x.json()).catch(() => ({ ok: false }));
      out.textContent = r.ok ? "Magic Wake-on-LAN packet sent to " + mac : (r.error || "WoL failed.");
    });

    ov.querySelector("#uhThermBtn").addEventListener("click", async () => {
      const url = (ov.querySelector("#uhThermUrl").value || "").trim();
      const out = ov.querySelector("#uhWolOut");
      if (!url) { out.textContent = "Enter a node URL first."; return; }
      const r = await fetch(`/api/mesh/closet-telemetry?node_url=${encodeURIComponent(url)}`).then((x) => x.json()).catch(() => null);
      out.textContent = r ? JSON.stringify(r) : "Could not read telemetry from " + url;
    });

    /* Tab 3 proxies to existing tested Studio handlers */
    const proxyBtn = (id, targetId) => {
      const el = ov.querySelector(id);
      if (el) el.addEventListener("click", () => { close(); document.getElementById(targetId)?.click(); });
    };
    proxyBtn("#uhVentoySync", "ventoySyncBtn");
    proxyBtn("#uhVentoyPush", "ventoyPushModelBtn");
    proxyBtn("#uhBenchImport", "benchImportBtn");
    proxyBtn("#uhBenchDiff", "benchDiffBtn");
    proxyBtn("#uhBenchCust", "benchCustomerBtn");

    ov._refreshAll = (tab) => {
      if (tab) {
        ov.querySelectorAll(".gs-uhub-tab").forEach((b) => b.classList.toggle("active", b.dataset.uhubTab === tab));
        ov.querySelectorAll(".gs-uhub-pane").forEach((p) => p.classList.toggle("active", p.dataset.uhubPane === tab));
      }
      loadQrAndCode();
      loadNodes(false);
      loadDoctor();
    };
    return ov;
  }

  function openUnifiedDevicesHub(tab = "pair") {
    const ov = ensureUnifiedHubModal();
    if (window.GemmaCloseAllPopovers) window.GemmaCloseAllPopovers(null);
    ov.classList.remove("hidden");
    ov._refreshAll(tab);
  }
  window.openGemmaUnifiedDevicesHub = openUnifiedDevicesHub;
  /* Redirect ALL legacy scattered hub/closet/rack openers into the ONE unified hub */
  window.openGemmaDevicesHub = () => openUnifiedDevicesHub("pair");
  window.openGemmaClosetDashboard = () => openUnifiedDevicesHub("pair");
  window.GemmaOpenFleetRack = () => openUnifiedDevicesHub("mesh");

  /* ── 4. Reorganize & Trim Settings Menu + Fix • Tools Quick Menu ────────── */
  function rebuildCohesiveMenus() {
    /* 4a. Rebuild #gsV104SettingsMenu into 3 clean, non-redundant groups */
    const smenu = document.getElementById("gsV104SettingsMenu");
    if (smenu && !smenu.dataset.v1124Cohesive) {
      smenu.dataset.v1124Cohesive = "1";
      smenu.innerHTML = `
        <div class="gs-v104-menu-head">
          <span>Gemma Studio Settings</span>
          <button type="button" class="gs-copy-btn" id="gsV104SettingsClose" aria-label="Close Settings">×</button>
        </div>
        <div class="gs-set-grp">Workspace</div>
        <button type="button" class="gs-v104-item" data-act="model"><span>Model &amp; App Settings</span><small>Tune · Boost</small></button>
        <button type="button" class="gs-v104-item" data-act="models"><span>Models &amp; Downloader</span><small>Gemma · Gemini</small></button>
        <button type="button" class="gs-v104-item" data-act="memory"><span>Memory &amp; Saved Context</span><small>Context</small></button>
        <button type="button" class="gs-v104-item" data-act="files"><span>Workspace Files &amp; Backup</span><small>Files</small></button>

        <div class="gs-set-grp">Devices &amp; Integrations</div>
        <button type="button" class="gs-v104-item" data-act="hub"><span>Devices, Mesh &amp; Pairing Hub</span><small>QR · LAN · USB</small></button>
        <button type="button" class="gs-v104-item" data-act="accounts"><span>Accounts, API Vault &amp; Apps</span><small>Keys · Tools</small></button>

        <div class="gs-set-grp">View &amp; Setup</div>
        <button type="button" class="gs-v104-item" data-act="view"><span>View Mode</span><small id="gsSettingsViewBadge">Standard</small></button>
        <button type="button" class="gs-v104-item" data-act="quickbar"><span>Toggle Quick Controls Bar</span><small>⚡ Tune</small></button>
        <button type="button" class="gs-v104-item" data-act="wizard"><span>Setup Wizard</span><small>Guided</small></button>
      `;
      const closeS = () => smenu.classList.add("hidden");
      smenu.querySelector("#gsV104SettingsClose")?.addEventListener("click", closeS);
      const actions = {
        model: () => document.getElementById("modelSettingsBtn")?.click(),
        models: () => document.getElementById("openModelsBtn")?.click() || document.querySelector(".sidebar-footer button")?.click(),
        memory: () => document.getElementById("openMemoryBtn")?.click(),
        files: () => (() => { document.getElementById("modelSettingsBtn")?.click(); setTimeout(() => document.getElementById("backupExportBtn")?.scrollIntoView({ behavior: "smooth", block: "center" }), 180); })(),
        hub: () => openUnifiedDevicesHub("pair"),
        accounts: () => (typeof window.openGemmaAccountSync === "function" ? window.openGemmaAccountSync() : document.getElementById("openAccountSyncBtn")?.click()),
        view: () => cycleViewMode(),
        quickbar: () => toggleQuickControlsBar(),
        wizard: () => (typeof window.openGemmaSetupWizard === "function" ? window.openGemmaSetupWizard() : notify("Setup Wizard ready", "info")),
      };
      smenu.querySelectorAll("[data-act]").forEach((b) => {
        b.addEventListener("click", () => {
          closeS();
          const fn = actions[b.dataset.act];
          if (fn) fn();
        });
      });
    }

    /* 4b. Fix bottom-right • Tools Quick Menu (consolidate Devices/Closet + fix View Mode & Quick Controls) */
    const tmenu = document.getElementById("gsToolsMenu");
    if (tmenu && !tmenu.dataset.v1124Fixed) {
      tmenu.dataset.v1124Fixed = "1";
      const closetBtn = tmenu.querySelector("#gsMenuClosetBtn");
      if (closetBtn) closetBtn.style.display = "none";
      const devBtn = tmenu.querySelector("#gsMenuDevicesBtn");
      if (devBtn) devBtn.innerHTML = '<span>Devices, Mesh &amp; Pairing</span><span class="gs912-menu-sub">QR · LAN</span>';

      const replaceClick = (id, fn) => {
        const oldEl = tmenu.querySelector(id);
        if (!oldEl) return;
        const clone = oldEl.cloneNode(true);
        oldEl.parentNode.replaceChild(clone, oldEl);
        clone.addEventListener("click", () => {
          tmenu.classList.remove("open");
          document.getElementById("gsToolsHubBtn")?.setAttribute("aria-expanded", "false");
          fn();
        });
      };
      replaceClick("#gsMenuDevicesBtn", () => openUnifiedDevicesHub("pair"));
      replaceClick("#gsMenuModeBtn", () => cycleViewMode());
      replaceClick("#gsMenuDeckBtn", () => toggleQuickControlsBar());
    }

    /* 4c. Slim down #meshPopover: hide USB/Bench clutter (now in Hub Tab 3) & add 1 clean Hub button */
    const mpop = document.getElementById("meshPopover");
    if (mpop && !mpop.dataset.v1124Slim) {
      mpop.dataset.v1124Slim = "1";
      ["ventoySymbiosisRow", "meshExportKitBtn", "benchImportBtn", "openFleetRackBtn"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.style.display = "none";
      });
      const hubBtn = document.createElement("button");
      hubBtn.type = "button";
      hubBtn.id = "meshOpenUnifiedHubBtn";
      hubBtn.className = "gs-uhub-btn-primary";
      hubBtn.style.cssText = "width:100%;margin-top:10px;";
      hubBtn.textContent = "Open Devices, Pairing & Bench Hub →";
      hubBtn.addEventListener("click", () => {
        mpop.classList.add("hidden");
        openUnifiedDevicesHub("pair");
      });
      mpop.appendChild(hubBtn);
    }

    applyViewMode(getViewMode(), false);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(rebuildCohesiveMenus, 450));
  } else {
    setTimeout(rebuildCohesiveMenus, 450);
  }
  setTimeout(rebuildCohesiveMenus, 1600);
})();
