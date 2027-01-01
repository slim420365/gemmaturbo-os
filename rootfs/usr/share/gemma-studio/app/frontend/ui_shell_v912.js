/* Gemma Suite v10.5.2 — Unified Home Deck, Non-Overlapping Tools Menu & Global Toasts */
(() => {
  if (window.__GemmaUiShell912Loaded) return;
  window.__GemmaUiShell912Loaded = true;

  // --- Global Toast Feedback ---
  function ensureToastStack() {
    let s = document.getElementById("gsToastStack");
    if (!s) {
      s = document.createElement("div");
      s.id = "gsToastStack";
      s.setAttribute("aria-live", "polite");
      document.body.appendChild(s);
    }
    return s;
  }

  window.GemmaToast = function (message, type = "info", durationMs = 3600) {
    const stack = ensureToastStack();
    const icons = { ok: "✓", warn: "!", err: "✕", info: "i" };
    const t = document.createElement("div");
    t.className = `gs912-toast ${type}`;
    t.innerHTML = `<span style="font-weight:800;">${icons[type] || "i"}</span><span></span>`;
    t.lastChild.textContent = String(message || "");
    stack.appendChild(t);
    setTimeout(() => {
      t.style.opacity = "0";
      t.style.transition = "opacity 0.2s";
      setTimeout(() => t.remove(), 220);
    }, durationMs);
  };

  // --- Single Collapsible Tabbed Quick-Controls Deck ---
  const DECK_OPEN_KEY = "gemma_v912_deck_open";
  const DECK_TAB_KEY = "gemma_v912_deck_tab";

  function getDeckState() {
    const open = localStorage.getItem(DECK_OPEN_KEY) === "1"; // collapsed by default
    const tab = localStorage.getItem(DECK_TAB_KEY) || "pair";
    return { open, tab };
  }

  function setDeckState(open, tab) {
    const deck = document.getElementById("gsHomeDeck");
    if (!deck) return;
    deck.classList.toggle("open", !!open);
    localStorage.setItem(DECK_OPEN_KEY, open ? "1" : "0");
    if (tab) localStorage.setItem(DECK_TAB_KEY, tab);
    const activeTab = tab || localStorage.getItem(DECK_TAB_KEY) || "pair";
    const toggle = deck.querySelector(".gs912-deck-toggle");
    if (toggle) toggle.textContent = open ? "Quick Controls ▴" : "Quick Controls ▾";
    deck.querySelectorAll(".gs912-tab").forEach((b) => {
      b.classList.toggle("active", open && b.dataset.tab === activeTab);
    });
    deck.querySelectorAll(".gs912-pane").forEach((p) => {
      p.classList.toggle("active", p.dataset.pane === activeTab);
    });
  }

  function ensureHomeDeck() {
    let deck = document.getElementById("gsHomeDeck");
    if (deck) return deck;
    deck = document.createElement("section");
    deck.id = "gsHomeDeck";
    deck.setAttribute("aria-label", "Quick Controls");
    deck.innerHTML = `
      <div id="gsHomeDeckBar">
        <button type="button" class="gs912-deck-toggle" id="gsDeckToggleBtn">Quick Controls ▾</button>
        <div class="gs912-tabs" role="tablist">
          <button type="button" class="gs912-tab" data-tab="pair" role="tab">Pair &amp; Sync</button>
          <button type="button" class="gs912-tab" data-tab="compute" role="tab">Compute</button>
          <button type="button" class="gs912-tab" data-tab="swarm" role="tab">Swarm</button>
          <button type="button" class="gs912-tab" data-tab="telemetry" role="tab">Telemetry</button>
        </div>
        <div id="gsModeSeg" role="radiogroup" aria-label="Interface Complexity">
          <button type="button" class="gs9141-seg-btn" data-tier="beginner" title="Beginner: super simple, zero jargon, 4 Quick-Start Cards">Beginner</button>
          <button type="button" class="gs9141-seg-btn" data-tier="standard" title="Standard: clean everyday workspace">Standard</button>
          <button type="button" class="gs9141-seg-btn" data-tier="pro" title="Pro Mode: all dials, Swarm trace, telemetry &amp; eGPU controls">Pro</button>
        </div>
      </div>
      <div id="gsHomeDeckBody">
        <div class="gs912-pane" data-pane="pair" id="gsPanePair"></div>
        <div class="gs912-pane" data-pane="compute" id="gsPaneCompute"></div>
        <div class="gs912-pane" data-pane="swarm" id="gsPaneSwarm"></div>
        <div class="gs912-pane" data-pane="telemetry" id="gsPaneTelemetry"></div>
      </div>
    `;
    const topbar = document.querySelector("header.topbar") || document.querySelector(".topbar");
    if (topbar && topbar.parentNode) {
      topbar.parentNode.insertBefore(deck, topbar.nextSibling);
    } else {
      document.body.prepend(deck);
    }

    deck.querySelector("#gsDeckToggleBtn").addEventListener("click", () => {
      const st = getDeckState();
      setDeckState(!st.open, st.tab);
    });
    deck.querySelectorAll(".gs912-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        const st = getDeckState();
        const sameOpen = st.open && st.tab === btn.dataset.tab;
        setDeckState(!sameOpen, btn.dataset.tab);
      });
    });

    deck.querySelectorAll("#gsModeSeg .gs9141-seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyUiTier(btn.dataset.tier, true, true));
    });
    const st = getDeckState();
    setDeckState(st.open, st.tab);
    applyUiTier(getUiTier(), false, false);
    return deck;
  }

  function adoptWidgetsIntoDeck() {
    ensureHomeDeck();
    const mapping = [
      ["gsHomePairBar", "gsPanePair"],
      ["gsBalanceBar", "gsPaneCompute"],
      ["gsSwarmTrace", "gsPaneSwarm"],
      ["gsTelemetryPanel", "gsPaneTelemetry"],
    ];
    for (const [srcId, paneId] of mapping) {
      const el = document.getElementById(srcId);
      const pane = document.getElementById(paneId);
      if (el && pane && el.parentElement !== pane) {
        pane.appendChild(el);
      }
    }
    updateModeBadge();
  }


  const TIER_KEY = "gemma_ui_tier";
  const TIER_LABELS = { beginner: "Beginner", standard: "Standard", pro: "Pro" };
  const TIER_ALIASES = { kid: "beginner", basic: "standard", beginner: "beginner", standard: "standard", pro: "pro" };

  function getUiTier() {
    const saved = localStorage.getItem(TIER_KEY);
    if (saved && TIER_ALIASES[saved]) return TIER_ALIASES[saved];
    const oldMode = localStorage.getItem("gemma_ui_mode");
    return oldMode === "pro" ? "pro" : "standard";
  }

  function applyUiTier(tier, notify = false, syncBackend = false) {
    const t = TIER_ALIASES[tier] || "standard";
    localStorage.setItem(TIER_KEY, t);
    const simpleMode = t === "beginner";
    localStorage.setItem("gemma_ui_mode", simpleMode ? "simple" : "pro");
    document.body.classList.remove(
      "gemma-tier-kid", "gemma-tier-basic",
      "gemma-tier-beginner", "gemma-tier-standard", "gemma-tier-pro"
    );
    document.body.classList.add(`gemma-tier-${t}`);
    document.body.classList.toggle("gemma-simple-mode", simpleMode);

    document.querySelectorAll("#gsModeSeg .gs9141-seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tier === t);
      b.setAttribute("aria-checked", b.dataset.tier === t ? "true" : "false");
    });

    const modeSub = document.getElementById("gsMenuModeSub");
    if (modeSub) modeSub.textContent = `${TIER_LABELS[t]} → next`;

    const deck = document.getElementById("gsHomeDeck");
    if (deck) {
      if (t === "beginner") deck.classList.remove("open");
      if (t === "pro" && notify) deck.classList.add("open");
    }

    if (syncBackend) {
      if (typeof window.GemmaSetUiMode === "function") {
        window.GemmaSetUiMode(simpleMode ? "simple" : "pro");
      } else {
        fetch("/api/system/ui-mode", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode: simpleMode ? "simple" : "pro" }),
        }).catch(() => {});
      }
    }
    if (notify) {
      window.GemmaToast(`${TIER_LABELS[t]} active`, "info", 2000);
    }
  }

  window.GemmaSetUiTier = (t) => applyUiTier(t, true, true);

  function updateModeBadge() {
    applyUiTier(getUiTier(), false, false);
  }

  // --- Single Unified Bottom-Right Tools Hub Menu (Zero Corner Overlap) ---
  function ensureDock() {
    if (document.getElementById("gsDock")) return;
    const dock = document.createElement("div");
    dock.id = "gsDock";
    dock.innerHTML = `
      <div id="gsToolsMenu" role="menu" aria-label="Gemma Studio Tools">
        <div class="gs912-menu-hdr">Quick Tools</div>
        <button type="button" class="gs912-menu-item" id="gsMenuSyncBtn">
          <span>Account &amp; Google Sync</span><span class="gs912-menu-sub">OAuth</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuWizardBtn">
          <span>Setup Wizard</span><span class="gs912-menu-sub">Guided</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuDevicesBtn">
          <span>Devices &amp; Mesh Hub</span><span class="gs912-menu-sub">LAN</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuClosetBtn">
          <span>Closet Stack &amp; QR</span><span class="gs912-menu-sub">Pair</span>
        </button>
        <div class="gs912-menu-sep"></div>
        <div class="gs912-menu-hdr">Controls</div>
        <button type="button" class="gs912-menu-item" id="gsMenuModeBtn">
          <span>View Mode</span><span class="gs912-menu-sub" id="gsMenuModeSub">Switch to Pro</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuDeckBtn">
          <span>Toggle Quick Controls</span><span class="gs912-menu-sub">Top bar</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuUndockBtn">
          <span>Safe Undock eGPU</span><span class="gs912-menu-sub">VRAM</span>
        </button>
      </div>
      <button type="button" id="gsToolsHubBtn" aria-expanded="false" aria-controls="gsToolsMenu">
        <span class="gs912-dot"></span><span>Tools</span>
      </button>
    `;
    document.body.appendChild(dock);

    const btn = dock.querySelector("#gsToolsHubBtn");
    const menu = dock.querySelector("#gsToolsMenu");
    const closeMenu = () => { menu.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); };
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = menu.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      updateModeBadge();
    });
    document.addEventListener("click", (e) => {
      if (!dock.contains(e.target)) closeMenu();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeMenu();
    });

    const triggerClick = (selectors, fallbackMsg) => {
      closeMenu();
      for (const sel of selectors) {
        const el = document.querySelector(sel);
        if (el) { el.click(); return true; }
      }
      if (fallbackMsg) window.GemmaToast(fallbackMsg, "warn");
      return false;
    };

    const callOrClick = (fnName, selectors, fallbackMsg) => {
      closeMenu();
      if (typeof window[fnName] === "function") {
        window[fnName]();
        return true;
      }
      return triggerClick(selectors, fallbackMsg);
    };

    dock.querySelector("#gsMenuSyncBtn").addEventListener("click", () => {
      callOrClick("openGemmaAccountSync", ["#openAccountSyncBtn"], "Account & Sync menu is still loading…");
    });
    dock.querySelector("#gsMenuWizardBtn").addEventListener("click", () => {
      callOrClick("openGemmaSetupWizard", [], "Setup Wizard is still loading…");
    });
    dock.querySelector("#gsMenuDevicesBtn").addEventListener("click", () => {
      callOrClick("openGemmaDevicesHub", ["#openDevicesHubBtn"], "Devices Hub is still loading…");
    });
    dock.querySelector("#gsMenuClosetBtn").addEventListener("click", () => {
      callOrClick("openGemmaClosetDashboard", ["#gcLaunchBtn"], "Closet Stack dashboard is still loading…");
    });
    dock.querySelector("#gsMenuModeBtn").addEventListener("click", () => {
      const order = ["beginner", "standard", "pro"];
      const cur = getUiTier();
      const next = order[(order.indexOf(cur) + 1) % order.length];
      applyUiTier(next, true, true);
      closeMenu();
    });
    dock.querySelector("#gsMenuDeckBtn").addEventListener("click", () => {
      const st = getDeckState();
      setDeckState(!st.open, st.tab);
      closeMenu();
    });
    dock.querySelector("#gsMenuUndockBtn").addEventListener("click", async () => {
      closeMenu();
      window.GemmaToast("Unloading VRAM for safe eGPU undock…", "info", 2500);
      try {
        const res = await fetch("/api/egpu/safe-undock", { method: "POST" }).then((r) => r.json());
        if (res.safe_to_disconnect) window.GemmaToast("Safe to unplug eGPU now.", "ok", 4500);
        else window.GemmaToast("Check VRAM usage before unplugging.", "warn", 4500);
      } catch {
        window.GemmaToast("Could not verify VRAM unload.", "err", 4000);
      }
    });
  }


  // --- v10.5.2 Friendly 1-Click Quick-Start Cards (Zero-Instruction Onboarding) ---
  function ensureStarterCards() {
    const empty = document.getElementById("emptyState");
    if (!empty || document.getElementById("gsStarterCards")) return;
    const grid = document.createElement("div");
    grid.id = "gsStarterCards";
    grid.setAttribute("aria-label", "Quick Start Ideas");
    const items = [
      {
        title: "Make a 3D Part (STL)",
        desc: "Phone stand, clip, or box in millimeters — ready to print",
        prompt: "Design a 3D-printable phone stand in millimeters with a 65-degree tilt and a charging cable slot. Give clean OpenSCAD code.",
      },
      {
        title: "Explain Anything",
        desc: "Easy, fun step-by-step answers for school or curiosity",
        prompt: "Explain how black holes work like I'm 10, using a fun everyday example.",
      },
      {
        title: "Write or Fix Code",
        desc: "Build a simple game, script, or fix a bug right away",
        prompt: "Write a simple Python number-guessing game I can run right now, and explain how each part works.",
      },
      {
        title: "Summarize a File",
        desc: "Attach notes, PDFs, photos, or ZIPs for quick answers",
        prompt: "Summarize the file I attach in 5 simple bullet points.",
        attach: true,
      },
    ];
    for (const item of items) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gs914-card";
      btn.innerHTML = `<span class="gs914-card-title"></span><span class="gs914-card-desc"></span>`;
      btn.querySelector(".gs914-card-title").textContent = item.title;
      btn.querySelector(".gs914-card-desc").textContent = item.desc;
      btn.addEventListener("click", () => {
        const input = document.getElementById("promptInput");
        if (input) {
          input.value = item.prompt;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.focus();
        }
        if (item.attach) {
          window.GemmaToast("Click the paperclip to attach any file, then press Send!", "info", 3800);
        } else {
          window.GemmaToast("Ready! Edit it if you want, or press Enter to send.", "ok", 2600);
        }
      });
      grid.appendChild(btn);
    }
    const hint = document.createElement("div");
    hint.className = "gs914-simple-hint";
    hint.textContent = "Tip: You can type anything normally below — no special commands needed. Switch between Kid, Basic, and Pro Mode anytime at the top right.";
    empty.appendChild(grid);
    empty.appendChild(hint);
  }

  function init() {
    ensureToastStack();
    ensureHomeDeck();
    ensureDock();
    ensureStarterCards();
    adoptWidgetsIntoDeck();

    // Lightweight bounded check for late-mounting widgets (exits immediately once all 4 are docked)
    let tries = 0;
    const allDocked = () =>
      ["gsHomePairBar", "gsBalanceBar", "gsSwarmTrace", "gsTelemetryPanel"].every((id) => {
        const el = document.getElementById(id);
        return el && el.closest("#gsHomeDeckBody");
      });
    const timer = setInterval(() => {
      adoptWidgetsIntoDeck();
      if (allDocked() || ++tries >= 16) clearInterval(timer);
    }, 250);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else setTimeout(init, 60);
})();

