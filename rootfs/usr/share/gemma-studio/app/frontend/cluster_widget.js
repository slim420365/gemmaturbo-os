// Gemma Studio v8.7.0 — Unified Ecosystem Panel (Mesh, QR Pairing, Auto-Router, LAN Models & Unified Updater)
(function () {
  if (document.getElementById("gemmaMeshChip")) return;

  const badgeStyle = (rec) => {
    if (rec === "rpc_pool_ready") return "background:rgba(34,197,94,.18);color:#4ade80;border:1px solid rgba(34,197,94,.45);";
    if (rec === "offload_recommended") return "background:rgba(245,158,11,.18);color:#fbbf24;border:1px solid rgba(245,158,11,.45);";
    if (rec === "offload_recommended_slow") return "background:rgba(249,115,22,.18);color:#fb923c;border:1px solid rgba(249,115,22,.45);";
    return "background:rgba(148,163,184,.14);color:#94a3b8;border:1px solid rgba(148,163,184,.3);";
  };

  function ensureUI() {
    const bar = document.querySelector(".topbar-right");
    if (!bar) return null;

    const chip = document.createElement("button");
    chip.id = "gemmaMeshChip";
    chip.type = "button";
    chip.textContent = "🕸 Mesh";
    chip.title = "LAN Compute Pool, QR Pairing, Auto-Router & Unified Updates";
    chip.style.cssText = "display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid rgba(99,102,241,0.45);background:rgba(99,102,241,0.14);color:#eef3fb;margin-right:6px;";
    bar.prepend(chip);

    const backdrop = document.createElement("div");
    backdrop.id = "clusterWidgetBackdrop";
    backdrop.className = "modal-backdrop hidden";
    backdrop.innerHTML = `
      <div class="modal" role="dialog" aria-label="Gemma Ecosystem & LAN Cluster" style="max-width:600px;">
        <div class="modal-header">
          <div>
            <h2>🕸 Gemma Ecosystem Hub</h2>
            <p class="muted" style="font-size:12px;margin-top:2px;">Unified <code>cluster.json</code> · Auto-Route · Inline QR Pairing · LAN Model Cache · Unified Updater</p>
          </div>
          <button class="icon-btn" id="closeClusterWidgetBtn" aria-label="Close Cluster Panel">&times;</button>
        </div>
        <div class="modal-body" style="display:flex;flex-direction:column;gap:12px;">
          <div class="card-section" style="padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;">Share this computer (:8790)</strong>
              <div class="muted" id="cwLocalNodeInfo" style="font-size:12px;">Checking…</div>
            </div>
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer;">
              <input type="checkbox" id="cwShareToggle" /> Enabled
            </label>
          </div>

          <div class="card-section" style="padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;">Auto-Pick Best Mode</strong>
              <div class="muted" id="cwRouteInfo" style="font-size:12px;">Checking route…</div>
            </div>
            <label style="display:flex;align-items:center;gap:6px;font-size:12px;cursor:pointer;">
              <input type="checkbox" id="cwAutoRouteToggle" /> Auto
            </label>
          </div>

          <div class="card-section" style="padding:12px 14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
              <strong style="font-size:13px;">One-Tap QR / PIN Pairing (PC · Thor · Android)</strong>
              <button type="button" class="btn small-btn" id="cwCreatePinBtn">Generate QR &amp; PIN</button>
            </div>
            <div id="cwPinBox" class="muted" style="font-size:12px;margin-top:8px;">Click to create a 5-minute pairing code &amp; scannable QR.</div>
          </div>

          <div class="card-section" style="padding:12px 14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <strong style="font-size:13px;">Paired Nodes (3-sample median ping)</strong>
              <button type="button" class="tiny-btn" id="cwRefreshBtn">↻ Refresh</button>
            </div>
            <div id="cwPeerList" class="muted" style="font-size:12px;">No paired peers yet.</div>
          </div>

          <div class="card-section" style="padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;">Shared LAN Model Cache</strong>
              <div class="muted" id="cwModelInfo" style="font-size:12px;">Checking local GGUFs…</div>
            </div>
            <span class="muted" style="font-size:11px;"><code>/api/ecosystem/models</code></span>
          </div>

          <div class="card-section" style="padding:12px 14px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
              <div>
                <strong style="font-size:13px;">Unified Release Train &amp; Turbo OS Push</strong>
                <div class="muted" id="cwUpdateInfo" style="font-size:12px;">Checking…</div>
              </div>
              <label style="display:flex;align-items:center;gap:6px;font-size:11px;cursor:pointer;">
                <input type="checkbox" id="cwAutoPushToggle" /> Auto-Push OS
              </label>
            </div>
            <div style="display:flex;gap:8px;margin-top:8px;align-items:center;flex-wrap:wrap;">
              <input type="text" id="cwThorHost" placeholder="Thor IP (e.g. 10.77.0.2)" style="flex:1;min-width:160px;padding:5px 8px;border-radius:6px;border:1px solid rgba(255,255,255,.18);background:rgba(0,0,0,.22);color:#eef3fb;font-size:12px;" />
              <button type="button" class="btn small-btn" id="cwPushThorBtn">Push Turbo OS Update</button>
            </div>
            <div id="cwPushStatus" class="muted" style="font-size:11px;margin-top:6px;"></div>
          </div>


          <div class="card-section" style="padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;">Cloud Gemini Models</strong>
              <div class="muted" id="cwCloudModelsInfo" style="font-size:12px;">Syncing live models…</div>
            </div>
            <button type="button" class="btn small-btn" id="cwRefreshCloudModelsBtn">↻ Refresh Models</button>
          </div>
          <div class="card-section" style="padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:13px;">RPC Pool Binaries</strong>
              <div class="muted" id="cwBinInfo" style="font-size:12px;">Checking…</div>
            </div>
            <button type="button" class="btn small-btn" id="cwInstallBinsBtn">Install Latest</button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(backdrop);

    const close = () => backdrop.classList.add("hidden");
    backdrop.querySelector("#closeClusterWidgetBtn")?.addEventListener("click", close);
    chip.addEventListener("click", () => {
      backdrop.classList.remove("hidden");
      refresh();
    });
    backdrop.querySelector("#cwRefreshBtn")?.addEventListener("click", refresh);

    backdrop.querySelector("#cwShareToggle")?.addEventListener("change", async (e) => {
      await fetch("/api/mesh/local-node", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: !!e.target.checked }),
      });
      refresh();
    });

    backdrop.querySelector("#cwAutoRouteToggle")?.addEventListener("change", async (e) => {
      await fetch("/api/ecosystem/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ auto_route_enabled: !!e.target.checked }),
      });
      refresh();
    });

    backdrop.querySelector("#cwAutoPushToggle")?.addEventListener("change", async (e) => {
      await fetch("/api/ecosystem/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ auto_push_thor_updates: !!e.target.checked }),
      });
      refresh();
    });

    backdrop.querySelector("#cwCreatePinBtn")?.addEventListener("click", async () => {
      const box = backdrop.querySelector("#cwPinBox");
      box.textContent = "Generating QR & PIN…";
      const r = await fetch("/api/cluster/pair/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const d = await r.json();
      if (d.ok) {
        const qrBlock = d.qr_svg ? `<div style="background:#fff;padding:6px;border-radius:8px;display:inline-block;">${d.qr_svg}</div>` : "";
        box.innerHTML = `<div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;">${qrBlock}<div><div style="font-size:22px;font-weight:700;letter-spacing:4px;color:#eef3fb;">${d.pin}</div><div class="muted" style="font-size:11px;margin-top:4px;">Host: <code>${d.primary_url}</code><br/>Expires in ${Math.round((d.ttl_seconds || 300) / 60)} min</div></div></div>`;
      } else {
        box.textContent = d.error || "Could not create PIN.";
      }
    });

    backdrop.querySelector("#cwPushThorBtn")?.addEventListener("click", async () => {
      const host = (backdrop.querySelector("#cwThorHost")?.value || "").trim() || "10.77.0.2";
      const out = backdrop.querySelector("#cwPushStatus");
      out.textContent = `Checking & pushing to ${host}:8795…`;
      try {
        const r = await fetch("/api/ecosystem/updates/push-thor", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ host, port: 8795 }),
        });
        const d = await r.json();
        out.textContent = d.ok
          ? (d.pushed ? `Pushed Turbo OS v${d.to_version} (SHA-256 verified).` : d.message || "Already up to date.")
          : (d.error || "Push failed.");
      } catch (err) {
        out.textContent = String(err);
      }
    });


    backdrop.querySelector("#cwRefreshCloudModelsBtn")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const info = backdrop.querySelector("#cwCloudModelsInfo");
      btn.disabled = true;
      btn.textContent = "Refreshing…";
      try {
        const r = await fetch("/api/gemini/models/refresh", { method: "POST" });
        const d = await r.json();
        info.textContent = d.ok ? `Synced ${d.count} live model(s). Reload page to see dropdown.` : (d.error || "Refresh failed.");
      } catch (err) {
        info.textContent = String(err);
      } finally {
        btn.disabled = false;
        btn.textContent = "↻ Refresh Models";
      }
    });

    // Uses module-scoped _binMsgHoldUntil, _binBtnMode, _binLatestTag

    function _syncBinButton(btn, binRes) {
      if (!btn || !binRes) return;
      const installed = !!(binRes.rpc_server?.found && binRes.llama_server?.found);
      if (!installed) {
        _binBtnMode = "install";
        btn.textContent = "Install Latest";
      } else if (_binBtnMode === "update" && _binLatestTag) {
        btn.textContent = `Update to ${_binLatestTag}`;
      } else {
        _binBtnMode = "check";
        btn.textContent = "Check for Update";
      }
    }

    backdrop.querySelector("#cwInstallBinsBtn")?.addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      const bi = backdrop.querySelector("#cwBinInfo");
      btn.disabled = true;

      if (_binBtnMode === "check") {
        btn.textContent = "Checking…";
        if (bi) bi.textContent = "Checking latest llama.cpp release…";
        try {
          const r = await fetch("/api/mesh/binaries/check-update");
          const d = await r.json();
          if (!d.ok) {
            if (bi) bi.textContent = `Update check failed: ${d.error || "Unknown error"}`;
            _binMsgHoldUntil = Date.now() + 30000;
            btn.textContent = "Check for Update";
          } else if (d.update_available) {
            _binBtnMode = "update";
            _binLatestTag = d.latest_tag || "";
            const cur = d.installed_tag ? ` (installed: ${d.installed_tag})` : "";
            if (bi) bi.textContent = `Update available: ${d.latest_tag}${cur}`;
            _binMsgHoldUntil = Date.now() + 60000;
            btn.textContent = d.latest_tag ? `Update to ${d.latest_tag}` : "Update";
          } else {
            _binBtnMode = "check";
            _binLatestTag = d.latest_tag || "";
            if (bi) bi.textContent = `Up to date (${d.installed_tag || d.latest_tag})`;
            _binMsgHoldUntil = Date.now() + 15000;
            btn.textContent = "Check for Update";
          }
        } catch (err) {
          if (bi) bi.textContent = `Update check error: ${String(err)}`;
          _binMsgHoldUntil = Date.now() + 30000;
          btn.textContent = "Check for Update";
        } finally {
          btn.disabled = false;
        }
        return;
      }

      btn.textContent = _binBtnMode === "update" ? "Updating…" : "Downloading…";
      if (bi) bi.textContent = "Fetching portable llama.cpp release archive…";
      let okInstall = false;
      try {
        const r = await fetch("/api/mesh/binaries/install", { method: "POST" });
        const d = await r.json();
        okInstall = !!d.ok;
        if (bi) {
          if (d.ok) {
            const libs = d.libs_copied ? ` + ${d.libs_copied} libs` : "";
            bi.textContent = `Installed ${(d.installed || []).length} binary(s)${libs} from ${d.tag} (${d.asset || ""})`;
            _binBtnMode = "check";
            _binLatestTag = d.tag || "";
            _binMsgHoldUntil = Date.now() + 10000;
          } else {
            bi.textContent = `Install failed: ${d.error || "Unknown error"}`;
            _binMsgHoldUntil = Date.now() + 60000;
          }
        }
      } catch (err) {
        if (bi) bi.textContent = `Install error: ${String(err)}`;
        _binMsgHoldUntil = Date.now() + 60000;
      } finally {
        btn.disabled = false;
        if (okInstall) {
          btn.textContent = "Check for Update";
          refresh();
        } else {
          btn.textContent = _binBtnMode === "update" && _binLatestTag ? `Update to ${_binLatestTag}` : "Install Latest";
        }
      }
    });

    return { chip, backdrop };
  }

  let ui = null;
  let _binLaunchChecked = false;
  let _binBtnMode = "install"; // "install" | "check" | "update"
  let _binLatestTag = "";
  let _binMsgHoldUntil = 0;

  async function checkBinariesAtLaunch() {
    if (!ui) ui = ensureUI();
    const bi = ui?.backdrop?.querySelector("#cwBinInfo");
    const bBtn = ui?.backdrop?.querySelector("#cwInstallBinsBtn");
    if (bi) bi.textContent = "Checking installed binaries…";
    try {
      const r = await fetch("/api/mesh/binaries/check-update");
      const d = await r.json();
      _binLaunchChecked = true;
      const st = d.status || {};
      const installed = !!(d.installed || (st.rpc_server?.found && st.llama_server?.found));
      const pkey = st.platform || (d.detected_os?.platform_key) || "";
      if (!installed) {
        _binBtnMode = "install";
        if (bi) bi.textContent = `${pkey ? pkey + " · " : ""}Not installed (${st.rpc_server?.found ? "llama-server missing" : st.llama_server?.found ? "rpc-server missing" : "rpc-server & llama-server missing"})`;
        if (bBtn && !bBtn.disabled) bBtn.textContent = "Install Latest";
      } else if (!d.ok) {
        _binBtnMode = "check";
        if (bi) bi.textContent = `${pkey ? pkey + " · " : ""}Installed${d.installed_tag ? ` (${d.installed_tag})` : ""} · update check offline`;
        if (bBtn && !bBtn.disabled) bBtn.textContent = "Check for Update";
      } else if (d.update_available) {
        _binBtnMode = "update";
        _binLatestTag = d.latest_tag || "";
        if (bi) bi.textContent = `${pkey ? pkey + " · " : ""}Out of date${d.installed_tag ? ` (${d.installed_tag})` : ""} · Update available: ${d.latest_tag}`;
        if (bBtn && !bBtn.disabled) bBtn.textContent = d.latest_tag ? `Update to ${d.latest_tag}` : "Update";
      } else {
        _binBtnMode = "check";
        _binLatestTag = d.latest_tag || "";
        if (bi) bi.textContent = `${pkey ? pkey + " · " : ""}Installed (${d.installed_tag || d.latest_tag}) · Up to date`;
        if (bBtn && !bBtn.disabled) bBtn.textContent = "Check for Update";
      }
      _binMsgHoldUntil = Date.now() + 3600000;
    } catch (_) {
      _binLaunchChecked = true;
      try {
        const st = await fetch("/api/mesh/binaries/status").then((x) => x.json());
        const installed = !!(st.rpc_server?.found && st.llama_server?.found);
        if (installed) {
          _binBtnMode = "check";
          if (bi) bi.textContent = `${st.platform || ""} · Installed${st.installed_tag ? ` (${st.installed_tag})` : ""} · click Check for Update`;
          if (bBtn && !bBtn.disabled) bBtn.textContent = "Check for Update";
        } else {
          _binBtnMode = "install";
          if (bi) bi.textContent = `${st.platform || ""} · Not installed`;
          if (bBtn && !bBtn.disabled) bBtn.textContent = "Install Latest";
        }
      } catch (__) {
        if (bi) bi.textContent = "Could not check binaries — click Check for Update";
        if (bBtn && !bBtn.disabled) bBtn.textContent = "Check for Update";
      }
    }
  }

  async function refresh() {
    if (!ui) ui = ensureUI();
    if (!ui) return;
    try {
      const [nodeRes, clusterRes, binRes, ecoRes, routeRes, modRes, updRes] = await Promise.all([
        fetch("/api/mesh/local-node").then((r) => r.json()).catch(() => ({})),
        fetch("/api/cluster/status").then((r) => r.json()).catch(() => ({})),
        fetch("/api/mesh/binaries/status").then((r) => r.json()).catch(() => ({})),
        fetch("/api/ecosystem/config").then((r) => r.json()).catch(() => ({})),
        fetch("/api/ecosystem/route-decision").then((r) => r.json()).catch(() => ({})),
        fetch("/api/ecosystem/models").then((r) => r.json()).catch(() => ({})),
        fetch("/api/ecosystem/updates/status").then((r) => r.json()).catch(() => ({})),
      ]);

      const share = ui.backdrop.querySelector("#cwShareToggle");
      if (share) share.checked = !!nodeRes.enabled;
      const ni = ui.backdrop.querySelector("#cwLocalNodeInfo");
      if (ni) ni.textContent = nodeRes.running ? `Live on :${nodeRes.port || 8790} (${nodeRes.mode || "offload"})` : (nodeRes.enabled ? "Starting…" : "Paused");

      const cfg = ecoRes.config || {};
      const ar = ui.backdrop.querySelector("#cwAutoRouteToggle");
      if (ar) ar.checked = cfg.auto_route_enabled !== false;
      const ap = ui.backdrop.querySelector("#cwAutoPushToggle");
      if (ap) ap.checked = !!cfg.auto_push_thor_updates;
      const ri = ui.backdrop.querySelector("#cwRouteInfo");
      if (ri && routeRes.mode) ri.textContent = `Active: ${routeRes.mode.toUpperCase()} — ${routeRes.reason || ""}`;

      const online = clusterRes.online_count || 0;
      const total = clusterRes.peer_count || 0;
      const ready = clusterRes.pool_ready_count || 0;
      ui.chip.textContent = total ? `🕸 Mesh ${online}/${total}${ready ? ` · ${ready} RPC` : ""}` : "🕸 Mesh";

      const pl = ui.backdrop.querySelector("#cwPeerList");
      const peers = clusterRes.peers || [];
      if (pl) {
        pl.innerHTML = peers.length
          ? peers.map((p) => {
              const rttTxt = p.rtt_ms != null ? `${p.rtt_ms} ms` : "offline";
              const rpcTxt = p.online ? (p.rpc_port_open ? " · :50052 open" : " · :50052 closed") : "";
              return `<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.06);gap:8px;">
                <div><strong>${p.name}</strong> <span class="muted">(${p.host}) · ${rttTxt}${rpcTxt}</span></div>
                <span style="padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;white-space:nowrap;${badgeStyle(p.recommendation)}">${p.badge_label || p.recommendation}</span>
              </div>`;
            }).join("")
          : "No paired peers yet. Use Generate QR &amp; PIN to add a desktop, Thor, or phone.";
      }

      const mi = ui.backdrop.querySelector("#cwModelInfo");
      if (mi) mi.textContent = `${modRes.count || 0} shareable .gguf file(s) ready over LAN/USB-C`;

      const uiInfo = ui.backdrop.querySelector("#cwUpdateInfo");
      if (uiInfo && updRes.ok) {
        uiInfo.textContent = `Studio v${updRes.studio?.current} (latest ${updRes.studio?.latest}) · Bench v${updRes.bench?.latest} · Turbo OS v${updRes.gemmaturbo_os?.latest}`;
      }

      const bi = ui.backdrop.querySelector("#cwBinInfo");
      const bBtn = ui.backdrop.querySelector("#cwInstallBinsBtn");
      if (bi && !_binLaunchChecked && binRes.platform && Date.now() > _binMsgHoldUntil) {
        const allBinsOk = !!(binRes.rpc_server?.found && binRes.llama_server?.found);
        if (allBinsOk) {
          bi.textContent = `${binRes.platform} · Installed${binRes.installed_tag ? ` (${binRes.installed_tag})` : ""} · rpc-server OK · llama-server OK`;
          if (bBtn && !bBtn.disabled) bBtn.textContent = "Check for Update";
        } else {
          bi.textContent = `${binRes.platform} · ${binRes.rpc_server?.found ? "rpc-server OK" : "rpc-server missing"} · ${binRes.llama_server?.found ? "llama-server OK" : "llama-server missing"}`;
          if (bBtn && !bBtn.disabled) bBtn.textContent = "Install Latest";
        }
      }
    } catch (_) {}
  }

  async function autoSyncCloudModelsOnStartup() {
    if (!ui) ui = ensureUI();
    const info = ui?.backdrop?.querySelector("#cwCloudModelsInfo");
    try {
      const r = await fetch("/api/gemini/models/refresh", { method: "POST" });
      const d = await r.json();
      if (info) {
        if (d.ok) {
          info.textContent = `Synced ${d.count} live model(s) automatically.`;
        } else {
          const c = await fetch("/api/gemini/models").then((x) => x.json()).catch(() => ({}));
          const cnt = Array.isArray(c.models) ? c.models.length : (c.count || 0);
          info.textContent = cnt ? `Using ${cnt} cached model(s).` : (d.error || "Using built-in list.");
        }
      }
    } catch (_) {
      if (info) info.textContent = "Using built-in list.";
    }
  }

  setTimeout(() => { refresh(); checkBinariesAtLaunch(); autoSyncCloudModelsOnStartup(); }, 900);
  setInterval(refresh, 20000);
})();
