/* Gemma Suite v10.5.2 — Universal Mesh Fleet Rack UI (safe DOM, zero innerHTML) */
(function () {
  "use strict";

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  function platLabel(p) {
    const m = {
      linux: "Linux",
      windows: "Windows",
      macos: "macOS",
      arm_linux: "ARM Linux",
      android: "Android",
    };
    return m[p] || (p || "Node");
  }

  async function sendAction(nodeId, act, statusEl) {
    try {
      const r = await fetch("/api/rack/node/" + encodeURIComponent(nodeId) + "/action", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: act }),
      });
      const data = await r.json();
      if (statusEl) statusEl.textContent = data.ok ? (act + " OK") : (data.error || "Failed");
      setTimeout(() => loadFleet(), 350);
    } catch (_) {
      if (statusEl) statusEl.textContent = "Request failed";
    }
  }

  let drawer = null;
  let bodyWrap = null;

  async function loadFleet() {
    if (!bodyWrap) return;
    while (bodyWrap.firstChild) bodyWrap.removeChild(bodyWrap.firstChild);
    bodyWrap.appendChild(el("div", "fr-meta", "Scanning all mesh nodes & USB hub links..."));
    try {
      const r = await fetch("/api/rack/fleet");
      const data = await r.json();
      while (bodyWrap.firstChild) bodyWrap.removeChild(bodyWrap.firstChild);

      const s = data.summary || {};
      const sum = el("div", "fr-summary");
      [
        ["Online Nodes", (s.online_nodes || 0) + " / " + (s.total_nodes || 0)],
        ["RPC Ready (<3ms)", s.rpc_pool_ready || 0],
        ["USB / Direct Links", s.wired_usb_links || 0],
        ["USB Hubs", s.usb_hubs || 0],
        ["Free Mesh RAM", (s.total_free_ram_gb || 0) + " GB"],
      ].forEach(([k, v]) => {
        const box = el("div", "fr-stat");
        box.appendChild(el("div", "fr-stat-k", k));
        box.appendChild(el("div", "fr-stat-v", v));
        sum.appendChild(box);
      });
      bodyWrap.appendChild(sum);

      const usb = data.usb || {};
      const usbBar = el("div", "fr-usb-bar");
      usbBar.appendChild(el("strong", "", "USB Hub & Direct-Link Status: "));
      usbBar.appendChild(el("span", "", usb.tip || "Ready"));
      if (Array.isArray(usb.usb_network_links) && usb.usb_network_links.length > 0) {
        const names = usb.usb_network_links.map((x) => x.interface + " (" + x.kind + ")").join(", ");
        usbBar.appendChild(el("div", "fr-meta", "Active USB links: " + names));
      }
      bodyWrap.appendChild(usbBar);

      const grid = el("div", "fr-grid");
      (data.nodes || []).forEach((n) => {
        const card = el("div", "fr-card");
        const top = el("div", "fr-row");
        top.appendChild(el("div", "fr-name", n.name + " · " + platLabel(n.platform)));
        const rec = n.recommendation || "offline";
        const bCls = rec === "rpc_pool_ready" ? "fr-badge ready" : (n.online ? "fr-badge warn" : "fr-badge off");
        const bTxt = n.online ? (n.rtt_ms !== null && n.rtt_ms !== undefined ? n.rtt_ms + " ms" : "ONLINE") : "OFFLINE";
        top.appendChild(el("span", bCls, bTxt));
        card.appendChild(top);

        const metaLines = [
          "Host: " + n.host + ":" + n.port + "  |  Role: " + n.role,
          "Link: " + n.link_type + "  |  Pool: " + rec,
        ];
        if (n.ram_free_gb !== null && n.ram_free_gb !== undefined) {
          metaLines.push("RAM Free: " + n.ram_free_gb + " GB" + (n.ram_total_gb ? " / " + n.ram_total_gb + " GB" : ""));
        }
        if (n.temp_c !== null && n.temp_c !== undefined) metaLines.push("Temp: " + n.temp_c + " °C");
        if (n.battery_pct !== null && n.battery_pct !== undefined) metaLines.push("Battery: " + n.battery_pct + "%");
        metaLines.forEach((ln) => card.appendChild(el("div", "fr-meta", ln)));

        const statusLine = el("div", "fr-meta", "");
        const acts = el("div", "fr-actions");
        [["Ping", "ping"], ["Dim", "dim"], ["Wake", "wake"], ["Pause", "pause"], ["Resume", "resume"]].forEach(([lbl, a]) => {
          const b = el("button", "fr-btn" + (a === "ping" ? " primary" : ""), lbl);
          b.type = "button";
          b.addEventListener("click", () => sendAction(n.id, a, statusLine));
          acts.appendChild(b);
        });
        card.appendChild(acts);
        card.appendChild(statusLine);
        grid.appendChild(card);
      });
      bodyWrap.appendChild(grid);
    } catch (_) {
      while (bodyWrap.firstChild) bodyWrap.removeChild(bodyWrap.firstChild);
      bodyWrap.appendChild(el("div", "fr-meta", "Unable to reach /api/rack/fleet."));
    }
  }

  function init() {
    if (document.getElementById("fleetRackToggleBtn")) return;
    const btn = el("button", "", "Rack");
    btn.id = "fleetRackToggleBtn";
    btn.type = "button";
    btn.title = "Open Universal Mesh Fleet Rack";

    drawer = el("div", "");
    drawer.id = "fleetRackDrawer";
    const sheet = el("div", "fr-sheet");
    const head = el("div", "fr-head");
    head.appendChild(el("div", "fr-title", "Universal Mesh Fleet Rack"));
    const controls = el("div", "fr-actions");
    const refBtn = el("button", "fr-btn primary", "Refresh");
    refBtn.type = "button";
    refBtn.addEventListener("click", loadFleet);
    const closeBtn = el("button", "fr-btn", "Close");
    closeBtn.type = "button";
    closeBtn.addEventListener("click", () => drawer.classList.remove("open"));
    controls.appendChild(refBtn);
    controls.appendChild(closeBtn);
    head.appendChild(controls);
    sheet.appendChild(head);

    bodyWrap = el("div", "");
    sheet.appendChild(bodyWrap);
    drawer.appendChild(sheet);
    drawer.addEventListener("click", (e) => {
      if (e.target === drawer) drawer.classList.remove("open");
    });

    btn.addEventListener("click", () => {
      drawer.classList.add("open");
      loadFleet();
    });

    btn.classList.add('gs-rack-docked-hidden');
    document.body.appendChild(btn);
    document.body.appendChild(drawer);
    window.GemmaOpenFleetRack = () => {
      if (window.GemmaCloseAllPopovers) window.GemmaCloseAllPopovers('fleetRackDrawer');
      drawer.classList.add('open');
      loadFleet();
    };
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
