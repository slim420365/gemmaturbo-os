/* Gemma Studio v12.3.4 — Closet Node Thermal/Wattage Dashboard, Model Fit Predictor & Live QR Pairing Panel */
(() => {
  if (window.__GemmaClosetDashboardLoaded) return;
  window.__GemmaClosetDashboardLoaded = true;

  function openModal() {
    let bd = document.getElementById("gemmaClosetBackdrop");
    if (bd) { bd.style.display = "flex"; refreshData(bd); return; }
    bd = document.createElement("div");
    bd.id = "gemmaClosetBackdrop";
    bd.style.cssText = "position:fixed;inset:0;z-index:9998;background:rgba(2,6,23,0.72);display:flex;align-items:center;justify-content:center;padding:14px;";
    bd.innerHTML = `
      <div style="width:min(820px,96vw);max-height:90vh;overflow:auto;background:#0f172a;color:#e2e8f0;border:1px solid #0d9488;border-radius:12px;padding:18px;font-family:inherit;box-shadow:0 20px 60px rgba(0,0,0,0.5);">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;">
          <div>
            <h3 style="margin:0;font-size:17px;color:#fff;">Closet Stack, Fit Predictor &amp; QR Pairing</h3>
            <div style="font-size:12px;color:var(--muted,#94a3b8);">Gemma Suite v12.3.4 · Live Thin-Client QR Codes, WoL, Thermals &amp; Model Sizing</div>
          </div>
          <button type="button" id="gcCloseBtn" style="background:transparent;color:var(--muted,#94a3b8);border:1px solid #334155;border-radius:8px;padding:5px 10px;cursor:pointer;font-size:13px;">Close</button>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px;margin-bottom:14px;">
          <div style="background:#1e293b;border:1px solid #334155;border-radius:8px;padding:12px;text-align:center;">
            <div style="font-size:12px;color:#2dd4bf;font-weight:700;margin-bottom:6px;">LAN QR (Home Wi-Fi / iPhone Safari)</div>
            <div id="gcQrLan" style="background:#fff;display:inline-block;padding:6px;border-radius:6px;min-width:132px;min-height:132px;"></div>
            <div id="gcLanUrl" style="font-size:11.5px;color:#cbd5e1;word-break:break-all;margin-top:6px;">Loading…</div>
          </div>
          <div style="background:#1e293b;border:1px solid #334155;border-radius:8px;padding:12px;text-align:center;">
            <div style="font-size:12px;color:#2dd4bf;font-weight:700;margin-bottom:6px;">Tailscale QR (Meta Quest 3/3S &amp; Remote)</div>
            <div id="gcQrTs" style="background:#fff;display:inline-block;padding:6px;border-radius:6px;min-width:132px;min-height:132px;"></div>
            <div id="gcTsUrl" style="font-size:11.5px;color:#cbd5e1;word-break:break-all;margin-top:6px;">Loading…</div>
          </div>
        </div>

        <div style="background:#1e293b;border:1px solid #334155;border-radius:8px;padding:12px;margin-bottom:14px;">
          <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:8px;">Model-Size Fit Predictor ("Can My Stack Run This?")</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px;">
            <input id="gcParams" type="number" step="0.5" value="14" style="width:82px;padding:6px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;" title="Parameters (B)" /> <span style="font-size:12px;color:var(--muted,#94a3b8);">B params</span>
            <select id="gcQuant" style="padding:6px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;">
              <option value="4" selected>Q4 (4-bit)</option>
              <option value="5">Q5 (5-bit)</option>
              <option value="8">Q8 (8-bit)</option>
              <option value="16">FP16</option>
            </select>
            <input id="gcPoolRam" type="number" step="1" value="32" style="width:82px;padding:6px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;" title="Combined Pool GB" /> <span style="font-size:12px;color:var(--muted,#94a3b8);">GB pool</span>
            <button type="button" id="gcPredictBtn" style="background:#0d9488;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-weight:600;cursor:pointer;">Check Fit</button>
          </div>
          <div id="gcFitOut" style="font-size:12.5px;color:#cbd5e1;">Enter model size and combined mesh RAM/VRAM to estimate fit.</div>
        </div>

        <div style="background:#1e293b;border:1px solid #334155;border-radius:8px;padding:12px;">
          <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:8px;">Wake-on-LAN &amp; Node Thermal Check</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px;">
            <input id="gcWolMac" type="text" placeholder="AA:BB:CC:DD:EE:FF" style="width:170px;padding:6px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;" />
            <button type="button" id="gcWolBtn" style="background:#0284c7;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-weight:600;cursor:pointer;">Wake Node (WoL)</button>
            <input id="gcNodeUrl" type="text" placeholder="http://10.88.0.2:8790" style="width:190px;padding:6px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;" />
            <button type="button" id="gcTempBtn" style="background:#334155;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-weight:600;cursor:pointer;">Poll Thermals &amp; W</button>
          </div>
          <div id="gcOpsOut" style="font-size:12.5px;color:#cbd5e1;">Wake sleeping closet nodes or check live °C, fan RPM/PWM, and estimated watts.</div>
        </div>

        <div style="background:#1e293b;border:1px solid #334155;border-radius:8px;padding:12px;margin-top:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
            <div style="font-size:13px;font-weight:700;color:#fff;">Cluster Topology Map &amp; Split-Job Queue</div>
            <button type="button" id="gcTopoBtn" style="background:#0d9488;color:#fff;border:0;border-radius:6px;padding:4px 10px;font-size:11.5px;font-weight:600;cursor:pointer;">Refresh Map</button>
          </div>
          <div id="gcTopoSvg" style="background:#0f172a;border-radius:6px;padding:8px;text-align:center;min-height:92px;"></div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px;">
            <select id="gcJobType" style="padding:5px;border-radius:6px;border:1px solid #475569;background:#0f172a;color:#fff;font-size:12px;">
              <option value="chat">chat (primary_rpc)</option>
              <option value="rag_index">rag_index (background_helper)</option>
              <option value="embeddings">embeddings (background_helper)</option>
              <option value="summarize">summarize (background_helper)</option>
            </select>
            <button type="button" id="gcQueueBtn" style="background:#0284c7;color:#fff;border:0;border-radius:6px;padding:5px 10px;font-size:12px;font-weight:600;cursor:pointer;">Queue Status</button>
            <span id="gcQueueOut" style="font-size:12px;color:#cbd5e1;">Ready</span>
          </div>
        </div>
      </div>`;
    document.body.appendChild(bd);
    bd.querySelector("#gcCloseBtn").addEventListener("click", () => { bd.style.display = "none"; });
    bd.addEventListener("click", (e) => { if (e.target === bd) bd.style.display = "none"; });

    bd.querySelector("#gcPredictBtn").addEventListener("click", async () => {
      const params = parseFloat(bd.querySelector("#gcParams").value || "14");
      const quant = parseFloat(bd.querySelector("#gcQuant").value || "4");
      const pool = parseFloat(bd.querySelector("#gcPoolRam").value || "32");
      const r = await fetch("/api/mesh/predict-model-fit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_params_b: params, quant_bits: quant, context_k: 8, nodes: [{ name: "Mesh Pool", vram_gb: pool, has_gpu: true }] }),
      }).then((x) => x.json()).catch(() => null);
      bd.querySelector("#gcFitOut").textContent = r && r.ok ? `${r.fit.toUpperCase()}: ${r.summary}` : "Could not calculate fit.";
    });

    bd.querySelector("#gcWolBtn").addEventListener("click", async () => {
      const mac = bd.querySelector("#gcWolMac").value.trim();
      const r = await fetch("/api/mesh/wol", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mac }),
      }).then((x) => x.json()).catch(() => null);
      bd.querySelector("#gcOpsOut").textContent = r && r.ok ? `Sent ${r.packet_bytes}-byte magic packet to ${r.mac}.` : `WoL error: ${(r && r.error) || "check MAC address"}`;
    });

    bd.querySelector("#gcTempBtn").addEventListener("click", async () => {
      const node_url = bd.querySelector("#gcNodeUrl").value.trim();
      const r = await fetch(`/api/mesh/closet-telemetry?node_url=${encodeURIComponent(node_url)}`).then((x) => x.json()).catch(() => null);
      if (r && r.online) {
        const fanTxt = (r.fans && r.fans.length) ? r.fans.map((f) => `${f.rpm} RPM`).join(", ") : "no fan sensor";
        bd.querySelector("#gcOpsOut").textContent = `ONLINE · ${r.temp_c ?? "?"}°C · Fans: ${fanTxt} · Est: ${r.est_watts} W · Profile: ${r.thermal_profile}`;
      } else {
        bd.querySelector("#gcOpsOut").textContent = `Node unreachable: ${(r && r.error) || "offline"}`;
      }
    });


    bd.querySelector("#gcTopoBtn").addEventListener("click", async () => {
      const t = await fetch("/api/mesh/topology").then((r) => r.json()).catch(() => null);
      const nodes = (t && t.nodes) || [];
      const h = Math.max(96, 48 + nodes.length * 36);
      const lines = nodes.map((n, i) => {
        const y = 32 + i * 34;
        const col = n.link_type === "usb_ncm" || n.link_type === "direct_ethernet" ? "#2dd4bf" : "#38bdf8";
        return `<line x1="160" y1="${Math.round(h/2)}" x2="310" y2="${y}" stroke="${col}" stroke-width="2"/><rect x="310" y="${y-13}" width="210" height="26" rx="5" fill="#1e293b" stroke="${col}"/><text x="415" y="${y+4}" text-anchor="middle" fill="#e2e8f0" font-size="11">${n.name} · ${n.link_type} (${n.role})</text>`;
      }).join("");
      const empty = nodes.length ? "" : `<text x="360" y="${Math.round(h/2)+4}" text-anchor="middle" fill="#94a3b8" font-size="11">No remote nodes passed — pair nodes via Devices Hub or 10.88.0.x</text>`;
      bd.querySelector("#gcTopoSvg").innerHTML = `<svg width="100%" viewBox="0 0 540 ${h}" xmlns="http://www.w3.org/2000/svg"><rect x="14" y="${Math.round(h/2)-18}" width="146" height="36" rx="6" fill="#0d9488"/><text x="87" y="${Math.round(h/2)+4}" text-anchor="middle" fill="#fff" font-size="11" font-weight="700">Primary Host :8420</text>${lines}${empty}</svg>`;
    });
    bd.querySelector("#gcQueueBtn").addEventListener("click", async () => {
      const q = await fetch("/api/mesh/queue/status").then((r) => r.json()).catch(() => null);
      bd.querySelector("#gcQueueOut").textContent = q && q.ok ? `Running: ${q.counts.running} · Queued: ${q.counts.queued} · Done: ${q.counts.completed}` : "Queue unavailable";
    });
    bd.querySelector("#gcTopoBtn").click();
    refreshData(bd);
  }

  async function refreshData(bd) {
    try {
      const pi = await fetch("/api/system/pwa-info").then((r) => r.json());
      const lan = pi.lan_url || "";
      const ts = pi.tailscale_https_url || pi.tailscale_ip_url || "";
      bd.querySelector("#gcLanUrl").textContent = lan || "Unavailable";
      bd.querySelector("#gcTsUrl").textContent = ts || "Run: tailscale serve --bg 8420";
      if (lan) {
        const svg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(lan)}`).then((r) => r.text());
        bd.querySelector("#gcQrLan").innerHTML = svg;
      }
      if (ts) {
        const svg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(ts)}`).then((r) => r.text());
        bd.querySelector("#gcQrTs").innerHTML = svg;
      } else {
        bd.querySelector("#gcQrTs").innerHTML = '<div style="color:#475569;font-size:11px;padding:42px 8px;">No Tailscale URL yet</div>';
      }
    } catch (_) {}
  }

  window.openGemmaClosetDashboard = openModal;

  // Add compact unobtrusive launch button once page loads
  window.addEventListener("load", () => {
    if (document.getElementById("gcLaunchBtn")) return;
    const btn = document.createElement("button");
    btn.id = "gcLaunchBtn";
    btn.type = "button";
    btn.textContent = "QR & Closet";
    btn.title = "Open Live QR Pairing, Model Fit Predictor & Closet Thermal/WoL Panel";
    btn.style.cssText = "position:fixed;bottom:14px;left:14px;z-index:9990;background:#0f172a;color:#2dd4bf;border:1px solid #0d9488;border-radius:999px;padding:7px 12px;font-size:12px;font-weight:600;cursor:pointer;box-shadow:0 6px 18px rgba(0,0,0,0.35);";
    btn.addEventListener("click", openModal);
    document.body.appendChild(btn);
  });
})();
