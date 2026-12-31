/* Gemma Suite v10.5.2 — Smart Task Launcher, Per-Model Fast/Normal/Accurate Profiles & Balanced Auto-Calibrate */
(() => {
  if (window.__GemmaSmartPicker105Loaded) return;
  window.__GemmaSmartPicker105Loaded = true;

  const TASKS = [
    ["chat", "Quick Chat"],
    ["code", "Build App / Code"],
    ["cad", "3D CAD / OpenSCAD"],
    ["docs", "PDF / Research"],
    ["writing", "Writing & Editing"],
    ["agent", "DeepAgent"],
  ];

  let activeTask = "chat";
  let activeProfile = "normal";
  let lastRec = null;

  function setVal(id, value) {
    const el = document.getElementById(id);
    if (!el || value === undefined || value === null) return;
    el.value = String(value);
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function applyTuningObject(t, modelName) {
    if (modelName) {
      const sel = document.getElementById("modelSelect");
      if (sel && Array.from(sel.options).some((o) => o.value === modelName)) {
        sel.value = modelName;
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
    if (!t) return;
    setVal("tuneCtxSelect", t.num_ctx);
    setVal("tuneThreads", t.num_thread);
    setVal("tuneBatch", t.num_batch);
    setVal("tuneTemp", t.temperature);
    setVal("tuneRepeat", t.repeat_penalty);
    setVal("tuneMaxTok", t.num_predict);
    setVal("tuneKeepAlive", t.keep_alive);
    setVal("tuneComputeMode", t.compute_mode);
  }

  async function refreshRecommendation(container) {
    try {
      const res = await fetch(`/api/models/smart-recommend?task=${encodeURIComponent(activeTask)}&profile=${encodeURIComponent(activeProfile)}`);
      if (!res.ok) return;
      lastRec = await res.json();
      renderRecommendation(container, lastRec);
    } catch (_) {}
  }

  function renderRecommendation(container, rec) {
    const card = container.querySelector(".gs-sl-card");
    const meta = container.querySelector(".gs-sl-meta");
    if (!card || !meta || !rec) return;
    const best = rec.recommended;
    const t = rec.tuning || {};
    card.innerHTML = "";

    const info = document.createElement("div");
    info.innerHTML = best
      ? `<strong>${best.name}</strong> <span class="gs-model-badge ${best.fit_level}">${best.role} · ${best.est_ram_gb} GB</span>`
      : `<strong>No local model found</strong> <span class="gs-model-badge warn">Pull ${rec.pull_suggestion}</span>`;
    card.appendChild(info);

    const profs = document.createElement("div");
    profs.className = "gs-sl-profiles";
    ["fast", "normal", "accurate"].forEach((mode) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = mode[0].toUpperCase() + mode.slice(1);
      if (mode === activeProfile) b.classList.add("active");
      b.addEventListener("click", () => {
        activeProfile = mode;
        refreshRecommendation(container);
      });
      profs.appendChild(b);
    });
    card.appendChild(profs);

    const applyBtn = document.createElement("button");
    applyBtn.type = "button";
    applyBtn.className = "gs-sl-apply";
    applyBtn.textContent = "Apply & Start";
    applyBtn.addEventListener("click", () => {
      applyTuningObject(t, best ? best.name : null);
      if (window.GemmaToast) {
        window.GemmaToast(
          `Applied ${best ? best.name : "tuning"} (${activeProfile.toUpperCase()} · ${t.num_ctx} ctx · temp ${t.temperature})`,
          "ok",
          2600
        );
      }
      document.getElementById("promptInput")?.focus();
    });
    card.appendChild(applyBtn);

    meta.textContent = `${rec.reason}  →  ${t.num_ctx || 8192} ctx · ${t.num_thread || 2} thr · batch ${t.num_batch || 256} · temp ${t.temperature ?? 0.45} · keep-alive ${t.keep_alive || "15m"}`;
  }

  function mountSmartLauncher() {
    if (document.getElementById("gsSmartLauncher")) return;
    const composer = document.getElementById("promptInput")?.closest("form, .composer, .input-wrap") || document.querySelector(".composer");
    if (!composer || !composer.parentElement) return;

    const wrap = document.createElement("div");
    wrap.id = "gsSmartLauncher";
    wrap.innerHTML =
      '<div class="gs-sl-head"><span>What are you working on? <small style="opacity:.7;font-weight:500;">(auto-suggests model &amp; hardware-balanced tuning)</small></span>' +
      '<button type="button" class="gs-copy-btn" id="gsSmartLauncherToggle">Hide</button></div>' +
      '<div class="gs-sl-chips"></div>' +
      '<div class="gs-sl-card"></div>' +
      '<div class="gs-sl-meta">Checking local hardware and installed models…</div>';

    const chips = wrap.querySelector(".gs-sl-chips");
    TASKS.forEach(([id, label]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-sl-chip" + (id === activeTask ? " active" : "");
      b.textContent = label;
      b.addEventListener("click", () => {
        activeTask = id;
        chips.querySelectorAll(".gs-sl-chip").forEach((c) => c.classList.remove("active"));
        b.classList.add("active");
        refreshRecommendation(wrap);
      });
      chips.appendChild(b);
    });

    wrap.querySelector("#gsSmartLauncherToggle")?.addEventListener("click", (ev) => {
      const bodyEls = [chips, wrap.querySelector(".gs-sl-card"), wrap.querySelector(".gs-sl-meta")];
      const hiding = chips.style.display !== "none";
      bodyEls.forEach((el) => { if (el) el.style.display = hiding ? "none" : ""; });
      ev.currentTarget.textContent = hiding ? "Show" : "Hide";
    });

    composer.parentElement.insertBefore(wrap, composer);
    refreshRecommendation(wrap);
  }

  function enhanceCalibrateBalanced() {
    const btn = document.getElementById("tuneCalibrateBtn");
    if (!btn || btn.dataset.v105Bound) return;
    btn.dataset.v105Bound = "1";
    btn.textContent = "Auto-Calibrate HW (Balanced)";
    btn.title = "Balances context, threads, batch & keep-alive to ~70% RAM headroom so your PC stays snappy";
    btn.addEventListener(
      "click",
      async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        try {
          const res = await fetch("/api/hardware/calibrate-balanced", { method: "POST" });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();
          applyTuningObject(data.settings, null);
          if (window.GemmaToast) window.GemmaToast(data.summary, "ok", 3200);
        } catch (err) {
          if (window.GemmaToast) window.GemmaToast("Balanced calibrate failed — check backend", "error", 2400);
        }
      },
      true
    );
  }

  function initV105() {
    mountSmartLauncher();
    enhanceCalibrateBalanced();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initV105);
  } else {
    initV105();
  }
})();
