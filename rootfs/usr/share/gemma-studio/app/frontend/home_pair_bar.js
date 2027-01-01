/* Gemma Studio v10.5.2 — Home Screen Quick-Pair & Google Sign-In Bar
 * Places 1-click Google Drive Sync, 6-Digit Account Clone Code (Generate + Enter),
 * and 5/6-Digit LAN Mesh Pairing Code (Generate + Enter) right on the home screen
 * so Computer A and Computer B click in the exact same spot—no browser URL hunting.
 */
(() => {
  if (window.__GemmaHomePairBarLoaded) return;
  window.__GemmaHomePairBarLoaded = true;

  function injectStyles() {
    if (document.getElementById("gsHomePairBarStyles")) return;
    const style = document.createElement("style");
    style.id = "gsHomePairBarStyles";
    style.textContent = `
      #gsHomePairBar {
        display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
        margin: 8px 12px 6px 12px; padding: 9px 12px; border-radius: 12px;
        background: rgba(18, 30, 50, 0.88); border: 1px solid rgba(99, 155, 255, 0.25);
        color: #e8eef8; font-size: 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.22);
      }
      .gshpb-group {
        display: flex; flex-wrap: wrap; align-items: center; gap: 6px;
        padding: 4px 8px; border-radius: 9px; background: rgba(255,255,255,0.04);
        border: 1px solid rgba(255,255,255,0.08);
      }
      .gshpb-label { font-weight: 600; color: #b8cdf0; font-size: 11.5px; margin-right: 2px; }
      .gshpb-input {
        width: 82px; padding: 4px 7px; border-radius: 6px; font-size: 12px;
        border: 1px solid rgba(255,255,255,0.2); background: rgba(0,0,0,0.32);
        color: #fff; font-family: ui-monospace, SFMono-Regular, monospace;
      }
      .gshpb-ip { width: 122px; }
      .gshpb-btn {
        padding: 4px 10px; border-radius: 6px; font-size: 11.5px; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.08);
        color: #eef3fb; font-weight: 500; white-space: nowrap;
      }
      .gshpb-btn:hover { background: rgba(255,255,255,0.16); }
      .gshpb-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gshpb-btn.google { background: #fff; color: #1f2937; border-color: #d1d5db; font-weight: 600; }
      .gshpb-code {
        font-family: ui-monospace, SFMono-Regular, monospace; font-weight: 700;
        color: #93c5fd; background: rgba(37,99,235,0.22); border: 1px solid rgba(96,165,250,0.45);
        padding: 2px 7px; border-radius: 6px; letter-spacing: 2px; font-size: 12.5px;
      }
      .gshpb-status {
        font-size: 11.5px; color: #a7f3d0; margin-left: auto;
      }
      .gshpb-status.err { color: #fecaca; }
      .gshpb-status.warn { color: #fde68a; }
    `;
    document.head.appendChild(style);
  }

  function setStatus(text, kind = "ok") {
    const el = document.getElementById("gshpbStatus");
    if (!el) return;
    el.textContent = text;
    el.className = "gshpb-status" + (kind === "err" ? " err" : kind === "warn" ? " warn" : "");
  }

  async function refreshGoogleChip() {
    const btn = document.getElementById("gshpbGoogleBtn");
    if (!btn) return;
    try {
      const r = await fetch("/api/account/google/status");
      const st = await safeJson(r);
      if (st.signed_in) {
        btn.textContent = `Google: ${st.email || "Connected"}`;
        btn.className = "gshpb-btn primary";
        btn.title = "Signed in — click to manage Google Drive Vault Sync";
      } else {
        btn.textContent = "Sign in with Google";
        btn.className = "gshpb-btn google";
        btn.title = "One-click Sign in with Google & auto-sync your vault to Google Drive";
      }
    } catch {
      /* offline or loading */
    }
  }

  function mountBar() {
    if (document.getElementById("gsHomePairBar")) return;
    injectStyles();

    const bar = document.createElement("div");
    bar.id = "gsHomePairBar";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Quick Sign-In and Device Pairing");
    bar.innerHTML = `
      <div class="gshpb-group">
        <button type="button" class="gshpb-btn google" id="gshpbGoogleBtn">Sign in with Google</button>
      </div>
      <div class="gshpb-group" title="Clone your account settings between two computers over Wi-Fi/LAN">
        <span class="gshpb-label">6-Digit Account:</span>
        <button type="button" class="gshpb-btn primary" id="gshpbGenAccBtn">Generate</button>
        <span id="gshpbAccCodeOut" class="gshpb-code" style="display:none;"></span>
        <input type="text" class="gshpb-input" id="gshpbAccCodeIn" maxlength="6" placeholder="6-digit" aria-label="Enter 6-digit account code" />
        <input type="text" class="gshpb-input gshpb-ip" id="gshpbAccPeerIn" placeholder="192.168.1.x:8420" aria-label="Peer URL or IP" />
        <button type="button" class="gshpb-btn" id="gshpbJoinAccBtn">Enter &amp; Clone</button>
      </div>
      <div class="gshpb-group" title="Pair a second PC or handheld into your LAN compute mesh">
        <span class="gshpb-label">5/6-Digit Mesh:</span>
        <button type="button" class="gshpb-btn primary" id="gshpbGenMeshBtn">Generate</button>
        <span id="gshpbMeshCodeOut" class="gshpb-code" style="display:none;"></span>
        <input type="text" class="gshpb-input" id="gshpbMeshCodeIn" maxlength="6" placeholder="PIN" aria-label="Enter 5 or 6 digit mesh code" />
        <input type="text" class="gshpb-input gshpb-ip" id="gshpbMeshHostIn" placeholder="Peer IP" aria-label="Mesh peer IP" />
        <button type="button" class="gshpb-btn" id="gshpbJoinMeshBtn">Pair Node</button>
      </div>
      <span class="gshpb-status" id="gshpbStatus"></span>
    `;

    // Place prominently right below the main top header / topbar on the home screen
    const header = document.querySelector("header") || document.querySelector(".topbar") || document.querySelector("#topbar");
    if (header && header.parentNode) {
      header.parentNode.insertBefore(bar, header.nextSibling);
    } else {
      document.body.prepend(bar);
    }

    async function safeJson(resp) {
      const text = await resp.text();
      try { return JSON.parse(text); } catch { return { ok: false, error: text || `HTTP ${resp.status}` }; }
    }
    function snapshotLocalStorage() {
      const out = {};
      try {
        for (let i = 0; i < localStorage.length; i++) {
          const k = localStorage.key(i);
          if (!k || k.startsWith("gemma_tmp_") || k === "debug") continue;
          const v = localStorage.getItem(k);
          if (typeof v === "string" && v.length < 8192) out[k] = v;
        }
      } catch {}
      return out;
    }
    function applyLocalStorage(ls) {
      if (!ls || typeof ls !== "object") return 0;
      let c = 0;
      try {
        for (const [k, v] of Object.entries(ls)) {
          if (!k || typeof v !== "string") continue;
          localStorage.setItem(k, v);
          c++;
        }
      } catch {}
      return c;
    }

    // 1. One-click Google Sign-In button
    bar.querySelector("#gshpbGoogleBtn").addEventListener("click", async () => {
      if (typeof window.openGemmaAccountSync === "function") {
        window.openGemmaAccountSync("vault");
      }
    });

    // 2. Generate 6-digit account clone code (one-click, uses quick code as LAN passphrase)
    bar.querySelector("#gshpbGenAccBtn").addEventListener("click", async () => {
      setStatus("Generating 6-digit code…", "warn");
      try {
        const r = await fetch("/api/account/pair/create-quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ local_storage: snapshotLocalStorage() }) });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          if (res.local_storage) applyLocalStorage(res.local_storage);
          const out = bar.querySelector("#gshpbAccCodeOut");
          out.textContent = res.code;
          out.style.display = "inline-block";
          setStatus(`Share ${res.code} · ${res.host_url}`, "ok");
        } else {
          setStatus(res.error || "Could not create 6-digit code.", "err");
        }
      } catch (e) {
        setStatus(String(e), "err");
      }
    });

    // 3. Enter 6-digit account code right next to Generate
    bar.querySelector("#gshpbJoinAccBtn").addEventListener("click", async () => {
      const code = bar.querySelector("#gshpbAccCodeIn").value.trim();
      const peer = bar.querySelector("#gshpbAccPeerIn").value.trim();
      if (!code || !peer) {
        setStatus("Enter both 6-digit code & peer IP:8420", "warn");
        return;
      }
      setStatus("Cloning profile over LAN…", "warn");
      try {
        const peerUrl = peer.startsWith("http") ? peer : (peer.includes(":") ? `http://${peer}` : `http://${peer}:8420`);
        const r = await fetch("/api/account/pair/clone-from-peer", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ peer_url: peerUrl, code, passphrase: code }),
        });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          setStatus(`Cloned from ${res.source_device || peer}!`, "ok");
          refreshGoogleChip();
        } else {
          setStatus(res.error || "Clone failed.", "err");
        }
      } catch (e) {
        setStatus(String(e), "err");
      }
    });

    // 4. Generate 5/6-digit mesh code
    bar.querySelector("#gshpbGenMeshBtn").addEventListener("click", async () => {
      setStatus("Generating mesh PIN…", "warn");
      try {
        const r = await fetch("/api/cluster/pair/create", { method: "POST" });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          const out = bar.querySelector("#gshpbMeshCodeOut");
          out.textContent = res.pin;
          out.style.display = "inline-block";
          setStatus(`Mesh PIN ${res.pin} ready (5 min)`, "ok");
        } else {
          setStatus(res.error || "Could not create mesh PIN.", "err");
        }
      } catch (e) {
        setStatus(String(e), "err");
      }
    });

    // 5. Enter 5/6-digit mesh code right next to Generate
    bar.querySelector("#gshpbJoinMeshBtn").addEventListener("click", async () => {
      const pin = bar.querySelector("#gshpbMeshCodeIn").value.trim();
      const host = bar.querySelector("#gshpbMeshHostIn").value.trim();
      if (!pin || !host) {
        setStatus("Enter mesh PIN & peer IP", "warn");
        return;
      }
      setStatus("Pairing mesh node…", "warn");
      try {
        const r = await fetch("/api/cluster/pair/confirm", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pin, name: host, host, port: 8790 }),
        });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          setStatus(`Paired node ${host}!`, "ok");
        } else {
          setStatus(res.error || "Mesh pairing failed.", "err");
        }
      } catch (e) {
        setStatus(String(e), "err");
      }
    });

    refreshGoogleChip();
    setInterval(() => { if (!document.hidden) refreshGoogleChip(); }, 15000);
  }

  setTimeout(mountBar, 650);
})();
