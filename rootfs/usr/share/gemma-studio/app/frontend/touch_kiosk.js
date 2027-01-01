/* Gemma Studio v10.5.2 — OS-Neutral Touch & Game Mode Kiosk Runtime
 * Activates ONLY when:
 *   1. URL has ?kiosk=1 or ?touch=1 (set automatically by gemma_studio_app.py in Game Mode/Gamescope)
 *   2. localStorage.getItem("gemma_touch_kiosk") === "1"
 *   3. Device is a coarse-pointer touchscreen with compact viewport (< 1600px wide)
 * Standard desktop mouse/keyboard sessions stay 100% untouched.
 */
(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search || "");
  const forceOff = params.get("kiosk") === "0" || localStorage.getItem("gemma_touch_kiosk") === "0";
  const forceOn = params.get("kiosk") === "1" || params.get("touch") === "1" || localStorage.getItem("gemma_touch_kiosk") === "1";

  let autoTouch = false;
  try {
    const coarse = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
    const hasTouch = (navigator.maxTouchPoints || 0) > 0;
    autoTouch = Boolean(coarse && hasTouch && window.innerWidth <= 1600);
  } catch (_) {
    autoTouch = false;
  }

  const active = !forceOff && (forceOn || autoTouch);
  if (!active) return;

  const html = document.documentElement;
  html.setAttribute("data-touch-kiosk", "1");

  let activeInput = null;
  let shiftOn = false;
  let symOn = false;
  let kbdEl = null;

  const ALPHA_ROWS = [
    ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
    ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
    ["SHIFT", "z", "x", "c", "v", "b", "n", "m", "BACK"],
    ["123", "SPACE", ".", "?", "HIDE", "SEND"],
  ];

  const SYM_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["-", "/", ":", ";", "(", ")", "$", "&", "@", '"'],
    ["#", ",", "_", "!", "'", "=", "+", "*", "BACK"],
    ["ABC", "SPACE", ".", "?", "HIDE", "SEND"],
  ];

  function isTextTarget(el) {
    if (!el || !el.tagName) return false;
    const tag = el.tagName.toUpperCase();
    if (tag === "TEXTAREA") return !el.disabled && !el.readOnly;
    if (tag === "INPUT") {
      const t = (el.type || "text").toLowerCase();
      return ["text", "search", "url", "email", "password", "number"].includes(t) && !el.disabled && !el.readOnly;
    }
    return false;
  }

  function insertText(el, str) {
    if (!el) return;
    const start = typeof el.selectionStart === "number" ? el.selectionStart : el.value.length;
    const end = typeof el.selectionEnd === "number" ? el.selectionEnd : el.value.length;
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    const next = el.value.slice(0, start) + str + el.value.slice(end);
    if (setter) setter.call(el, next);
    else el.value = next;
    try { el.setSelectionRange(start + str.length, start + str.length); } catch (_) {}
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function backspace(el) {
    if (!el) return;
    const start = typeof el.selectionStart === "number" ? el.selectionStart : el.value.length;
    const end = typeof el.selectionEnd === "number" ? el.selectionEnd : el.value.length;
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (start !== end) {
      const next = el.value.slice(0, start) + el.value.slice(end);
      if (setter) setter.call(el, next);
      else el.value = next;
      try { el.setSelectionRange(start, start); } catch (_) {}
    } else if (start > 0) {
      const next = el.value.slice(0, start - 1) + el.value.slice(end);
      if (setter) setter.call(el, next);
      else el.value = next;
      try { el.setSelectionRange(start - 1, start - 1); } catch (_) {}
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function setKeyboardOpen(open) {
    html.setAttribute("data-tk-kbd", open ? "open" : "closed");
    if (open && activeInput) {
      try { activeInput.scrollIntoView({ block: "nearest", behavior: "smooth" }); } catch (_) {}
    }
  }

  function submitActive(el) {
    if (!el) return;
    const ev = new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true, cancelable: true });
    el.dispatchEvent(ev);
    const sendBtn = document.getElementById("sendBtn");
    if (sendBtn && el.tagName === "TEXTAREA" && el.id === "chatInput") {
      try { sendBtn.click(); } catch (_) {}
    }
    setKeyboardOpen(false);
  }

  function renderKeyboard() {
    if (!kbdEl) return;
    while (kbdEl.firstChild) kbdEl.removeChild(kbdEl.firstChild);
    const rows = symOn ? SYM_ROWS : ALPHA_ROWS;
    rows.forEach((row) => {
      const rEl = document.createElement("div");
      rEl.className = "tk-row";
      row.forEach((code) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "tk-key";
        let label = code;
        if (code === "SHIFT") {
          label = "⇧";
          b.classList.add("wide");
          if (shiftOn) b.classList.add("active");
        } else if (code === "BACK") {
          label = "⌫";
          b.classList.add("wide");
        } else if (code === "SPACE") {
          label = "Space";
          b.classList.add("space");
        } else if (code === "HIDE") {
          label = "▾";
          b.classList.add("wide");
        } else if (code === "SEND") {
          label = "Send";
          b.classList.add("wide", "accent");
        } else if (code === "123" || code === "ABC") {
          label = code;
          b.classList.add("wide");
        } else if (!symOn && shiftOn && code.length === 1) {
          label = code.toUpperCase();
        }
        b.textContent = label;
        b.addEventListener("pointerdown", (e) => {
          e.preventDefault();
          if (!activeInput) {
            activeInput = document.getElementById("promptInput") || document.querySelector("textarea, input[type='text']");
          }
          if (code === "SHIFT") {
            shiftOn = !shiftOn;
            renderKeyboard();
          } else if (code === "123") {
            symOn = true;
            renderKeyboard();
          } else if (code === "ABC") {
            symOn = false;
            renderKeyboard();
          } else if (code === "BACK") {
            backspace(activeInput);
          } else if (code === "SPACE") {
            insertText(activeInput, " ");
          } else if (code === "HIDE") {
            setKeyboardOpen(false);
          } else if (code === "SEND") {
            submitActive(activeInput);
          } else {
            const ch = !symOn && shiftOn ? code.toUpperCase() : code;
            insertText(activeInput, ch);
            if (!symOn && shiftOn) {
              shiftOn = false;
              renderKeyboard();
            }
          }
        });
        rEl.appendChild(b);
      });
      kbdEl.appendChild(rEl);
    });
  }

  function initUI() {
    if (document.getElementById("tkKeyboard")) return;

    // Auto-collapse sidebar on first kiosk load so chat/welcome fills the screen
    const sidebar = document.getElementById("sidebar");
    const collapseBtn = document.getElementById("sidebarCollapseBtn");
    if (sidebar && !sidebar.classList.contains("collapsed") && window.innerWidth < 1500) {
      if (collapseBtn) {
        try { collapseBtn.click(); } catch (_) {}
      }
    }

    kbdEl = document.createElement("div");
    kbdEl.id = "tkKeyboard";
    kbdEl.setAttribute("role", "group");
    kbdEl.setAttribute("aria-label", "Touch Keyboard");
    document.body.appendChild(kbdEl);
    renderKeyboard();

    const bar = document.createElement("div");
    bar.id = "tkFloatBar";

    const kbdBtn = document.createElement("button");
    kbdBtn.type = "button";
    kbdBtn.className = "tk-fab";
    kbdBtn.textContent = "⌨";
    kbdBtn.title = "Toggle Touch Keyboard";
    kbdBtn.addEventListener("click", () => {
      const open = html.getAttribute("data-tk-kbd") === "open";
      if (!open && !activeInput) {
        activeInput = document.getElementById("promptInput") || document.querySelector("textarea, input[type='text']");
      }
      setKeyboardOpen(!open);
    });

    const exitBtn = document.createElement("button");
    exitBtn.type = "button";
    exitBtn.className = "tk-fab";
    exitBtn.textContent = "Exit";
    exitBtn.title = "Exit Kiosk / Close Gemma Studio";
    let armed = false;
    let armTimer = null;
    exitBtn.addEventListener("click", () => {
      if (!armed) {
        armed = true;
        exitBtn.textContent = "Tap to Exit";
        clearTimeout(armTimer);
        armTimer = setTimeout(() => {
          armed = false;
          exitBtn.textContent = "Exit";
        }, 2800);
        return;
      }
      fetch("/api/system/shutdown", { method: "POST" }).catch(() => {});
      setTimeout(() => {
        try { window.close(); } catch (_) {}
      }, 250);
    });

    bar.appendChild(kbdBtn);
    bar.appendChild(exitBtn);
    document.body.appendChild(bar);

    document.addEventListener("focusin", (e) => {
      if (isTextTarget(e.target)) {
        activeInput = e.target;
        setKeyboardOpen(true);
      }
    });

    document.addEventListener("pointerdown", (e) => {
      if (isTextTarget(e.target)) {
        activeInput = e.target;
        setKeyboardOpen(true);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initUI, { once: true });
  } else {
    initUI();
  }
})();