/* === Gemma Suite v10.5.2 — Redundant Button Cleanup & Unified Fleet Hub === */
(function () {
  if (window.__gsV1030DedupeInit) return;
  window.__gsV1030DedupeInit = true;

  function normLabel(el) {
    return (el.getAttribute("aria-label") || el.getAttribute("title") || el.textContent || "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
  }

  function dedupeActionButtons() {
    // 1. Inside each discrete toolbar / menu / modal-footer container, hide exact duplicate action buttons
    var scopes = document.querySelectorAll(".topbar, header, nav, .menu-list, .dropdown-menu, .tools-grid, #gsHomeDeck, .sidebar-footer");
    scopes.forEach(function (scope) {
      var seen = Object.create(null);
      var buttons = scope.querySelectorAll("button, a.btn, a[role='button']");
      buttons.forEach(function (btn) {
        if (btn.classList.contains("gs-deduped-hidden")) return;
        // Skip close (×) buttons, filter pills with distinct data attrs, and segmented controls
        var lbl = normLabel(btn);
        if (!lbl || lbl === "×" || lbl === "x" || lbl === "close" || lbl === "cancel") return;
        if (btn.closest(".modal-card") || btn.classList.contains("agent-seg")) return;
        var key = lbl + "|" + (btn.getAttribute("data-action") || btn.getAttribute("data-tab") || btn.getAttribute("href") || "");
        if (seen[key]) {
          // Keep the first visible/primary button; softly hide the redundant duplicate
          btn.classList.add("gs-deduped-hidden");
          btn.setAttribute("data-gs-deduped", "true");
        } else {
          seen[key] = true;
        }
      });
    });

    // 2. Visually badge the primary Fleet Rack trigger so users always have one obvious home for nodes/USB/mesh
    var rackBtn = document.querySelector("#fleetRackBtn, [data-panel='fleet-rack'], [data-open='fleet-rack']");
    if (rackBtn) {
      rackBtn.setAttribute("data-fleet-unified", "1");
      if (!rackBtn.getAttribute("title")) {
        rackBtn.setAttribute("title", "Unified Fleet Rack: Mesh Nodes, Devices, Cluster & USB Links");
      }
    }
  }

  function runCleanup() {
    try {
      dedupeActionButtons();
    } catch (_e) {
      // Never break app startup
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      runCleanup();
      setTimeout(runCleanup, 600);
      setTimeout(runCleanup, 1800);
    });
  } else {
    runCleanup();
    setTimeout(runCleanup, 600);
  }
})();


