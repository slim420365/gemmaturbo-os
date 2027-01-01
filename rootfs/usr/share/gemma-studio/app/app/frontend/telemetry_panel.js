/* Gemma Suite v10.5.2 — Pro Mode Token & Cache Meter + Workload Dispersal Attribution */
(() => {
  function injectStyles() {
    if (document.getElementById("gsTelemetryStyles")) return;
    const style = document.createElement("style");
    style.id = "gsTelemetryStyles";
    style.textContent = `
      #gsTelemetryPanel {
        margin: 6px 0; padding: 10px 12px; border-radius: 10px;
        background: rgba(16,185,129,0.07); border: 1px solid rgba(16,185,129,0.28);
        font-size: 11.5px; line-height: 1.35;
      }
      #gsTelemetryPanel .gs-tm-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
      #gsTelemetryPanel .gs-tm-kpi { font-weight: 600; }
      #gsTelemetryPanel .gs-disp-bar {
        height: 6px; border-radius: 999px; background: rgba(148,163,184,0.25); overflow: hidden; margin-top: 3px;
      }
      #gsTelemetryPanel .gs-disp-fill { height: 100%; background: #10b981; border-radius: 999px; }
      #gsTelemetryPanel .gs-disp-item { margin-top: 5px; }
    `;
    document.head.appendChild(style);
  }

  async function refresh() {
    const el = document.getElementById("gsTelemetryPanel");
    if (!el) return;
    try {
      const [tm, dp] = await Promise.all([
        fetch("/api/tokens/metrics").then(r => r.json()),
        fetch("/api/workload/dispersal").then(r => r.json()),
      ]);
      const nodeRows = (dp.nodes || []).slice(0, 5).map(n => `
        <div class="gs-disp-item">
          <div style="display:flex;justify-content:space-between;">
            <span><b>${n.node}</b> &middot; ${(n.models || []).join(", ")} [${(n.specialties || []).join("/")}]</span>
            <span>${n.share_pct}% (${n.tasks} tasks &middot; ${n.avg_latency_ms} ms)</span>
          </div>
          <div class="gs-disp-bar"><div class="gs-disp-fill" style="width:${Math.min(100, n.share_pct)}%"></div></div>
        </div>
      `).join("");
      const recent = (dp.recent || []).slice(0, 4).map(r =>
        `<div style="opacity:0.85;">&bull; <b>${r.node}</b> (${r.model}) &rarr; ${r.task_label} <i>[${r.specialty}, ${r.latency_ms} ms]</i></div>`
      ).join("");
      el.innerHTML = `
        <div class="gs-tm-row">
          <span class="gs-tm-kpi">Token &amp; Cache Meter</span>
          <span>Saved: <b>${tm.total_saved_tokens || 0}</b> tok</span>
          <span>Cache Hit: <b>${tm.cache_hit_rate_pct || 0}%</b></span>
          <span>Cloud Avoided: <b>${tm.cloud_tokens_avoided || 0}</b></span>
          <span>Compression: <b>${tm.compression_saved_tokens || 0}</b></span>
          <button type="button" id="gsTmRefresh" style="margin-left:auto;cursor:pointer;font-size:11px;padding:2px 8px;border-radius:6px;border:1px solid rgba(148,163,184,0.4);background:transparent;color:inherit;">Refresh</button>
        </div>
        <div style="margin-top:6px;">
          <strong>Workload Dispersal (${dp.total_tasks || 0} tasks)</strong>
          ${nodeRows || "<div style='opacity:0.75;margin-top:2px;'>No node tasks recorded yet — run a Swarm or local turn to see attribution.</div>"}
          ${recent ? `<div style="margin-top:6px;"><strong>Recent Attribution:</strong>${recent}</div>` : ""}
        </div>
      `;
      const btn = document.getElementById("gsTmRefresh");
      if (btn) btn.onclick = refresh;
    } catch (_) {
      el.textContent = "Token & Workload Telemetry unavailable (backend offline).";
    }
  }

  function mount() {
    injectStyles();
    if (document.getElementById("gsTelemetryPanel")) return;
    const anchor = document.getElementById("gsSwarmTrace") || document.getElementById("gsBalanceBar") || document.body;
    const panel = document.createElement("div");
    panel.id = "gsTelemetryPanel";
    panel.setAttribute("data-pro-only", "true");
    if (anchor === document.body) anchor.insertBefore(panel, anchor.firstChild);
    else anchor.parentNode?.insertBefore(panel, anchor.nextSibling);
    refresh();
  }

  window.gemmaTelemetry = { refresh };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 260);
})();
