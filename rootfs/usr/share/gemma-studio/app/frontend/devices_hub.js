/* Gemma Studio v10.5.2 — Section 3: Dedicated Top-Level Devices & Bench Hub (3-1..3-3)
 * Brings all Mesh, Ventoy USB, Gemma Bench, Account Sync & Cross-OS Connection
 * Doctor checks out of hidden sub-panels into one clean, un-hidden, responsive Hub.
 */
(() => {
  if (window.__GemmaDevicesHubLoaded) return;
  window.__GemmaDevicesHubLoaded = true;

  const state = {
    doctor: null,
    busy: false,
    msg: "",
  };

  function injectStyles() {
    if (document.getElementById("gsDevicesHubStyles")) return;
    const style = document.createElement("style");
    style.id = "gsDevicesHubStyles";
    style.textContent = `
      #gsHubBackdrop {
        position: fixed; inset: 0; z-index: 9550;
        background: rgba(6, 12, 24, 0.80); backdrop-filter: blur(7px);
        display: flex; align-items: center; justify-content: center; padding: 14px;
      }
      #gsHubBackdrop.hidden { display: none !important; }
      #gsHubModal {
        width: min(980px, 97vw); max-height: min(92vh, 800px);
        background: #0f1b2e; color: #eef3fb;
        border: 1px solid rgba(120, 170, 255, 0.28); border-radius: 16px;
        box-shadow: 0 26px 70px rgba(0,0,0,0.6);
        display: flex; flex-direction: column; overflow: hidden; font-family: inherit;
      }
      .gsh-head {
        display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
        padding: 14px 18px; border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.02);
      }
      .gsh-body { padding: 16px 18px; overflow-y: auto; flex: 1; }
      .gsh-grid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 275px), 1fr)); gap: 12px;
      }
      .gsh-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 12px; padding: 14px; display: flex; flex-direction: column; gap: 8px;
      }
      .gsh-card h4 { margin: 0; font-size: 13.5px; color: #eef3fb; }
      .gsh-muted { color: #9db0cb; font-size: 12px; line-height: 1.42; }
      .gsh-hint {
        padding: 7px 9px; border-radius: 8px; font-size: 11.5px;
        border: 1px solid rgba(245,158,11,0.42); background: rgba(245,158,11,0.10); color: #fde68a;
      }
      .gsh-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
      .gsh-btn {
        padding: 7px 12px; border-radius: 8px; font-size: 12px; font-weight: 500; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.07); color: #eef3fb;
      }
      .gsh-btn:hover { background: rgba(255,255,255,0.14); }
      .gsh-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gsh-btn.primary:hover { background: #1d4ed8; }
      .gsh-check-row {
        display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
        padding: 8px 10px; border-radius: 8px; background: rgba(0,0,0,0.2);
        border: 1px solid rgba(255,255,255,0.06); margin-top: 6px; font-size: 12px;
      }
      .gsh-badge {
        display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
        white-space: nowrap;
      }
      .gsh-badge.ok { background: rgba(22,163,74,0.22); color: #86efac; }
      .gsh-badge.warn { background: rgba(245,158,11,0.22); color: #fde68a; }
      .gsh-badge.fail { background: rgba(220,38,38,0.24); color: #fca5a5; }
      .gsh-badge.info { background: rgba(79,140,255,0.18); color: #bfdbfe; }
    `;
    document.head.appendChild(style);
  }

  async function fetchDoctor() {
    const r = await fetch("/api/system/connection-doctor");
    state.doctor = await r.json();
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsHubBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsHubBackdrop";
    bd.className = "hidden";
    bd.innerHTML = `
      <div id="gsHubModal" role="dialog" aria-modal="true" aria-label="Devices and Bench Hub">
        <div class="gsh-head">
          <div>
            <strong style="font-size:15.5px;">Devices &amp; Bench Hub</strong>
            <div class="gsh-muted" id="gshSubtitle">LAN Mesh · Ventoy USB · Gemma Bench · Cross-OS Connection Doctor</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsh-btn" id="gshRefreshBtn">↻ Re-run Doctor</button>
            <button type="button" class="gsh-btn" id="gshCloseBtn">Close</button>
          </div>
        </div>
        <div class="gsh-body" id="gshBody"></div>
      </div>
    `;
    document.body.appendChild(bd);
    bd.querySelector("#gshCloseBtn").addEventListener("click", () => bd.classList.add("hidden"));
    bd.querySelector("#gshRefreshBtn").addEventListener("click", async () => {
      state.busy = true;
      render();
      await fetchDoctor().catch(() => {});
      state.busy = false;
      render();
    });
    return bd;
  }

  function clickExisting(id) {
    const bd = document.getElementById("gsHubBackdrop");
    if (bd) bd.classList.add("hidden");
    document.getElementById(id)?.click();
  }

  function render() {
    const bd = ensureModal();
    const d = state.doctor || {};
    const sum = d.summary || {};
    const mounts = d.ventoy_mounts || [];
    const checks = d.checks || [];
    bd.querySelector("#gshSubtitle").textContent = d.os
      ? `${d.os} · LAN IP: ${d.lan_ip || "detecting…"} · ${sum.ok || 0} OK · ${sum.warn || 0} Warn · ${sum.fail || 0} Fail`
      : "Scanning all local & cross-OS connections…";

    const body = bd.querySelector("#gshBody");
    body.innerHTML = `
      <div class="gsh-grid">
        <div class="gsh-card">
          <h4>1. LAN Mesh &amp; Connected Nodes</h4>
          <div class="gsh-muted">Connect Linux, macOS, Windows, and Android/ARM64 nodes over USB-C / LAN (:8790) or clone settings seamlessly.</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshScanBtn">Scan USB / LAN</button>
            <button type="button" class="gsh-btn" id="gshAddNodeBtn">+ Add Node</button>
            <button type="button" class="gsh-btn" id="gshPairKitBtn">Pair Kit (.zip)</button>
            <button type="button" class="gsh-btn" id="gshAccountBtn">Account &amp; Sync</button>
          </div>
          <div class="gsh-hint">Tip: Make sure the Gemma node agent is running and port 8790 is allowed on your other device's firewall.</div>
        </div>

        <div class="gsh-card">
          <h4>2. Ventoy USB Tools</h4>
          <div class="gsh-muted">${mounts.length ? `Detected: <code>${mounts.join(", ")}</code>` : "Works across Linux (/run/media, /media, /mnt), macOS (/Volumes), and Windows (D:–Z:)."}</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshVentoySyncBtn">Sync Ventoy USB</button>
            <button type="button" class="gsh-btn" id="gshVentoyPushBtn">Push Model to USB</button>
          </div>
          ${mounts.length ? "" : `<div class="gsh-hint">No Ventoy USB mounted — plug in a USB drive labeled Ventoy (or containing Gemma_Models/).</div>`}
        </div>

        <div class="gsh-card">
          <h4>3. Gemma Bench Reports</h4>
          <div class="gsh-muted">Import diagnostic JSON/HTML/ZIP reports, compare Before vs. After diffs, or generate printable Customer Health Summaries.</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshImportBenchBtn">Import Bench</button>
            <button type="button" class="gsh-btn" id="gshDiffBenchBtn">Diff Reports</button>
            <button type="button" class="gsh-btn" id="gshCustSumBtn">Customer Summary</button>
          </div>
          ${mounts.length ? "" : `<div class="gsh-hint">No USB needed: clicking Import Bench automatically lets you browse a local report file.</div>`}
        </div>
      </div>

      <div class="gsh-card" style="margin-top:14px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
          <h4 style="margin:0;">Cross-OS Connection Doctor (Failure-Point Audit)</h4>
          <button type="button" class="gsh-btn" id="gshRestartOllamaBtn">Restart Ollama Now</button>
        </div>
        ${state.busy ? `<div class="gsh-muted">Running connection checks…</div>` : ""}
        ${checks.map((c) => `
          <div class="gsh-check-row">
            <div>
              <strong>${c.label}</strong>
              <div class="gsh-muted">${c.detail}</div>
              ${c.hint ? `<div style="color:#fde68a;font-size:11px;margin-top:2px;">→ ${c.hint}</div>` : ""}
            </div>
            <span class="gsh-badge ${c.status}">${c.status.toUpperCase()}</span>
          </div>
        `).join("") || `<div class="gsh-muted">Click "Re-run Doctor" to check every connection point.</div>`}
      </div>
    `;

    body.querySelector("#gshScanBtn")?.addEventListener("click", () => clickExisting("meshScanBtn"));
    body.querySelector("#gshAddNodeBtn")?.addEventListener("click", () => clickExisting("meshAddToggleBtn"));
    body.querySelector("#gshPairKitBtn")?.addEventListener("click", () => clickExisting("meshExportKitBtn"));
    body.querySelector("#gshAccountBtn")?.addEventListener("click", () => {
      bd.classList.add("hidden");
      if (typeof window.openGemmaAccountSync === "function") window.openGemmaAccountSync("vault");
    });
    body.querySelector("#gshVentoySyncBtn")?.addEventListener("click", () => clickExisting("ventoySyncBtn"));
    body.querySelector("#gshVentoyPushBtn")?.addEventListener("click", () => clickExisting("ventoyPushModelBtn"));
    body.querySelector("#gshImportBenchBtn")?.addEventListener("click", () => clickExisting("benchImportBtn"));
    body.querySelector("#gshDiffBenchBtn")?.addEventListener("click", () => clickExisting("benchDiffBtn"));
    body.querySelector("#gshCustSumBtn")?.addEventListener("click", () => clickExisting("benchCustomerBtn"));
    body.querySelector("#gshRestartOllamaBtn")?.addEventListener("click", async () => {
      await fetch("/api/ollama/watchdog/restart-now", { method: "POST" }).catch(() => {});
      await fetchDoctor().catch(() => {});
      render();
    });
  }

  window.openGemmaDevicesHub = async () => {
    await fetchDoctor().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  function mountTriggerButton() {
    if (document.getElementById("openDevicesHubBtn")) return;
    const anchor = document.querySelector("#openAccountSyncBtn") || document.querySelector("#openSetupWizardBtn") || document.querySelector("#modelSettingsBtn");
    if (!anchor || !anchor.parentNode) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "openDevicesHubBtn";
    btn.className = "btn tiny-btn";
    btn.title = "Open Devices, Ventoy USB, Bench Reports & Connection Doctor";
    btn.textContent = "Devices & Bench";
    btn.addEventListener("click", () => window.openGemmaDevicesHub());
    anchor.parentNode.insertBefore(btn, anchor);
  }

  setTimeout(mountTriggerButton, 1000);
})();