/* === v10.5.2: Universal One-Click Copy (Responses, Thoughts, Tools, User Messages) === */
(() => {
  if (window.__GemmaCopyControlsLoaded) return;
  window.__GemmaCopyControlsLoaded = true;

  async function copyTextSafe(text) {
    const value = String(text ?? "");
    if (!value) return false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
        return true;
      }
    } catch (_) {}
    try {
      const ta = document.createElement("textarea");
      ta.value = value;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (_) {
      return false;
    }
  }
  window.GemmaCopyText = copyTextSafe;

  function makeCopyButton(label, getText, title) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "gs-copy-btn";
    btn.textContent = label;
    btn.title = title || label;
    btn.addEventListener("click", async (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const ok = await copyTextSafe(getText());
      if (ok) {
        const orig = btn.textContent;
        btn.textContent = "Copied ✓";
        btn.classList.add("copied");
        if (window.GemmaToast) window.GemmaToast(`${label} copied`, "ok", 1800);
        setTimeout(() => {
          btn.textContent = orig;
          btn.classList.remove("copied");
        }, 1600);
      } else if (window.GemmaToast) {
        window.GemmaToast("Copy failed — select text and press Ctrl+C", "error", 2400);
      }
    });
    return btn;
  }

  function enhanceCopyControls(root = document) {
    root.querySelectorAll(".thinking-box").forEach((box) => {
      const summary = box.querySelector(":scope > summary");
      const content = box.querySelector(".thinking-content");
      if (summary && content && !summary.querySelector(".gs-copy-btn")) {
        summary.appendChild(
          makeCopyButton("Copy Thought", () => content.innerText || content.textContent || "", "Copy thinking trace")
        );
      }
    });

    root.querySelectorAll(".tool-card").forEach((card) => {
      const summary = card.querySelector(":scope > summary");
      const detail = card.querySelector(".tool-detail");
      if (summary && detail && !summary.querySelector(".gs-copy-btn")) {
        summary.appendChild(
          makeCopyButton("Copy Tool", () => `${summary.childNodes[0]?.textContent?.trim() || "Tool"}\n${detail.innerText || detail.textContent || ""}`, "Copy tool args and result")
        );
      }
    });

    root.querySelectorAll(".msg-row.assistant .msg-bubble").forEach((bubble) => {
      const mdBody = bubble.querySelector(":scope > .md-body");
      if (!mdBody || bubble.querySelector(":scope > .gs-msg-copy-bar")) return;
      const bar = document.createElement("div");
      bar.className = "gs-msg-copy-bar";
      bar.appendChild(
        makeCopyButton("Copy Response", () => mdBody.innerText || mdBody.textContent || "", "Copy generated response")
      );
      if (bubble.querySelector(".thinking-box, .tool-card")) {
        bar.appendChild(
          makeCopyButton("Copy All", () => {
            const parts = [];
            bubble.querySelectorAll(".thinking-content").forEach((el) => parts.push("=== Thinking ===\n" + (el.innerText || el.textContent || "")));
            bubble.querySelectorAll(".tool-card").forEach((card) => {
              const s = card.querySelector("summary")?.childNodes[0]?.textContent?.trim() || "Tool";
              const d = card.querySelector(".tool-detail");
              if (d) parts.push(`=== ${s} ===\n` + (d.innerText || d.textContent || ""));
            });
            parts.push("=== Response ===\n" + (mdBody.innerText || mdBody.textContent || ""));
            return parts.join("\n\n");
          }, "Copy thought trace, tool output, and response")
        );
      }
      bubble.appendChild(bar);
    });

    root.querySelectorAll(".msg-row.user .msg-bubble").forEach((bubble) => {
      if (bubble.querySelector(":scope > .gs-msg-copy-bar")) return;
      const bar = document.createElement("div");
      bar.className = "gs-msg-copy-bar";
      bar.appendChild(
        makeCopyButton("Copy", () => {
          const clone = bubble.cloneNode(true);
          clone.querySelectorAll(".gs-msg-copy-bar").forEach((el) => el.remove());
          return (clone.innerText || clone.textContent || "").trim();
        }, "Copy prompt message")
      );
      bubble.appendChild(bar);
    });
  }

  function startObserver() {
    enhanceCopyControls(document);
    let scheduled = false;
    const obs = new MutationObserver(() => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        enhanceCopyControls(document);
      });
    });
    obs.observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startObserver);
  } else {
    startObserver();
  }
})();


