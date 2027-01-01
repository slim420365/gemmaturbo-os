/* Gemma Suite v11.0.0 — Interactive Overhaul Module
 * 1. Working Theme & Workspace Layout Popover on .theme-switcher-top
 * 2. Adds Models / Memory / Files / Backup into unified ⚙ Settings menu (replacing sidebar-footer)
 * 3. Autonomous 3D Lab 3-step explainer + quick-start presets
 * 4. Accounts & Cloud direct Sign-In / API Key portal links + Gemini key setup guide
 * 5. Model Advisor auto-imports saved Gemini API key so live Gemini + local Gemma selection works seamlessly
 */
(function () {
  "use strict";
  if (window.__GemmaV11OverhaulLoaded) return;
  window.__GemmaV11OverhaulLoaded = true;

  function wireThemeSwitcherPopover() {
    const trigger = document.querySelector(".theme-switcher-top");
    const select = document.getElementById("themeSelect");
    if (!trigger || !select || trigger.dataset.v11Bound) return;
    trigger.dataset.v11Bound = "1";

    let pop = document.getElementById("gsV11ThemePopover");
    if (!pop) {
      pop = document.createElement("div");
      pop.id = "gsV11ThemePopover";
      pop.style.cssText = "display:none;position:fixed;";
      document.body.appendChild(pop);
    }

    function rebuildOptions() {
      pop.innerHTML =
        '<div class="gs-v11-pop-head" style="position:sticky;top:0;z-index:2;display:flex;align-items:center;justify-content:space-between;padding-bottom:8px;margin-bottom:6px;border-bottom:1px solid rgba(148,163,184,0.22);background:inherit;">' +
        '<span>Theme &amp; Workspace Layout</span>' +
        '<button type="button" id="gsV11ThemeClose" style="background:rgba(148,163,184,0.16);border:1px solid rgba(148,163,184,0.35);color:#f8fafc;border-radius:6px;padding:2px 8px;font-size:15px;font-weight:700;cursor:pointer;">×</button></div>' +
        '<div class="gs-v11-theme-list" style="overflow-y:auto;overscroll-behavior:contain;max-height:calc(100vh - 150px);padding-right:4px;display:flex;flex-direction:column;gap:5px;"></div>';
      const listEl = pop.querySelector(".gs-v11-theme-list");
      const opts = Array.from(select.options || []);
      opts.forEach((opt) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "gs-v11-theme-item" + (opt.value === select.value ? " active" : "");
        b.textContent = opt.textContent || opt.value;
        b.addEventListener("click", () => {
          select.value = opt.value;
          select.dispatchEvent(new Event("change", { bubbles: true }));
          pop.style.display = "none";
        });
        listEl.appendChild(b);
      });
      const modeBtn = document.getElementById("themeModeBtn");
      if (modeBtn) {
        const divider = document.createElement("div");
        divider.style.cssText = "height:1px;background:rgba(148,163,184,0.22);margin:6px 0;flex-shrink:0;";
        pop.appendChild(divider);
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "gs-v11-theme-item";
        toggle.style.flexShrink = "0";
        toggle.textContent = "🌗 Toggle Light / Dark Mode";
        toggle.addEventListener("click", () => {
          modeBtn.click();
          pop.style.display = "none";
        });
        pop.appendChild(toggle);
      }
      const closeBtn = pop.querySelector("#gsV11ThemeClose");
      if (closeBtn) closeBtn.addEventListener("click", () => (pop.style.display = "none"));
    }

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (pop.style.display === "flex") {
        pop.style.display = "none";
        return;
      }
      rebuildOptions();
      const rect = trigger.getBoundingClientRect();
      pop.style.display = "flex";
      pop.style.flexDirection = "column";
      pop.style.maxHeight = "calc(100vh - 80px)";
      pop.style.overflow = "hidden";
      pop.style.zIndex = "99996";
      const pw = Math.min(290, window.innerWidth - 20);
      pop.style.width = pw + "px";
      const left = Math.max(10, Math.min(rect.left, window.innerWidth - pw - 12));
      pop.style.left = left + "px";
      pop.style.top = Math.min(rect.bottom + 6, Math.max(12, window.innerHeight - 240)) + "px";
    });

    document.addEventListener("click", (e) => {
      if (pop.style.display === "flex" && !pop.contains(e.target) && !trigger.contains(e.target)) {
        pop.style.display = "none";
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && pop.style.display === "flex") pop.style.display = "none";
    });
  }

  function enhanceSettingsMenu() {
    const menu = document.getElementById("gsV104SettingsMenu");
    if (!menu || menu.dataset.v11Enhanced) return;
    menu.dataset.v11Enhanced = "1";

    const extraLinks = [
      ["Models & Downloader", () => document.getElementById("openModelsBtn")?.click() || document.querySelector(".sidebar-footer button")?.click()],
      ["Memory & Saved Context", () => document.getElementById("openMemoryBtn")?.click()],
      ["Workspace Files", () => document.getElementById("backupSyncWsBtn")?.click()],
      ["Backup & Recovery Kit", () => document.getElementById("openBackupBtn")?.click()],
    ];
    const guide = menu.querySelector(".gs-v104-guide");
    extraLinks.forEach(([label, fn]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-v104-item";
      b.textContent = label;
      b.addEventListener("click", () => {
        menu.classList.add("hidden");
        fn();
      });
      if (guide) menu.insertBefore(b, guide);
      else menu.appendChild(b);
    });
  }

  function enhanceAutonomous3DLab() {
    const startBtn = document.getElementById("startCadJobBtn");
    if (!startBtn || document.getElementById("gsV11CadGuide")) return;
    const container = startBtn.parentElement;
    if (!container || !container.parentElement) return;

    const card = document.createElement("div");
    card.id = "gsV11CadGuide";
    card.className = "gs-v11-card";
    card.innerHTML =
      "<h4>How Autonomous 3D Lab Works</h4>" +
      "<ol style='margin:4px 0 8px 18px;padding:0;'>" +
      "<li><b>Describe your part in millimeters</b> (dimensions, wall thickness, screw holes, tolerances) from the home 3D Lab box or chat.</li>" +
      "<li><b>Gemma generates &amp; validates parametric CAD</b> (OpenSCAD / FreeCAD) automatically in the background queue below.</li>" +
      "<li><b>Preview &amp; export STL</b> directly to OrcaSlicer or your printer once the run completes.</li>" +
      "</ol>" +
      "<div class='gs-v11-portals'>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='Parametric 45mm x 20mm desk cable clip, 4mm wall, 6mm slot, 0.3mm tolerance'>+ Cable Clip Example</button>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='Angled phone &amp; handheld stand, 85mm wide, 65 degree tilt, 14mm lip, 3mm walls'>+ Handheld Stand Example</button>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='L-bracket 50x50x25mm, 5mm thick, two M4 countersunk mounting holes per side'>+ M4 L-Bracket Example</button>" +
      "</div>";

    card.querySelectorAll("[data-cad-sample]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const promptInput = document.getElementById("cadQuickInput") || document.querySelector("textarea, input[placeholder*='3D part']");
        if (promptInput) {
          promptInput.value = btn.getAttribute("data-cad-sample") || "";
          promptInput.dispatchEvent(new Event("input", { bubbles: true }));
          promptInput.focus();
        }
      });
    });

    container.parentElement.insertBefore(card, container);
  }

  function enhanceAccountsAndCloud() {
    const savedList = document.getElementById("savedKeysList");
    if (!savedList || document.getElementById("gsV11PortalsCard")) return;
    const parent = savedList.parentElement;
    if (!parent) return;

    const card = document.createElement("div");
    card.id = "gsV11PortalsCard";
    card.className = "gs-v11-card";
    card.style.marginTop = "12px";
    card.innerHTML =
      "<h4>Direct Sign-In &amp; API Key Setup Portals</h4>" +
      "<p style='margin:0 0 6px 0;color:#cbd5e1;'>Click any service below to sign in, generate your key, and paste it straight into Gemma Studio (stored locally with <code>0600</code> permissions):</p>" +
      "<div class='gs-v11-portals'>" +
      "<a class='gs-v11-portal-link' href='https://aistudio.google.com/apikey' target='_blank' rel='noopener'>1. Google AI Studio (Gemini Key) ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://console.cloud.google.com/apis/credentials' target='_blank' rel='noopener'>2. Google Cloud OAuth ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://steamcommunity.com/dev/apikey' target='_blank' rel='noopener'>3. Steam Web API Key ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://github.com/settings/tokens' target='_blank' rel='noopener'>4. GitHub Token ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://myaccount.google.com/apppasswords' target='_blank' rel='noopener'>5. Gmail App Password ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://account.live.com/proofs/manage/additional' target='_blank' rel='noopener'>6. Outlook / Hotmail Security ↗</a>" +
      "</div>" +
      "<div style='font-size:11.5px;color:#94a3b8;margin-top:6px;'>" +
      "<b>Gemini Key Quick Steps:</b> Click <b>Google AI Studio ↗</b> → Sign in with Google → Click <b>Create API Key</b> → Copy the <code>AIza…</code> key → Paste it in <b>Gemini API Key &amp; Vault</b> below and click <b>Save Key</b>. Model Advisor automatically imports it for live Gemini + local Gemma selection." +
      "</div>";
    parent.appendChild(card);
  }

  async function autoImportAdvisorGeminiKey() {
    const keyInput = document.getElementById("advisorKeyInput");
    if (!keyInput || keyInput.dataset.v11Checked) return;
    keyInput.dataset.v11Checked = "1";
    try {
      const r = await fetch("/api/advisor/status");
      if (!r.ok) return;
      const d = await r.json();
      if (d && d.has_gemini_key) {
        const row = keyInput.parentElement;
        if (!row || document.getElementById("gsV11AdvisorBadge")) return;
        const badge = document.createElement("div");
        badge.id = "gsV11AdvisorBadge";
        badge.className = "gs-v11-advisor-badge";
        badge.innerHTML =
          "<span>✓ Saved Gemini Key Auto-Imported (Live Gemini + Local Gemma Ready)</span>" +
          "<button type='button' id='gsV11ChangeAdvKey' style='background:rgba(255,255,255,0.1);color:#e2e8f0;border:1px solid rgba(255,255,255,0.2);border-radius:6px;padding:2px 8px;font-size:11px;cursor:pointer;'>Change Key</button>";
        row.parentElement.insertBefore(badge, row);
        row.style.display = "none";
        badge.querySelector("#gsV11ChangeAdvKey").addEventListener("click", () => {
          row.style.display = "";
          keyInput.focus();
        });
      }
    } catch (_) {}
  }

  function runAll() {
    wireThemeSwitcherPopover();
    enhanceSettingsMenu();
    enhanceAutonomous3DLab();
    enhanceAccountsAndCloud();
    autoImportAdvisorGeminiKey();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(runAll, 350));
  } else {
    setTimeout(runAll, 350);
  }
  setTimeout(runAll, 1400);

  /* v12.3.4: Strictly viewport-clamped Mesh Popover + Easy Model Settings Drawer close */
  function positionMeshPopover() {
    const btn = document.getElementById("meshBtn");
    const pop = document.getElementById("meshPopover");
    if (!btn || !pop || pop.classList.contains("hidden")) return;
    const r = btn.getBoundingClientRect();
    const w = Math.min(376, window.innerWidth - 20);
    const top = Math.max(54, Math.min(r.bottom + 8, window.innerHeight - 180));
    const maxH = Math.max(220, window.innerHeight - top - 14);
    pop.style.position = "fixed";
    pop.style.right = "12px";
    pop.style.left = "auto";
    pop.style.top = top + "px";
    pop.style.width = w + "px";
    pop.style.maxWidth = "calc(100vw - 20px)";
    pop.style.maxHeight = maxH + "px";
    pop.style.overflowY = "auto";
    pop.style.overflowX = "hidden";
    pop.style.zIndex = "99995";
  }
  function wireEasyDrawerClose() {
    const backdrop = document.getElementById("settingsBackdrop");
    const closeBtn = document.getElementById("closeSettingsBtn");
    const gearBtn = document.getElementById("modelSettingsBtn");
    if (closeBtn && !closeBtn.dataset.v1123Styled) {
      closeBtn.dataset.v1123Styled = "1";
      closeBtn.innerHTML = "✕ Close";
      closeBtn.setAttribute("aria-label", "Close Model Settings");
    }
    if (backdrop && !backdrop.dataset.v1123CloseBound) {
      backdrop.dataset.v1123CloseBound = "1";
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.add("hidden");
      });
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !backdrop.classList.contains("hidden")) {
          backdrop.classList.add("hidden");
        }
      });
    }
    if (gearBtn && backdrop && !gearBtn.dataset.v1123ToggleBound) {
      gearBtn.dataset.v1123ToggleBound = "1";
      gearBtn.addEventListener("click", (e) => {
        if (!backdrop.classList.contains("hidden")) {
          e.stopImmediatePropagation();
          backdrop.classList.add("hidden");
        }
      }, true);
    }
  }
  setTimeout(wireEasyDrawerClose, 400);
  setTimeout(wireEasyDrawerClose, 1500);
  document.addEventListener("click", (e) => {
    if (e.target && e.target.closest("#meshBtn")) {
      requestAnimationFrame(positionMeshPopover);
      setTimeout(positionMeshPopover, 40);
    }
  }, true);
  window.addEventListener("resize", positionMeshPopover);

})();
