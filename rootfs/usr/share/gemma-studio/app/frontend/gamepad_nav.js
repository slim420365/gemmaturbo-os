/* Gemma Suite v12.3.4 — Intuitive Universal Controller Navigation & UI Scale Manager
 * Works on PC gaming handhelds, GemmaTurbo OS handhelds, Xbox, PlayStation,
 * Switch Pro, and any standard USB/Bluetooth PC controller via the W3C Gamepad API.
 *
 * Controls:
 *   D-Pad / Left Stick : 2D Spatial Navigation across buttons, cards, inputs & modals
 *   Right Stick        : Smooth scroll active chat / modal / panel
 *   A (Btn 0)          : Click / activate focused item (opens OS keyboard on text inputs)
 *   B (Btn 1)          : Back / close active modal or popover / blur input
 *   X (Btn 2)          : Focus chat prompt input
 *   Y (Btn 3)          : Open/toggle Devices & Mesh panel
 *   LB / RB (Btn 4/5)  : Switch tabs inside open modal or top Quick Controls bar
 *   Start (Btn 9)      : Toggle Settings menu
 *   Select (Btn 8)     : Show/hide bottom Controller Legend HUD
 */
(() => {
  if (window.__GemmaGamepadNavLoaded) return;
  window.__GemmaGamepadNavLoaded = true;

  /* ===== 1. Persistent UI Scale Preset (Auto / Compact / Standard / Handheld / TV) ===== */
  const SCALE_KEY = "gemma_ui_scale";
  function applyUiScale(mode) {
    const valid = ["auto", "compact", "standard", "handheld", "tv"];
    const val = valid.includes(mode) ? mode : "auto";
    if (val === "auto") {
      document.documentElement.removeAttribute("data-ui-scale");
    } else {
      document.documentElement.setAttribute("data-ui-scale", val);
    }
    try { localStorage.setItem(SCALE_KEY, val); } catch (_) {}
  }
  try {
    applyUiScale(localStorage.getItem(SCALE_KEY) || "auto");
  } catch (_) {}
  window.setGemmaUiScale = applyUiScale;

  function injectScaleControlIntoSettings() {
    const host =
      document.getElementById("gsV104SettingsMenu") ||
      document.getElementById("settingsBackdrop") ||
      document.querySelector(".settings-dropdown, .settings-panel, #settingsModal .modal-body");
    if (!host || document.getElementById("gemmaUiScaleWrap")) return;
    const wrap = document.createElement("div");
    wrap.id = "gemmaUiScaleWrap";
    wrap.style.cssText =
      "display:flex;align-items:center;justify-content:space-between;gap:8px;" +
      "padding:8px 10px;margin:6px 0;border-radius:8px;" +
      "background:rgba(15,23,42,0.72);border:1px solid rgba(148,163,184,0.22);font-size:12.5px;";
    const cur = (() => { try { return localStorage.getItem(SCALE_KEY) || "auto"; } catch (_) { return "auto"; } })();
    wrap.innerHTML =
      `<label for="gemmaUiScaleSelect" style="font-weight:600;color:#e2e8f0;white-space:nowrap;">🖥️ UI Scale</label>` +
      `<select id="gemmaUiScaleSelect" style="padding:4px 8px;border-radius:6px;background:#0f172a;color:#f8fafc;border:1px solid rgba(45,212,191,0.45);font-size:12px;">` +
      `<option value="auto"${cur === "auto" ? " selected" : ""}>Auto (Responsive)</option>` +
      `<option value="compact"${cur === "compact" ? " selected" : ""}>Compact (90%)</option>` +
      `<option value="standard"${cur === "standard" ? " selected" : ""}>Standard (100%)</option>` +
      `<option value="handheld"${cur === "handheld" ? " selected" : ""}>Handheld (112%)</option>` +
      `<option value="tv"${cur === "tv" ? " selected" : ""}>TV / Couch (124%)</option>` +
      `</select>`;
    host.appendChild(wrap);
    const sel = wrap.querySelector("#gemmaUiScaleSelect");
    if (sel) sel.addEventListener("change", () => applyUiScale(sel.value));
  }

  /* ===== 2. Controller Legend HUD ===== */
  let hudHiddenByUser = false;
  let hudEl = null;

  function ensureHud() {
    if (hudEl) return hudEl;
    hudEl = document.createElement("div");
    hudEl.id = "gemmaGamepadHud";
    hudEl.className = "visible";
    hudEl.innerHTML =
      `<span class="gp-key"><span class="gp-pill">D-Pad / LS</span> Move</span>` +
      `<span class="gp-key"><span class="gp-pill">A</span> Select</span>` +
      `<span class="gp-key"><span class="gp-pill">B</span> Back</span>` +
      `<span class="gp-key"><span class="gp-pill">X</span> Chat</span>` +
      `<span class="gp-key"><span class="gp-pill">Y</span> Devices</span>` +
      `<span class="gp-key"><span class="gp-pill">LB/RB</span> Tabs</span>` +
      `<span class="gp-key"><span class="gp-pill">RS</span> Scroll</span>` +
      `<span class="gp-key"><span class="gp-pill">Start</span> Settings</span>`;
    document.body.appendChild(hudEl);
    return hudEl;
  }

  let currentEl = null;

  function activateGamepadMode() {
    if (!document.body.classList.contains("gamepad-active")) {
      document.body.classList.add("gamepad-active");
    }
    const hud = ensureHud();
    if (!hudHiddenByUser) hud.classList.add("visible");
  }

  function deactivateGamepadMode() {
    document.body.classList.remove("gamepad-active");
    if (currentEl) {
      currentEl.classList.remove("gp-focus");
      currentEl = null;
    }
  }

  // Hide controller ring & HUD automatically when mouse or touch is used
  let lastMouseTs = 0;
  window.addEventListener("mousemove", () => {
    const now = performance.now();
    if (now - lastMouseTs > 120) {
      lastMouseTs = now;
      if (document.body.classList.contains("gamepad-active")) deactivateGamepadMode();
    }
  }, { passive: true });
  window.addEventListener("touchstart", () => {
    if (document.body.classList.contains("gamepad-active")) deactivateGamepadMode();
  }, { passive: true });

  /* ===== 3. Focusable Discovery & Modal Scoping ===== */
  const FOCUS_SELECTOR = [
    "button:not([disabled])",
    "a[href]",
    "input:not([disabled]):not([type='hidden'])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[role='button']:not([aria-disabled='true'])",
    "[tabindex]:not([tabindex='-1'])",
    ".quick-card",
    ".starter-card",
    ".conv-item",
    ".tab-btn"
  ].join(",");

  function isVisible(el) {
    if (!el || !el.isConnected) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || parseFloat(style.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 4 && r.height > 4;
  }

  function getActiveScope() {
    const openDialog = document.querySelector("dialog[open]");
    if (openDialog && isVisible(openDialog)) return openDialog;
    const modals = Array.from(
      document.querySelectorAll(".notif-drawer:not(.hidden), .drawer-backdrop:not(.hidden) .drawer, .boost-popover:not(.hidden), .modal:not(.hidden), .modal-overlay:not(.hidden), .modal-backdrop:not(.hidden), [role='dialog']:not(.hidden)")
    ).filter(isVisible);
    if (modals.length) return modals[modals.length - 1];
    return document.body;
  }

  function getFocusables() {
    const scope = getActiveScope();
    return Array.from(scope.querySelectorAll(FOCUS_SELECTOR)).filter(isVisible);
  }

  function setFocus(el) {
    if (!el) return;
    if (currentEl && currentEl !== el) currentEl.classList.remove("gp-focus");
    currentEl = el;
    currentEl.classList.add("gp-focus");
    try {
      currentEl.focus({ preventScroll: true });
    } catch (_) {}
    try {
      currentEl.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "nearest" });
    } catch (_) {}
  }

  /* ===== 4. 2D Spatial Navigation ===== */
  function moveFocus(dir) {
    const items = getFocusables();
    if (!items.length) return;
    if (!currentEl || !isVisible(currentEl) || !items.includes(currentEl)) {
      setFocus(items[0]);
      return;
    }
    const cur = currentEl.getBoundingClientRect();
    const cx = cur.left + cur.width / 2;
    const cy = cur.top + cur.height / 2;

    let best = null;
    let bestScore = Infinity;

    for (const el of items) {
      if (el === currentEl) continue;
      const r = el.getBoundingClientRect();
      const ex = r.left + r.width / 2;
      const ey = r.top + r.height / 2;
      const dx = ex - cx;
      const dy = ey - cy;

      if (dir === "right" && dx <= 4) continue;
      if (dir === "left" && dx >= -4) continue;
      if (dir === "down" && dy <= 4) continue;
      if (dir === "up" && dy >= -4) continue;

      const primary = (dir === "left" || dir === "right") ? Math.abs(dx) : Math.abs(dy);
      const secondary = (dir === "left" || dir === "right") ? Math.abs(dy) : Math.abs(dx);
      // Strongly prefer aligned elements in the same row/column
      const score = primary + secondary * 2.4;
      if (score < bestScore) {
        bestScore = score;
        best = el;
      }
    }
    if (best) setFocus(best);
  }

  /* ===== 5. Intuitive Action Handlers ===== */
  function clickOrActivate() {
    if (!currentEl || !isVisible(currentEl)) {
      const items = getFocusables();
      if (items.length) setFocus(items[0]);
      return;
    }
    const tag = currentEl.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
      currentEl.focus();
      if (tag === "INPUT" && (currentEl.type === "checkbox" || currentEl.type === "radio" || currentEl.type === "button" || currentEl.type === "submit")) {
        if (currentEl.disabled) return;
    try { currentEl.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true, cancelable:true})); } catch(_) {}
    try { currentEl.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true})); } catch(_) {}
    currentEl.click();
    try { currentEl.dispatchEvent(new MouseEvent('mouseup', {bubbles:true, cancelable:true})); } catch(_) {}
      }
      return;
    }
    if (currentEl.disabled) return;
    try { currentEl.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true, cancelable:true})); } catch(_) {}
    try { currentEl.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true})); } catch(_) {}
    currentEl.click();
    try { currentEl.dispatchEvent(new MouseEvent('mouseup', {bubbles:true, cancelable:true})); } catch(_) {}
  }

  function handleBack() {
    const active = document.activeElement;
    if (active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA")) {
      active.blur();
      return;
    }
    const scope = getActiveScope();
    if (scope !== document.body) {
      const closeBtn = scope.querySelector(".modal-close, .close-btn, [data-close], button[aria-label*='Close' i]");
      if (closeBtn && isVisible(closeBtn)) {
        closeBtn.click();
        currentEl = null;
        return;
      }
      if (scope.tagName === "DIALOG" && typeof scope.close === "function") {
        scope.close();
        currentEl = null;
        return;
      }
    }
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  }

  function focusChatInput() {
    const inp =
      document.getElementById("promptInput") ||
      document.getElementById("promptInput") ||
      document.querySelector("textarea#messageInput, textarea.composer-input, textarea");
    if (inp && isVisible(inp)) {
      setFocus(inp);
      inp.focus();
    }
  }

  function toggleDevicesPanel() {
    const btn =
      document.getElementById("meshBtn") ||
      document.getElementById("openDevicesHubBtn") ||
      document.querySelector("[data-tab='devices'], button[title*='Device' i], button[title*='Mesh' i]");
    if (btn && isVisible(btn)) btn.click();
  }

  function toggleSettingsMenu() {
    const btn =
      document.getElementById("gsV104SettingsBtn") ||
      document.querySelector("button[aria-label*='Settings' i], button[title*='Settings' i]");
    if (btn && isVisible(btn)) btn.click();
  }

  function cycleTabs(step) {
    const scope = getActiveScope();
    let tabs = Array.from(scope.querySelectorAll("[role='tab'], .tab-btn, .modal-tab, .qc-tab")).filter(isVisible);
    if (!tabs.length) {
      tabs = Array.from(document.querySelectorAll(".quick-controls-bar button, .qc-bar button")).filter(isVisible);
    }
    if (tabs.length < 2) return;
    let idx = tabs.findIndex((t) => t.classList.contains("active") || t.getAttribute("aria-selected") === "true");
    if (idx < 0) idx = 0;
    const next = tabs[(idx + step + tabs.length) % tabs.length];
    if (next) {
      next.click();
      setFocus(next);
    }
  }

  function scrollActiveContainer(dy) {
    const scope = getActiveScope();
    const candidates = [
      scope !== document.body ? scope : null,
      document.getElementById("chatViewport"),
      document.querySelector(".messages-container, .chat-messages, main"),
      document.scrollingElement,
    ].filter(Boolean);
    for (const c of candidates) {
      if (c.scrollHeight > c.clientHeight + 8) {
        c.scrollBy({ top: dy, behavior: "auto" });
        return;
      }
    }
  }

  /* ===== 6. 60fps Gamepad Polling Loop ===== */
  const prevButtons = new Map();
  let lastDir = null;
  let dirHeldSince = 0;
  let lastDirFire = 0;
  const DEADZONE = 0.42;
  const SCROLL_DEADZONE = 0.22;

  function pollGamepads() {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    const now = performance.now();

    for (let i = 0; i < pads.length; i++) {
      const gp = pads[i];
      if (!gp || !gp.connected) continue;

      const btns = gp.buttons || [];
      const axes = gp.axes || [];
      const pressed = (idx) => !!(btns[idx] && (btns[idx].pressed || btns[idx].value > 0.5));
      const keyBase = `${i}:`;

      const justPressed = (idx) => {
        const cur = pressed(idx);
        const was = !!prevButtons.get(keyBase + idx);
        prevButtons.set(keyBase + idx, cur);
        return cur && !was;
      };

      // Directional input (D-Pad 12-15 or Left Stick axes 0/1)
      let dir = null;
      if (pressed(12) || (axes[1] || 0) < -DEADZONE) dir = "up";
      else if (pressed(13) || (axes[1] || 0) > DEADZONE) dir = "down";
      else if (pressed(14) || (axes[0] || 0) < -DEADZONE) dir = "left";
      else if (pressed(15) || (axes[0] || 0) > DEADZONE) dir = "right";

      if (dir) {
        activateGamepadMode();
        if (dir !== lastDir) {
          lastDir = dir;
          dirHeldSince = now;
          lastDirFire = now;
          moveFocus(dir);
        } else {
          const delay = (now - dirHeldSince > 360) ? 125 : 360;
          if (now - lastDirFire >= delay) {
            lastDirFire = now;
            moveFocus(dir);
          }
        }
      } else if (lastDir) {
        lastDir = null;
      }

      // Right Stick Smooth Scroll (axes[3] vertical)
      const ry = axes[3] || 0;
      if (Math.abs(ry) > SCROLL_DEADZONE) {
        activateGamepadMode();
        scrollActiveContainer(ry * 22);
      }

      // Face & Shoulder Buttons
      if (justPressed(0)) { activateGamepadMode(); clickOrActivate(); }
      if (justPressed(1)) { activateGamepadMode(); handleBack(); }
      if (justPressed(2)) { activateGamepadMode(); focusChatInput(); }
      if (justPressed(3)) { activateGamepadMode(); toggleDevicesPanel(); }
      if (justPressed(4)) { activateGamepadMode(); cycleTabs(-1); }
      if (justPressed(5)) { activateGamepadMode(); cycleTabs(1); }
      if (justPressed(9)) { activateGamepadMode(); toggleSettingsMenu(); }
      if (justPressed(8)) {
        activateGamepadMode();
        hudHiddenByUser = !hudHiddenByUser;
        const h = ensureHud();
        h.classList.toggle("visible", !hudHiddenByUser);
      }
      // Track remaining buttons so state stays synced
      for (const extra of [6, 7, 10, 11]) justPressed(extra);
    }

    requestAnimationFrame(pollGamepads);
  }

  window.addEventListener("gamepadconnected", () => {
    activateGamepadMode();
  });

  document.addEventListener("DOMContentLoaded", () => {
    injectScaleControlIntoSettings();
    setTimeout(injectScaleControlIntoSettings, 1200);
    requestAnimationFrame(pollGamepads);
  });
})();