/* === v10.5.2: Single-Open-Menu Manager, Unified Mesh & Consolidated Settings Menu === */
(() => {
  if (window.__GemmaV104ShellLoaded) return;
  window.__GemmaV104ShellLoaded = true;

  const EXCLUSIVE_PANELS = [
    "boostPopover",
    "autoEscalatePopover",
    "meshPopover",
    "liveTuneBar",
    "notifDrawer",
    "gsV104SettingsMenu",
    "fleetRackDrawer",
  ];

  function closeAllExcept(keepId) {
    EXCLUSIVE_PANELS.forEach((id) => {
      if (id === keepId) return;
      const el = document.getElementById(id);
      if (!el) return;
      if (id === "fleetRackDrawer") {
        el.classList.remove("open");
      } else {
        el.classList.add("hidden");
      }
    });
  }
  window.GemmaCloseAllPopovers = closeAllExcept;

  const TRIGGERS = {
    quickBoostBtn: "boostPopover",
    autoEscalateBtn: "autoEscalatePopover",
    meshBtn: "meshPopover",
    quickTuneBtn: "liveTuneBar",
    notifBellBtn: "notifDrawer",
    gsV104SettingsBtn: "gsV104SettingsMenu",
  };

  function hideRedundantBars() {
    // 1. Hide redundant duplicate top-row links (Devices & Bench, Account & Sync, Setup Wizard, mystery 4-squares grid)
    //    and duplicate bottom strip (Quick Controls, Pair & Sync, Compute, Swarm, Telemetry)
    const hidePhrases = new Set(["devices & bench", "account & sync", "setup wizard", "pair & sync", "quick controls"]);
    document.querySelectorAll("div, nav, section, header").forEach((box) => {
      if (box.closest("#gsV104SettingsMenu, #meshPopover, #notifDrawer, .modal, .drawer")) return;
      const children = Array.from(box.children).filter((c) => c.tagName === "BUTTON" || c.tagName === "A");
      if (children.length < 3 || children.length > 7) return;
      const texts = children.map((c) => (c.textContent || "").replace(/[▾▼]/g, "").trim().toLowerCase());
      const matchCount = texts.filter((t) => hidePhrases.has(t)).length;
      if (matchCount >= 2 && box.offsetHeight < 70) {
        box.classList.add("v104-hidden-redundant");
      }
    });

    // 2. Collapse duplicate purple spiderweb Mesh pill so ONLY the single live Mesh button remains
    document.querySelectorAll("button").forEach((btn) => {
      if (btn.id === "meshBtn" || btn.closest("#meshPopover, #gsV104SettingsMenu")) return;
      const txt = (btn.textContent || "").trim().toLowerCase();
      if (txt === "mesh" && btn.getBoundingClientRect().top < 140) {
        btn.classList.add("v104-hidden-redundant");
      }
    });
  }

  function injectSetupGuides() {
    // Auto-Escalate Gemini API setup instructions
    const autoPop = document.getElementById("autoEscalatePopover");
    if (autoPop && !autoPop.querySelector(".gs-v104-guide")) {
      const det = document.createElement("details");
      det.className = "gs-v104-guide";
      det.innerHTML =
        "<summary>How to set up Gemini Auto-Escalate</summary>" +
        "<ol>" +
        "<li>Open <strong>Settings ⚙ → Account &amp; Sync</strong>.</li>" +
        "<li>Create a free or paid key in Google AI Studio.</li>" +
        "<li>Paste the key into the API Vault and click <strong>Save</strong>.</li>" +
        "<li>Pick a slider level (1–3) above; level 0 stays 100% local.</li>" +
        "</ol>";
      autoPop.appendChild(det);
    }

    // Mesh / Fleet Rack button + external setup guide inside unified Mesh menu
    const meshPop = document.getElementById("meshPopover");
    if (meshPop && !meshPop.querySelector(".gs-v104-mesh-rack-btn")) {
      const rackBtn = document.createElement("button");
      rackBtn.type = "button";
      rackBtn.className = "gs-v104-item gs-v104-mesh-rack-btn";
      rackBtn.textContent = "Open Fleet Rack & USB Hub →";
      rackBtn.addEventListener("click", () => {
        if (window.GemmaOpenFleetRack) window.GemmaOpenFleetRack();
      });
      meshPop.appendChild(rackBtn);

      const det = document.createElement("details");
      det.className = "gs-v104-guide";
      det.innerHTML =
        "<summary>How to connect another device (LAN / USB / APK)</summary>" +
        "<ol>" +
        "<li><strong>Same Wi-Fi:</strong> Run the node agent on the other PC or install the Android Companion APK and scan the QR code.</li>" +
        "<li><strong>Firewall (Linux/Fedora):</strong> Allow port <code>8420</code> (Studio) and <code>8788</code> (fallback) if discovery misses a node.</li>" +
        "<li><strong>Away from home:</strong> Install Tailscale on both devices, sign in to the same tailnet, and paste the Tailscale IP in <strong>+ Add Node</strong>.</li>" +
        "</ol>";
      meshPop.appendChild(det);
    }
  }

  function clickOriginalByText(regex) {
    const btns = Array.from(document.querySelectorAll("button, a")).filter(
      (b) => !b.closest("#gsV104SettingsMenu") && regex.test((b.textContent || "").trim())
    );
    if (btns[0]) {
      closeAllExcept(null);
      btns[0].click();
      return true;
    }
    return false;
  }

  function buildConsolidatedSettings() {
    if (document.getElementById("gsV104SettingsBtn")) return;
    const anchor = document.getElementById("notifBellBtn") || document.getElementById("meshBtn");
    if (!anchor || !anchor.parentElement) return;

    const btn = document.createElement("button");
    btn.id = "gsV104SettingsBtn";
    btn.type = "button";
    btn.title = "Settings, Devices, Account, Apps & Setup Wizard";
    btn.textContent = "⚙ Settings";
    anchor.parentElement.insertBefore(btn, anchor);

    const menu = document.createElement("div");
    menu.id = "gsV104SettingsMenu";
    menu.className = "hidden";
    menu.innerHTML =
      '<div class="gs-v104-menu-head"><span>Gemma Studio Settings</span>' +
      '<button type="button" class="gs-copy-btn" id="gsV104SettingsClose">×</button></div>';

    const items = [
      ["Devices & Bench", () => clickOriginalByText(/^devices\s*&\s*bench$/i)],
      ["Account & Sync (API Vault)", () => clickOriginalByText(/^account\s*&\s*sync$/i)],
      ["Apps & Tools Launcher", () => clickOriginalByText(/apps\s*&\s*tools/i) || clickOriginalByText(/^tools$/i)],
      ["Setup Wizard", () => clickOriginalByText(/^setup\s*wizard$/i)],
      ["Open Fleet Rack & USB Hub", () => window.GemmaOpenFleetRack && window.GemmaOpenFleetRack()],
      ["Model & App Settings", () => document.getElementById("modelSettingsBtn")?.click()],
      ["Toggle Quick Controls Bar", () => { const d = document.getElementById("gsHomeDeck"); if (d) d.classList.toggle("gs-deck-user-open"); }],
      ["Light / Dark Theme Toggle", () => document.getElementById("themeModeBtn")?.click()],
    ];
    items.forEach(([label, action]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-v104-item";
      b.textContent = label;
      b.addEventListener("click", () => {
        closeAllExcept(null);
        action();
      });
      menu.appendChild(b);
    });

    const guide = document.createElement("details");
    guide.className = "gs-v104-guide";
    guide.innerHTML =
      "<summary>External Setup Quick Guide</summary>" +
      "<ol>" +
      "<li><strong>Fedora / Linux startup:</strong> Ensure Ollama is running (<code>systemctl status ollama</code>).</li>" +
      "<li><strong>Android APK:</strong> Pair over LAN using the QR code inside <strong>Mesh</strong>.</li>" +
      "<li><strong>Updates:</strong> Open <code>/updater</code> for one-click verified upgrades.</li>" +
      "</ol>";
    menu.appendChild(guide);

    document.body.appendChild(menu);

    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const willOpen = menu.classList.contains("hidden");
      closeAllExcept(willOpen ? "gsV104SettingsMenu" : null);
      if (willOpen) menu.classList.remove("hidden");
    });
    menu.querySelector("#gsV104SettingsClose")?.addEventListener("click", () => menu.classList.add("hidden"));
  }

  function wireExclusivePopovers() {
    Object.entries(TRIGGERS).forEach(([triggerId, panelId]) => {
      if (triggerId === "gsV104SettingsBtn") return;
      const trg = document.getElementById(triggerId);
      if (!trg || trg.dataset.v104Bound) return;
      trg.dataset.v104Bound = "1";
      trg.addEventListener(
        "click",
        () => {
          closeAllExcept(panelId);
        },
        true
      );
    });

    // Global Escape & outside-click close
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeAllExcept(null);
    });
    document.addEventListener("click", (ev) => {
      const target = ev.target;
      if (!(target instanceof Element)) return;
      if (
        EXCLUSIVE_PANELS.some((id) => target.closest("#" + id)) ||
        Object.keys(TRIGGERS).some((id) => target.closest("#" + id))
      ) {
        return;
      }
      closeAllExcept(null);
    });
  }

  function initV104() {
    hideRedundantBars();
    injectSetupGuides();
    buildConsolidatedSettings();
    wireExclusivePopovers();
    // Re-run once after dynamic home/shell scripts mount
    setTimeout(() => {
      hideRedundantBars();
      injectSetupGuides();
      wireExclusivePopovers();
    }, 350);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initV104);
  } else {
    initV104();
  }
})();
