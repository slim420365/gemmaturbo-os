/* Gemma Suite v10.5.2 — 5-Stop Compute Balance Slider, Per-Message Quick Override & Pro Transparency */
(() => {
  const DEFAULT_STOPS = [
    { id: "local_only", index: 0, label: "Local Only", short_label: "Local", cloud_pct: 0, plain_summary: "100% private on your devices. Nothing leaves your home network.", color: "#10b981" },
    { id: "local_first", index: 1, label: "Local First", short_label: "Mostly Local", cloud_pct: 25, plain_summary: "Uses your local cluster first; only asks Gemini for very large files or hard tasks.", color: "#3b82f6" },
    { id: "smart_hybrid", index: 2, label: "Smart Hybrid", short_label: "Hybrid", cloud_pct: 50, plain_summary: "Best default: fast local answers for everyday chats, Gemini for heavy reasoning or web.", color: "#8b5cf6" },
    { id: "gemini_first", index: 3, label: "Gemini First", short_label: "Mostly Gemini", cloud_pct: 75, plain_summary: "Uses Gemini for top quality; drops back to your local cluster for quick/offline chats.", color: "#f59e0b" },
    { id: "gemini_only", index: 4, label: "Gemini Only", short_label: "Gemini", cloud_pct: 100, plain_summary: "Always routes to Gemini cloud for maximum capability.", color: "#ef4444" },
  ];

  let state = { stop: "smart_hybrid", pro_transparency: false, override: "default", stops: DEFAULT_STOPS };

  function injectStyles() {
    if (document.getElementById("gsBalanceStyles")) return;
    const style = document.createElement("style");
    style.id = "gsBalanceStyles";
    style.textContent = `
      #gsBalanceBar {
        display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px;
        padding: 8px 12px; margin: 6px 0; border-radius: 10px;
        background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.28);
        font-size: 12px; line-height: 1.3;
      }
      #gsBalanceBar .gs-bal-slider { width: 145px; accent-color: #8b5cf6; cursor: pointer; }
      #gsBalanceBar .gs-bal-pill {
        padding: 2px 8px; border-radius: 999px; font-weight: 600; color: #fff; background: #8b5cf6;
      }
      #gsBalanceBar .gs-bal-desc { opacity: 0.85; max-width: 340px; }
      #gsBalanceBar .gs-ov-btn {
        border: 1px solid rgba(148,163,184,0.35); background: transparent; color: inherit;
        border-radius: 999px; padding: 2px 8px; font-size: 11px; cursor: pointer;
      }
      #gsBalanceBar .gs-ov-btn.active { background: #6366f1; color: #fff; border-color: #6366f1; }
      #gsBalanceWhy {
        width: 100%; padding: 5px 8px; border-radius: 7px; font-size: 11px;
        background: rgba(15,23,42,0.16); border: 1px dashed rgba(139,92,246,0.4); display: none;
      }
      #gsBalanceWhy.visible { display: block; }
    `;
    document.head.appendChild(style);
  }

  function currentStop() {
    return state.stops.find(s => s.id === state.stop) || state.stops[2];
  }

  async function savePrefs(payload) {
    try {
      const res = await fetch("/api/compute-balance", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(r => r.json());
      if (res && res.ok) {
        state.stop = res.stop;
        state.pro_transparency = !!res.pro_transparency;
        if (Array.isArray(res.stops)) state.stops = res.stops;
      }
    } catch (_) {}
    render();
  }

  async function refreshWhy(samplePrompt) {
    const whyEl = document.getElementById("gsBalanceWhy");
    if (!whyEl) return;
    if (!state.pro_transparency) {
      whyEl.classList.remove("visible");
      return;
    }
    try {
      const res = await fetch("/api/compute-balance/route", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: samplePrompt || "", override: state.override }),
      }).then(r => r.json());
      if (res && res.ok) {
        whyEl.textContent = `Why ${res.target.toUpperCase()}? ${res.reason} (${res.split_hint})`;
        whyEl.classList.add("visible");
      }
    } catch (_) {}
  }

  function render() {
    const bar = document.getElementById("gsBalanceBar");
    if (!bar) return;
    const info = currentStop();
    const slider = bar.querySelector("#gsBalanceSlider");
    const pill = bar.querySelector("#gsBalancePill");
    const desc = bar.querySelector("#gsBalanceDesc");
    const whyToggle = bar.querySelector("#gsWhyToggle");
    if (slider) slider.value = String(info.index);
    if (pill) {
      pill.textContent = info.label;
      pill.style.background = info.color || "#8b5cf6";
    }
    if (desc) desc.textContent = info.plain_summary;
    if (whyToggle) whyToggle.checked = !!state.pro_transparency;
    bar.querySelectorAll(".gs-ov-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.ov === state.override);
    });
    window.__gemmaBalanceOverride = state.override;
    refreshWhy();
  }

  async function mount() {
    injectStyles();
    if (document.getElementById("gsBalanceBar")) return;
    const anchor = document.getElementById("gsBeginnerBar") || document.body;
    const bar = document.createElement("div");
    bar.id = "gsBalanceBar";
    bar.innerHTML = `
      <strong style="white-space:nowrap;">Compute Balance</strong>
      <input id="gsBalanceSlider" class="gs-bal-slider" type="range" min="0" max="4" step="1" value="2" aria-label="Compute Balance Slider" />
      <span id="gsBalancePill" class="gs-bal-pill">Smart Hybrid</span>
      <span id="gsBalanceDesc" class="gs-bal-desc"></span>
      <span style="display:inline-flex;align-items:center;gap:4px;margin-left:auto;">
        <span style="opacity:0.75;">Next msg:</span>
        <button type="button" class="gs-ov-btn active" data-ov="default">Auto</button>
        <button type="button" class="gs-ov-btn" data-ov="local">Local</button>
        <button type="button" class="gs-ov-btn" data-ov="hybrid">Hybrid</button>
        <button type="button" class="gs-ov-btn" data-ov="gemini">Gemini</button>
      </span>
      <label data-pro-only="true" style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;">
        <input id="gsWhyToggle" type="checkbox" /> Why Hybrid?
      </label>
      <div id="gsBalanceWhy"></div>
    `;
    if (anchor === document.body) {
      anchor.insertBefore(bar, anchor.firstChild);
    } else if (anchor.parentNode) {
      anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    }

    bar.querySelector("#gsBalanceSlider").addEventListener("input", e => {
      const idx = parseInt(e.target.value, 10);
      const picked = state.stops[idx] || state.stops[2];
      state.stop = picked.id;
      render();
    });
    bar.querySelector("#gsBalanceSlider").addEventListener("change", e => {
      const idx = parseInt(e.target.value, 10);
      savePrefs({ index: idx });
    });
    bar.querySelectorAll(".gs-ov-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        state.override = btn.dataset.ov || "default";
        render();
      });
    });
    bar.querySelector("#gsWhyToggle").addEventListener("change", e => {
      savePrefs({ pro_transparency: !!e.target.checked });
    });

    try {
      const res = await fetch("/api/compute-balance").then(r => r.json());
      if (res && res.ok) {
        state.stop = res.stop || "smart_hybrid";
        state.pro_transparency = !!res.pro_transparency;
        if (Array.isArray(res.stops)) state.stops = res.stops;
      }
    } catch (_) {}
    render();
  }

  window.gemmaComputeBalance = {
    getOverride: () => state.override,
    resetOverride: () => { state.override = "default"; render(); },
    refreshWhy,
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 160);
})();
