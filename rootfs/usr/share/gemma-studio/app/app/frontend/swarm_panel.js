/* Gemma Suite v10.5.2 — Swarm Mesh Mode Quick Chip & Pro Node-Contribution Trace */
(() => {
  function injectSwarmStyles() {
    if (document.getElementById("gsSwarmStyles")) return;
    const style = document.createElement("style");
    style.id = "gsSwarmStyles";
    style.textContent = `
      #gsSwarmTrace {
        display: none; margin: 6px 0; padding: 8px 12px; border-radius: 10px;
        background: rgba(14,165,233,0.08); border: 1px solid rgba(14,165,233,0.3);
        font-size: 11.5px; line-height: 1.35;
      }
      #gsSwarmTrace.visible { display: block; }
      #gsSwarmTrace .gs-sw-row {
        display: flex; justify-content: space-between; gap: 10px;
        padding: 3px 0; border-bottom: 1px dashed rgba(148,163,184,0.25);
      }
      #gsSwarmTrace .gs-sw-row:last-child { border-bottom: none; }
      #gsSwarmBtn.active { background: #0284c7; color: #fff; border-color: #0284c7; }
    `;
    document.head.appendChild(style);
  }

  async function previewSwarmPlan() {
    const trace = document.getElementById("gsSwarmTrace");
    if (!trace) return;
    trace.classList.add("visible");
    trace.textContent = "Planning specialist swarm...";
    try {
      const res = await fetch("/api/swarm/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: "Write a FastAPI endpoint and draft user notes with edge cases", preferred_mode: "swarm" }),
      }).then(r => r.json());
      const rows = (res.subtasks || []).map(t =>
        `<div class="gs-sw-row"><span><b>${t.id}</b> [${t.specialty}] &rarr; ${t.node} (${t.model})</span><span>${t.rtt_ms || 0} ms</span></div>`
      ).join("");
      trace.innerHTML = `<strong>Swarm Mode Trace:</strong> ${res.reason || "Ready"}${rows || "<div>No online specialist peers yet — falls back cleanly to local master.</div>"}`;
    } catch (_) {
      trace.textContent = "Swarm trace unavailable (backend offline).";
    }
  }

  function mount() {
    injectSwarmStyles();
    const balBar = document.getElementById("gsBalanceBar");
    if (!balBar || document.getElementById("gsSwarmBtn")) return;
    const btn = document.createElement("button");
    btn.id = "gsSwarmBtn";
    btn.type = "button";
    btn.className = "gs-ov-btn";
    btn.textContent = "Swarm";
    btn.title = "Split multi-part prompts across specialist mesh nodes and synthesize on master";
    btn.addEventListener("click", () => {
      const active = btn.classList.toggle("active");
      window.__gemmaSwarmMode = active ? "swarm" : "auto";
      if (active) previewSwarmPlan();
      else {
        const trace = document.getElementById("gsSwarmTrace");
        if (trace) trace.classList.remove("visible");
      }
    });
    const ovGroup = balBar.querySelector(".gs-ov-btn")?.parentNode;
    if (ovGroup) ovGroup.appendChild(btn);

    if (!document.getElementById("gsSwarmTrace")) {
      const trace = document.createElement("div");
      trace.id = "gsSwarmTrace";
      trace.setAttribute("data-pro-only", "true");
      balBar.parentNode?.insertBefore(trace, balBar.nextSibling);
    }
  }

  window.gemmaSwarm = {
    previewPlan: previewSwarmPlan,
    isActive: () => window.__gemmaSwarmMode === "swarm",
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 220);
})();
