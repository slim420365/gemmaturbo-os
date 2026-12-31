/* Gemma Studio v10.5.2 — Section 2 Devices, Ventoy & Bench UX Enhancements (2-1..2-6)
 * Fixes & upgrades:
 *   2-1. Scan USB / LAN: live spinner, subnet readout, clear inline result banner
 *   2-2. Pair Kit: real fetch() blob download with status/error toast
 *   2-3. Import Bench: local file-picker fallback (.json/.html/.zip) + clear guidance
 *   2-4. Sync Ventoy USB & Push Model to USB: live USB Mount Status Pill + .gguf picker
 *   2-5. Diff Reports & Customer Summary: clean modal picker replacing raw prompt()
 *   2-6. Add Node: 3-choice card (Auto-Scan, Pairing Code, Manual IP) + live :8790 ping
 *   + Live Ollama Keep-Alive Watchdog status pill
 */
(() => {
  if (window.__GemmaDevicesEnhancerLoaded) return;
  window.__GemmaDevicesEnhancerLoaded = true;

  function toast(msg, kind = "info") {
    if (typeof window.showToast === "function") {
      window.showToast(msg, kind === "ok" ? "success" : kind);
      return;
    }
    const bar = ensureBanner();
    if (bar) {
      bar.className = `gde-banner ${kind}`;
      bar.textContent = msg;
      bar.style.display = "block";
    }
  }

  function injectStyles() {
    if (document.getElementById("gsDevicesEnhancerStyles")) return;
    const style = document.createElement("style");
    style.id = "gsDevicesEnhancerStyles";
    style.textContent = `
      .gde-pill-row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-top: 6px; }
      .gde-pill {
        display: inline-flex; align-items: center; gap: 5px; font-size: 10.5px;
        padding: 3px 8px; border-radius: 999px; border: 1px solid rgba(255,255,255,0.14);
        background: rgba(255,255,255,0.05); color: #cbd5e1; white-space: nowrap;
      }
      .gde-pill.ok { border-color: rgba(34,197,94,0.5); background: rgba(22,163,74,0.16); color: #bbf7d0; }
      .gde-pill.warn { border-color: rgba(245,158,11,0.5); background: rgba(245,158,11,0.14); color: #fde68a; }
      .gde-banner {
        margin-top: 7px; padding: 7px 10px; border-radius: 8px; font-size: 11.5px; line-height: 1.4;
        border: 1px solid rgba(79,140,255,0.35); background: rgba(79,140,255,0.1); color: #dbeafe;
        display: none;
      }
      .gde-banner.ok { border-color: rgba(34,197,94,0.5); background: rgba(22,163,74,0.15); color: #bbf7d0; }
      .gde-banner.error { border-color: rgba(248,113,113,0.55); background: rgba(220,38,38,0.16); color: #fecaca; }
      .gde-banner.warn { border-color: rgba(245,158,11,0.55); background: rgba(245,158,11,0.14); color: #fde68a; }
      .gde-choices { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 6px; }
      .gde-modal-bd {
        position: fixed; inset: 0; z-index: 9700;
        background: rgba(6,12,24,0.78); backdrop-filter: blur(5px);
        display: flex; align-items: center; justify-content: center; padding: 14px;
      }
      .gde-modal-bd.hidden { display: none !important; }
      .gde-modal {
        width: min(640px, 95vw); max-height: 86vh; overflow-y: auto;
        background: #0f1b2e; color: #eef3fb; border-radius: 14px;
        border: 1px solid rgba(120,170,255,0.28); padding: 16px 18px;
        box-shadow: 0 22px 58px rgba(0,0,0,0.55); font-family: inherit;
      }
      .gde-report-item {
        display: flex; align-items: center; justify-content: space-between; gap: 8px;
        padding: 8px 10px; border-radius: 8px; margin-top: 6px;
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
      }
      .gde-btn {
        padding: 6px 11px; border-radius: 7px; font-size: 11.5px; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.07); color: #eef3fb;
      }
      .gde-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gde-btn:hover { background: rgba(255,255,255,0.13); }
    `;
    document.head.appendChild(style);
  }

  function ensureBanner() {
    let b = document.getElementById("gdeStatusBanner");
    if (b) return b;
    const anchor = document.getElementById("ventoySymbiosisRow") || document.querySelector(".mesh-actions-row");
    if (!anchor || !anchor.parentNode) return null;
    b = document.createElement("div");
    b.id = "gdeStatusBanner";
    b.className = "gde-banner";
    anchor.parentNode.insertBefore(b, anchor.nextSibling);
    return b;
  }

  function showBanner(msg, kind = "info") {
    const b = ensureBanner();
    if (!b) return;
    b.className = `gde-banner ${kind}`;
    b.textContent = msg;
    b.style.display = "block";
  }

  function ensurePills() {
    let row = document.getElementById("gdeLivePillsRow");
    if (row) return row;
    const anchor = document.getElementById("ventoySymbiosisRow") || document.querySelector(".mesh-actions-row");
    if (!anchor || !anchor.parentNode) return null;
    row = document.createElement("div");
    row.id = "gdeLivePillsRow";
    row.className = "gde-pill-row";
    row.innerHTML = `
      <span class="gde-pill warn" id="ventoyStatusPill">USB: Checking…</span>
      <span class="gde-pill" id="ollamaWatchdogPill" title="Ollama auto-start &amp; keep-alive watchdog">Ollama Guard: Checking…</span>
    `;
    anchor.parentNode.insertBefore(row, anchor);
    return row;
  }

  async function refreshStatusPills() {
    ensurePills();
    const vp = document.getElementById("ventoyStatusPill");
    if (vp) {
      try {
        const r = await fetch("/api/ventoy/status");
        const j = await r.json();
        const mounted = !!(j.mounted || j.found || j.mount_point);
        if (mounted) {
          vp.className = "gde-pill ok";
          vp.textContent = `Ventoy USB: ${j.mount_point || "Mounted"}`;
        } else {
          vp.className = "gde-pill warn";
          vp.textContent = "Ventoy USB: Not mounted (local fallback ready)";
        }
      } catch (_) {
        vp.className = "gde-pill warn";
        vp.textContent = "Ventoy USB: Offline";
      }
    }
    const op = document.getElementById("ollamaWatchdogPill");
    if (op) {
      try {
        const r = await fetch("/api/ollama/watchdog");
        const j = await r.json();
        if (j.running) {
          op.className = "gde-pill ok";
          op.textContent = `Ollama Guard: Running${j.restart_count ? ` (auto-healed ${j.restart_count}×)` : ""}`;
        } else {
          op.className = "gde-pill warn";
          op.textContent = j.installed ? "Ollama Guard: Restarting…" : "Ollama Guard: Install Ollama";
        }
      } catch (_) {}
    }
  }

  function ensureModal() {
    let bd = document.getElementById("gdeModalBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gdeModalBackdrop";
    bd.className = "gde-modal-bd hidden";
    bd.innerHTML = `
      <div class="gde-modal" role="dialog" aria-modal="true">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <strong id="gdeModalTitle" style="font-size:14px;">Bench Reports</strong>
          <button type="button" class="gde-btn" id="gdeModalClose">Close</button>
        </div>
        <div id="gdeModalBody" style="margin-top:10px;font-size:12.5px;line-height:1.45;"></div>
      </div>
    `;
    document.body.appendChild(bd);
    bd.querySelector("#gdeModalClose").addEventListener("click", () => bd.classList.add("hidden"));
    return bd;
  }

  // 2-1. Enhance Scan USB / LAN / Tailscale with live multi-port discovery & instant node list rendering
  function renderDiscoveredNodes(nodes) {
    const list = document.getElementById("meshNodeList");
    if (!list) return;
    if (!nodes || !nodes.length) {
      list.innerHTML =
        '<div class="muted" style="font-size:11.5px;padding:8px;border:1px dashed rgba(148,163,184,0.3);border-radius:8px;line-height:1.45;">' +
        '<b>No other Gemma devices replied yet.</b><br/>' +
        '1. Make sure Gemma Studio is open on the other PC/handheld.<br/>' +
        '2. On Fedora/Bazzite, allow port <code>8420/tcp</code> &amp; <code>48420/udp</code> in Firewall, or use <b>+ Add Node → 6-Digit Code</b>.' +
        '</div>';
      return;
    }
    list.innerHTML = "";
    const seenKeys = new Map();
    nodes.forEach((n) => {
      const k = `${n.host || ""}:${n.port || 8420}`;
      const prev = seenKeys.get(k);
      if (!prev || (n.source === "saved" && prev.source !== "saved") || (n.online && !prev.online)) {
        seenKeys.set(k, n);
      }
    });
    Array.from(seenKeys.values()).forEach((n) => {
      const row = document.createElement("div");
      row.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;margin-bottom:6px;background:rgba(15,23,42,0.85);border:1px solid rgba(20,184,166,0.32);border-radius:8px;font-size:12px;";
      const online = !!n.online;
      const dot = online ? "🟢" : "⚪";
      const badge = n.link_type || "LAN";
      const lat = n.latency_ms != null ? `${n.latency_ms} ms` : (online ? "online" : "offline");
      const info = document.createElement("div");
      info.innerHTML = `<div><strong>${dot} ${n.name || n.host}</strong> <span style="opacity:.75;font-size:11px;">(${n.host}:${n.port || 8420})</span></div>` +
        `<div style="font-size:11px;color:#94a3b8;">${badge} · ${lat} · ${n.peer_type || n.role || "Gemma Peer"}</div>`;
      row.appendChild(info);
      if (n.source !== "saved" && online) {
        const addBtn = document.createElement("button");
        addBtn.type = "button";
        addBtn.className = "compact-btn";
        addBtn.textContent = "+ Pair";
        addBtn.addEventListener("click", async () => {
          addBtn.disabled = true;
          addBtn.textContent = "Handshaking…";
          try {
            const resp = await fetch("/api/mesh/nodes", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ name: n.name || n.host, host: n.host, port: n.port || 8420 }),
            });
            const res = await resp.json().catch(() => ({}));
            if (resp.ok && res.ok && res.mutual) {
              addBtn.textContent = "✅ Paired (2-Way)";
              showBanner(res.message || `Paired 2-way with ${n.name || n.host}! Both devices are linked.`, "ok");
            } else {
              addBtn.disabled = false;
              addBtn.textContent = "Retry Pair";
              showBanner(
                res.detail || res.message || `Other device (${n.host}) did not confirm pairing — unlock LAN pairing on that device first.`,
                "warn"
              );
            }
          } catch (err) {
            addBtn.disabled = false;
            addBtn.textContent = "Retry Pair";
            showBanner(`Pair failed: ${err}`, "error");
          }
        });
        row.appendChild(addBtn);
      }
      list.appendChild(row);
    });
  }

  function enhanceScanBtn() {
    const btn = document.getElementById("meshScanBtn");
    if (!btn || btn.dataset.gdeBound) return;
    btn.dataset.gdeBound = "1";
    btn.addEventListener("click", async (e) => {
      e.stopImmediatePropagation();
      const orig = btn.innerHTML;
      btn.disabled = true;
      btn.textContent = "⏳ Scanning…";
      showBanner("Scanning USB-C, LAN Wi-Fi (UDP 48420 + ARP) & Tailscale for Gemma devices on :8420 / :8421…", "info");
      try {
        const r = await fetch("/api/mesh/scan", { method: "POST" });
        const res = await r.json().catch(() => ({}));
        if (!r.ok) {
          showBanner(res.detail || res.error || `Scan failed (HTTP ${r.status}).`, "error");
        } else {
          const nodes = res.nodes || res.discovered || [];
          renderDiscoveredNodes(nodes);
          const online = nodes.filter((n) => n.online);
          if (online.length) {
            showBanner(`Found ${online.length} live device(s): ${online.map((n) => `${n.name || n.host} (:${n.port || 8420})`).join(", ")}.`, "ok");
          } else {
            showBanner("0 live peers replied on :8420/:8421. Check firewall (allow TCP 8420 & UDP 48420) or use + Add Node → 6-Digit Code.", "warn");
          }
        }
      } catch (err) {
        showBanner(`Scan error: ${err}`, "error");
      } finally {
        btn.disabled = false;
        btn.innerHTML = orig;
      }
    }, true);
  }

  // 2-2. Fix Pair Kit (convert bare <a href> to real fetch() download with error toast)
  function enhancePairKitBtn() {
    const el = document.getElementById("meshExportKitBtn");
    if (!el || el.dataset.gdeBound) return;
    el.dataset.gdeBound = "1";
    el.addEventListener("click", async (e) => {
      e.preventDefault();
      e.stopImmediatePropagation();
      showBanner("Building gemma-node-pair-kit.zip…", "info");
      try {
        const r = await fetch("/api/mesh/export-kit");
        if (!r.ok) {
          const txt = await r.text().catch(() => "");
          showBanner(`Pair Kit export failed (HTTP ${r.status}): ${txt.slice(0, 140)}`, "error");
          return;
        }
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "gemma-node-pair-kit.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
        showBanner(`Downloaded gemma-node-pair-kit.zip (${Math.round(blob.size / 1024)} KB). Unzip it on your second device to pair.`, "ok");
        toast("Pair Kit downloaded", "ok");
      } catch (err) {
        showBanner(`Pair Kit error: ${err}`, "error");
      }
    }, true);
  }

  // 2-3. Fix Import Bench (adds local file-picker fallback when no Ventoy USB is mounted)
  function enhanceImportBenchBtn() {
    const btn = document.getElementById("benchImportBtn");
    if (!btn || btn.dataset.gdeBound) return;
    btn.dataset.gdeBound = "1";
    btn.addEventListener("click", async (e) => {
      e.stopImmediatePropagation();
      showBanner("Checking Ventoy USB for Bench reports…", "info");
      try {
        const r = await fetch("/api/bench/reports");
        const j = await r.json().catch(() => ({}));
        const reps = j.reports || [];
        if (r.ok && reps.length) {
          openReportModal("Import Gemma Bench Report", reps, async (rep) => {
            const ir = await fetch("/api/bench/import", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ path: rep.path || rep.filename || rep }),
            });
            const res = await ir.json().catch(() => ({}));
            if (ir.ok) showBanner(`Imported ${rep.filename || rep.name || "report"} cleanly.`, "ok");
            else showBanner(res.detail || res.error || "Could not import report.", "error");
          }, true);
          return;
        }
      } catch (_) {}
      // Graceful fallback: open local file picker immediately
      showBanner("No Ventoy USB reports found — opening local file browser (.json / .html / .zip)…", "warn");
      triggerLocalBenchPicker();
    }, true);
  }

  function triggerLocalBenchPicker() {
    let inp = document.getElementById("gdeBenchFileInput");
    if (!inp) {
      inp = document.createElement("input");
      inp.type = "file";
      inp.id = "gdeBenchFileInput";
      inp.accept = ".json,.html,.txt,.zip";
      inp.style.display = "none";
      document.body.appendChild(inp);
      inp.addEventListener("change", async () => {
        const f = inp.files?.[0];
        if (!f) return;
        const fd = new FormData();
        fd.append("file", f);
        try {
          const r = await fetch("/api/files/parse", { method: "POST", body: fd });
          const j = await r.json();
          if (r.ok && j.ok) {
            showBanner(`Loaded local Bench file "${f.name}" (${(j.content || "").length} chars parsed).`, "ok");
            toast(`Imported ${f.name}`, "ok");
          } else {
            showBanner(j.error || `Failed to parse ${f.name}`, "error");
          }
        } catch (err) {
          showBanner(`Local import error: ${err}`, "error");
        } finally {
          inp.value = "";
        }
      });
    }
    inp.click();
  }

  // 2-5. Clean Modal Picker replacing raw browser prompt() for Diff Reports & Customer Summary
  function openReportModal(title, reports, onSelect, allowLocalBrowse = false) {
    const bd = ensureModal();
    bd.querySelector("#gdeModalTitle").textContent = title;
    const body = bd.querySelector("#gdeModalBody");
    body.innerHTML = `
      ${allowLocalBrowse ? `<button type="button" class="gde-btn primary" id="gdeBrowseLocalBtn" style="margin-bottom:8px;">📂 Browse Local Report File (.json/.html/.zip)</button>` : ""}
      ${reports.length ? reports.map((r, i) => `
        <div class="gde-report-item">
          <div>
            <strong>${r.name || r.filename || r.id || `Report ${i + 1}`}</strong>
            <div style="font-size:11px;color:#9db0cb;">${r.date || r.modified || r.device || ""}</div>
          </div>
          <button type="button" class="gde-btn primary gde-pick-btn" data-idx="${i}">Select</button>
        </div>
      `).join("") : `<div style="color:#9db0cb;padding:8px 0;">No Bench reports detected on USB yet. Connect a Ventoy USB or browse a local file.</div>`}
      <div id="gdeModalOutput" style="margin-top:10px;white-space:pre-wrap;font-size:12px;"></div>
    `;
    body.querySelector("#gdeBrowseLocalBtn")?.addEventListener("click", () => {
      bd.classList.add("hidden");
      triggerLocalBenchPicker();
    });
    body.querySelectorAll(".gde-pick-btn").forEach((b) => {
      b.addEventListener("click", async () => {
        const rep = reports[Number(b.dataset.idx)];
        await onSelect(rep, body.querySelector("#gdeModalOutput"));
      });
    });
    bd.classList.remove("hidden");
  }

  function enhanceDiffAndCustomerBtns() {
    const diffBtn = document.getElementById("benchDiffBtn");
    if (diffBtn && !diffBtn.dataset.gdeBound) {
      diffBtn.dataset.gdeBound = "1";
      diffBtn.addEventListener("click", async (e) => {
        e.stopImmediatePropagation();
        const r = await fetch("/api/bench/reports/structured").catch(() => null);
        const j = r ? await r.json().catch(() => ({})) : {};
        const reps = j.reports || [];
        if (reps.length < 2) {
          showBanner("Need at least 2 structured Bench reports on USB to diff Before vs. After.", "warn");
          openReportModal("Diff Bench Reports (Need 2+ Reports)", reps, async () => {}, true);
          return;
        }
        openReportModal("Diff Latest vs. Selected Report", reps, async (rep, out) => {
          const other = reps.find((x) => (x.path || x.filename) !== (rep.path || rep.filename)) || reps[0];
          const dr = await fetch("/api/bench/diff", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ before: other.path || other.filename, after: rep.path || rep.filename }),
          });
          const dj = await dr.json().catch(() => ({}));
          out.textContent = dr.ok ? JSON.stringify(dj, null, 2) : (dj.detail || dj.error || "Diff failed.");
        });
      }, true);
    }

    const custBtn = document.getElementById("benchCustomerBtn");
    if (custBtn && !custBtn.dataset.gdeBound) {
      custBtn.dataset.gdeBound = "1";
      custBtn.addEventListener("click", async (e) => {
        e.stopImmediatePropagation();
        const r = await fetch("/api/bench/reports/structured").catch(() => null);
        const j = r ? await r.json().catch(() => ({})) : {};
        const reps = j.reports || [];
        openReportModal("Generate Customer Health Summary", reps, async (rep, out) => {
          const cr = await fetch("/api/bench/customer-summary", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ report_path: rep.path || rep.filename }),
          });
          const cj = await cr.json().catch(() => ({}));
          if (cr.ok) {
            out.innerHTML = `<div style="padding:10px;border-radius:8px;background:rgba(0,0,0,0.28);border:1px solid rgba(255,255,255,0.12);">${cj.summary || cj.markdown || JSON.stringify(cj, null, 2)}</div>
              <button type="button" class="gde-btn primary" style="margin-top:8px;" onclick="window.print()">Print Summary</button>`;
          } else {
            out.textContent = cj.detail || cj.error || "Could not generate summary.";
          }
        }, true);
      }, true);
    }
  }

  // 2-6. Intuitive Add Node: Inline 6-Digit Code + Real Server-Side Multi-Port Test (:8420/:8421/:8790)
  function enhanceAddNodeForm() {
    const kitBtn = document.getElementById("meshExportKitBtn");
    if (kitBtn) {
      kitBtn.textContent = "📦 Offline USB Kit (.zip)";
      kitBtn.title = "Optional offline USB zip only needed for air-gapped PCs without Wi-Fi";
    }
    const form = document.getElementById("meshAddForm");
    if (!form || form.dataset.gdeEnhanced) return;
    form.dataset.gdeEnhanced = "1";
    const bar = document.createElement("div");
    bar.className = "gde-choices";
    bar.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;";
    bar.innerHTML = `
      <button type="button" class="gde-btn" id="gdeShowMyCodeBtn">🔑 Show My 6-Digit Code</button>
      <button type="button" class="gde-btn" id="gdeTestHostBtn">📡 Test Connection</button>
    `;
    const codeBox = document.createElement("div");
    codeBox.id = "gdeInlineCodeBox";
    codeBox.style.cssText = "display:none;padding:8px 10px;margin-bottom:8px;background:rgba(20,184,166,0.12);border:1px solid rgba(20,184,166,0.4);border-radius:8px;font-size:12px;color:#e2e8f0;";
    form.prepend(codeBox);
    form.prepend(bar);

    bar.querySelector("#gdeShowMyCodeBtn")?.addEventListener("click", async () => {
      codeBox.style.display = "block";
      codeBox.textContent = "Generating 6-digit pairing code…";
      try {
        const r = await fetch("/api/pair/universal");
        const d = await r.json();
        const code = d.code || d.pin || d.pair_code || "Check Settings → Pair";
        const host = d.lan_url || d.host_url || d.url || `http://${location.hostname}:8420`;
        codeBox.innerHTML =
          `<div style="font-size:11px;color:#94a3b8;">On your second device, open <b>Mesh → + Add Node</b> and enter this host (or scan QR in Settings):</div>` +
          `<div style="font-size:18px;font-weight:800;letter-spacing:3px;color:#5eead4;margin:4px 0;">${code}</div>` +
          `<div style="font-size:11.5px;color:#cbd5e1;">Host: <code>${host}</code></div>`;
      } catch (err) {
        codeBox.textContent = `Could not generate code: ${err}`;
      }
    });

    bar.querySelector("#gdeTestHostBtn")?.addEventListener("click", async () => {
      const host = (document.getElementById("meshAddHost")?.value || "").trim();
      if (!host) { showBanner("Enter the other device's IP or Tailscale IP first.", "warn"); return; }
      showBanner(`Testing ${host} across ports :8420, :8421 & :8790…`, "info");
      try {
        const r = await fetch("/api/mesh/test-host", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ host }),
        });
        const d = await r.json();
        if (d.ok) {
          window.__gemmaLastDetectedPort = d.port || 8420;
          const nameInp = document.getElementById("meshAddName");
          if (nameInp && !nameInp.value.trim() && d.name) nameInp.value = d.name;
          showBanner(`✓ ${d.message} Click Save to pair!`, "ok");
        } else {
          showBanner(d.error || `Could not reach ${host}.`, "error");
        }
      } catch (err) {
        showBanner(`Test failed: ${err}`, "error");
      }
    });
  }

  function boot() {
    injectStyles();
    ensurePills();
    ensureBanner();
    enhanceScanBtn();
    enhancePairKitBtn();
    enhanceImportBenchBtn();
    enhanceDiffAndCustomerBtns();
    enhanceAddNodeForm();
    refreshStatusPills();
    setInterval(refreshStatusPills, 15000);
  }

  setTimeout(boot, 1100);

  /* v12.3.4: Automatic OS Firewall Check + Desktop pkexec + Game Mode In-App Unlock */
  async function checkAndRenderFirewallBanner(container) {
    if (!container) return;
    try {
      const resp = await fetch("/api/mesh/firewall-status");
      if (!resp.ok) return;
      const st = await resp.json();
      const existing = document.getElementById("gemmaFirewallBanner");
      if (!st.active || st.open) {
        if (existing) existing.remove();
        return;
      }
      const ports = (st.missing_ports || ["8420/tcp", "48420/udp"]).join(", ");
      const banner = existing || document.createElement("div");
      banner.id = "gemmaFirewallBanner";
      banner.style.cssText =
        "margin:8px 0 10px;padding:10px 12px;border-radius:10px;" +
        "background:rgba(245,158,11,0.12);border:1px solid rgba(245,158,11,0.45);" +
        "display:flex;flex-direction:column;gap:8px;font-size:12.5px;";

      const renderButtonMode = (subMsg) => {
        const gmHint = st.in_game_mode ? " · Game Mode detected" : "";
        banner.innerHTML =
          `<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">` +
          `<div><strong>🛡️ ${st.firewall || "OS"} Firewall is blocking LAN pairing</strong> ` +
          `<span style="opacity:.85;">(${subMsg || "closed: " + ports}${gmHint})</span></div>` +
          `<button type="button" id="gemmaOpenFwBtn" style="padding:6px 12px;border-radius:8px;border:none;` +
          `background:#f59e0b;color:#111;font-weight:700;cursor:pointer;">🔓 Allow LAN Pairing Now</button>` +
          `</div>`;
        const btn = banner.querySelector("#gemmaOpenFwBtn");
        if (btn) {
          btn.addEventListener("click", async () => {
            if (st.in_game_mode || st.has_polkit_agent === false) {
              renderPasswordMode("Game Mode has no system password popup — enter your Linux password once to open ports permanently:");
              return;
            }
            btn.disabled = true;
            btn.textContent = "⏳ Waiting for OS permission…";
            try {
              const r = await fetch("/api/mesh/open-firewall", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({}),
              });
              const res = await r.json();
              if (res.ok) {
                showUnlockedAndRescan();
              } else if (res.needs_password) {
                renderPasswordMode(res.message || "Enter your Linux password to open LAN pairing ports:");
              } else {
                renderButtonMode(res.message || "Permission prompt was cancelled.");
              }
            } catch (_) {
              renderButtonMode("Could not reach backend — retry.");
            }
          });
        }
      };

      const renderPasswordMode = (hintText) => {
        banner.innerHTML =
          `<div><strong>🔓 Unlock LAN Pairing (${ports})</strong></div>` +
          `<div style="font-size:12px;opacity:.88;">${hintText}</div>` +
          `<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">` +
          `<input type="password" id="gemmaFwPassInput" placeholder="Linux user password…" autocomplete="current-password" ` +
          `style="flex:1;min-width:160px;padding:7px 10px;border-radius:8px;border:1px solid rgba(245,158,11,0.55);background:rgba(15,23,42,0.9);color:#f8fafc;font-size:13px;" />` +
          `<button type="button" id="gemmaFwPassSubmit" style="padding:7px 14px;border-radius:8px;border:none;background:#10b981;color:#052e16;font-weight:700;cursor:pointer;">🔓 Unlock &amp; Scan</button>` +
          `<button type="button" id="gemmaFwPassCancel" style="padding:7px 10px;border-radius:8px;border:1px solid rgba(148,163,184,0.35);background:transparent;color:#cbd5e1;cursor:pointer;">Cancel</button>` +
          `</div>`;
        const inp = banner.querySelector("#gemmaFwPassInput");
        const sub = banner.querySelector("#gemmaFwPassSubmit");
        const can = banner.querySelector("#gemmaFwPassCancel");
        if (inp) inp.focus();
        const doSubmit = async () => {
          const pw = (inp && inp.value) || "";
          if (!pw) {
            if (inp) inp.focus();
            return;
          }
          sub.disabled = true;
          sub.textContent = "⏳ Opening ports…";
          try {
            const r = await fetch("/api/mesh/open-firewall", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ password: pw }),
            });
            if (inp) inp.value = "";
            const res = await r.json();
            if (res.ok) {
              showUnlockedAndRescan();
            } else {
              renderPasswordMode(res.message || "Incorrect password — please try again.");
            }
          } catch (_) {
            if (inp) inp.value = "";
            renderPasswordMode("Unlock request failed — please try again.");
          }
        };
        if (sub) sub.addEventListener("click", doSubmit);
        if (inp) inp.addEventListener("keydown", (ev) => { if (ev.key === "Enter") doSubmit(); });
        if (can) can.addEventListener("click", () => renderButtonMode());
      };

      const showUnlockedAndRescan = () => {
        banner.style.background = "rgba(16,185,129,0.14)";
        banner.style.borderColor = "rgba(16,185,129,0.5)";
        banner.innerHTML = "<div>✅ <strong>LAN pairing ports opened permanently!</strong> Re-scanning your network now…</div>";
        setTimeout(() => {
          banner.remove();
          const scanBtn = document.getElementById("meshScanBtn");
          if (scanBtn) scanBtn.click();
        }, 900);
      };

      if (!existing) {
        container.parentNode.insertBefore(banner, container);
        renderButtonMode();
      }
    } catch (_) {}
  }

  document.addEventListener("DOMContentLoaded", () => {
    const listEl = document.getElementById("meshNodeList");
    if (listEl) checkAndRenderFirewallBanner(listEl);
    const scanBtn = document.getElementById("meshScanBtn");
    if (scanBtn) {
      scanBtn.addEventListener("click", () => {
        const el = document.getElementById("meshNodeList");
        if (el) checkAndRenderFirewallBanner(el);
      });
    }
  });

})();
