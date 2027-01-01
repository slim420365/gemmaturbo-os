/* Gemma Suite v10.7.0 — Playwright Live Browser Settings Helper */
(function initPlaywrightHelperV107() {
  async function refreshStatus(el, btn) {
    try {
      const r = await fetch("/api/action-agent/playwright-status");
      if (!r.ok) return;
      const d = await r.json();
      el.textContent = d.installed ? "Ready (Headless Chromium active)" : (d.detail || "HTTP fallback active");
      if (btn) {
        btn.textContent = d.installed ? "Installed" : "Install Playwright";
        btn.disabled = !!d.installed;
      }
    } catch (_) {
      el.textContent = "Unable to check Playwright status";
    }
  }

  function injectCard() {
    if (document.getElementById("pwHelperCard")) return;
    const anchor = document.querySelector("#settingsModal .modal-body, #modelSettingsModal .modal-body, .settings-body");
    if (!anchor) return;
    const card = document.createElement("div");
    card.id = "pwHelperCard";
    card.className = "pw-helper-card";
    card.innerHTML =
      '<div class="pw-helper-row">' +
      '<strong>Live Browser Engine (Playwright — Level 2 Errands)</strong>' +
      '<button type="button" class="compact-btn" id="pwInstallBtn">Install Playwright</button>' +
      '</div>' +
      '<div class="muted" id="pwStatusText" style="font-size:11.5px;">Checking status...</div>';
    anchor.appendChild(card);
    const stEl = card.querySelector("#pwStatusText");
    const btn = card.querySelector("#pwInstallBtn");
    refreshStatus(stEl, btn);
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "Installing...";
      stEl.textContent = "Installing playwright + Chromium (may take 1-2 min)...";
      try {
        const r = await fetch("/api/action-agent/playwright-install", { method: "POST" });
        const d = await r.json();
        if (d.ok) {
          stEl.textContent = "Ready — Live JS page rendering enabled for Deep Agent!";
          btn.textContent = "Installed";
        } else {
          stEl.textContent = "Install failed: " + (d.error || "check terminal logs");
          btn.disabled = false;
          btn.textContent = "Retry Install";
        }
      } catch (e) {
        stEl.textContent = "Install error: " + e;
        btn.disabled = false;
        btn.textContent = "Retry Install";
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", injectCard);
  else injectCard();
  document.addEventListener("click", (e) => {
    if (e.target && e.target.closest("#modelSettingsBtn")) setTimeout(injectCard, 120);
  });
})();
