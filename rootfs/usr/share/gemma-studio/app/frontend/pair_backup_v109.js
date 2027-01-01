/* Gemma Suite v10.9.0 — Universal QR Pairing (copy + live countdown), Encrypted Recovery Kit (Export + Restore), 6-Digit PIN Lock & Auto-Backup */
(function initV109() {
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let timerId = null;

  async function copyText(txt, btn) {
    try {
      if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(txt);
      else {
        const ta = document.createElement("textarea");
        ta.value = txt; document.body.appendChild(ta); ta.select();
        document.execCommand("copy"); ta.remove();
      }
      if (btn) { const prev = btn.textContent; btn.textContent = "Copied!"; setTimeout(() => (btn.textContent = prev), 1400); }
    } catch (_) {}
  }

  async function loadPair(box) {
    if (timerId) { clearInterval(timerId); timerId = null; }
    box.innerHTML = '<span class="muted">Generating scannable QR &amp; 6-digit code...</span>';
    try {
      const r = await fetch("/api/pair/universal");
      const d = await r.json();
      box.innerHTML =
        '<div class="v108-tabs">' +
        '<button type="button" class="v108-tab active" data-t="thin">Phone / Quest 3S</button>' +
        '<button type="button" class="v108-tab" data-t="apk">Mesh Node / APK</button>' +
        '</div>' +
        '<div class="v108-qr-box" id="v109QrPane"></div>';
      const pane = box.querySelector("#v109QrPane");
      let secsLeft = Number(d.expires_in_sec || 600);

      const render = (tab) => {
        if (tab === "thin") {
          pane.innerHTML = (d.thin_client_qr_svg || "") +
            '<div><div><strong>Open on iPhone / Quest 3S:</strong></div>' +
            '<div style="display:flex;gap:6px;align-items:center;margin-top:3px;"><code>' + esc(d.lan_url) + '</code>' +
            '<button type="button" class="tiny-btn" id="v109CopyLan">Copy</button></div>' +
            (d.tailscale_url ? '<div style="display:flex;gap:6px;align-items:center;margin-top:4px;">Tailscale: <code>' + esc(d.tailscale_url) + '</code><button type="button" class="tiny-btn" id="v109CopyTs">Copy</button></div>' : '') +
            '<div class="muted" style="font-size:11px;margin-top:4px;">Real ISO QR — zero install needed.</div></div>';
          pane.querySelector("#v109CopyLan")?.addEventListener("click", (e) => copyText(d.lan_url, e.target));
          pane.querySelector("#v109CopyTs")?.addEventListener("click", (e) => copyText(d.tailscale_url, e.target));
        } else {
          const mm = Math.floor(Math.max(0, secsLeft) / 60);
          const ss = String(Math.max(0, secsLeft) % 60).padStart(2, "0");
          pane.innerHTML = (d.apk_mesh_qr_svg || "") +
            '<div><div class="muted" style="font-size:11px;">6-Digit One-Time Code · expires in <strong id="v109Cd">' + mm + ':' + ss + '</strong></div>' +
            '<div style="display:flex;gap:8px;align-items:center;margin-top:4px;">' +
            '<span class="v108-code">' + esc(d.code) + '</span>' +
            '<button type="button" class="tiny-btn" id="v109CopyCode">Copy</button></div>' +
            '<div class="muted" style="font-size:11px;margin-top:4px;">Scan from Android APK or Mesh Node.</div></div>';
          pane.querySelector("#v109CopyCode")?.addEventListener("click", (e) => copyText(d.code, e.target));
        }
      };

      render("thin");
      timerId = setInterval(() => {
        secsLeft = Math.max(0, secsLeft - 1);
        const cd = pane.querySelector("#v109Cd");
        if (cd) {
          const mm = Math.floor(secsLeft / 60);
          const ss = String(secsLeft % 60).padStart(2, "0");
          cd.textContent = secsLeft > 0 ? (mm + ":" + ss) : "Expired";
        }
        if (secsLeft <= 0) { clearInterval(timerId); timerId = null; }
      }, 1000);

      box.querySelectorAll(".v108-tab").forEach((b) => {
        b.addEventListener("click", () => {
          box.querySelectorAll(".v108-tab").forEach((x) => x.classList.toggle("active", x === b));
          render(b.dataset.t);
        });
      });
    } catch (e) {
      box.textContent = "Pairing error: " + String(e);
    }
  }

  function injectCards() {
    if (document.getElementById("v109PairCard")) return;
    const anchor = document.querySelector("#settingsModal .modal-body, #modelSettingsModal .modal-body, .settings-body");
    if (!anchor) return;

    const card = document.createElement("div");
    card.id = "v109PairCard";
    card.className = "v108-card";
    card.innerHTML =
      '<div class="v108-row"><strong>Pair Any Device (Universal QR)</strong>' +
      '<button type="button" class="compact-btn" id="v109PairBtn">Generate QR &amp; Code</button></div>' +
      '<div id="v109PairArea" class="muted" style="font-size:11.5px;">One scan for iPhone/Quest 3S thin clients, Android APK, or Mesh Nodes.</div>';
    anchor.appendChild(card);

    const bk = document.createElement("div");
    bk.id = "v109BackupCard";
    bk.className = "v108-card";
    bk.innerHTML =
      '<div class="v108-row"><strong>Encrypted Recovery Kit &amp; Auto-Backup</strong>' +
      '<button type="button" class="compact-btn" id="v109ExportBtn">Export .gemma-backup</button></div>' +
      '<div class="v108-row"><label style="font-size:12px;"><input type="checkbox" id="v109AutoChk" /> Weekly auto-backup (keeps last 3)</label>' +
      '<button type="button" class="tiny-btn" id="v109RunNowBtn">Run Now</button></div>' +
      '<div class="v108-row" style="border-top:1px solid rgba(255,255,255,0.08);padding-top:6px;">' +
      '<input type="file" id="v109RestoreFile" accept=".gemma-backup,.json" style="font-size:11px;max-width:165px;" />' +
      '<input type="password" id="v109RestoreCode" class="compact-input" placeholder="Recovery code" style="width:130px;" />' +
      '<button type="button" class="compact-btn" id="v109RestoreBtn">Restore</button></div>' +
      '<div id="v109BkStatus" class="muted" style="font-size:11px;">Ready.</div>';
    anchor.appendChild(bk);

    const lk = document.createElement("div");
    lk.id = "v109LockCard";
    lk.className = "v108-card";
    lk.innerHTML =
      '<div class="v108-row"><strong>Local 6-Digit PIN Lock</strong>' +
      '<span id="v109LockStatus" class="muted" style="font-size:11px;">Checking...</span></div>' +
      '<div class="v108-row"><input type="password" maxlength="6" inputmode="numeric" id="v109PinInput" class="compact-input" placeholder="6-digit PIN" style="width:120px;" />' +
      '<button type="button" class="compact-btn" id="v109SetPinBtn">Set / Update PIN</button></div>';
    anchor.appendChild(lk);

    card.querySelector("#v109PairBtn").addEventListener("click", () => loadPair(card.querySelector("#v109PairArea")));

    fetch("/api/backup/auto-config").then((r) => r.json()).then((c) => {
      bk.querySelector("#v109AutoChk").checked = !!c.enabled;
    }).catch(() => {});
    bk.querySelector("#v109AutoChk").addEventListener("change", (e) => {
      fetch("/api/backup/auto-config", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: e.target.checked, interval_days: 7 }),
      }).then(() => { bk.querySelector("#v109BkStatus").textContent = e.target.checked ? "Weekly auto-backup ON." : "Auto-backup OFF."; });
    });
    bk.querySelector("#v109RunNowBtn").addEventListener("click", async () => {
      const r = await fetch("/api/backup/run-now", { method: "POST" });
      const d = await r.json();
      bk.querySelector("#v109BkStatus").textContent = d.ok ? "Saved " + d.filename + " (Recovery Code: " + d.recovery_code + ")" : ("Error: " + (d.error || "failed"));
    });
    bk.querySelector("#v109ExportBtn").addEventListener("click", async () => {
      const r = await fetch("/api/backup/export-kit", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({}) });
      const d = await r.json();
      bk.querySelector("#v109BkStatus").textContent = d.ok ? "Exported " + d.filename + " | Recovery Code: " + d.recovery_code : ("Error: " + (d.error || "failed"));
    });
    bk.querySelector("#v109RestoreBtn").addEventListener("click", async () => {
      const fileInput = bk.querySelector("#v109RestoreFile");
      const code = bk.querySelector("#v109RestoreCode").value.trim();
      const st = bk.querySelector("#v109BkStatus");
      if (!fileInput.files || !fileInput.files[0]) { st.textContent = "Choose a .gemma-backup file first."; return; }
      if (!code) { st.textContent = "Enter the recovery code/passphrase."; return; }
      try {
        const text = await fileInput.files[0].text();
        const r = await fetch("/api/backup/restore-kit", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ backup_blob: text, passphrase: code }),
        });
        const d = await r.json();
        st.textContent = d.ok ? "Restored " + (d.restored_files || []).length + " file(s) from v" + (d.suite_version || "?") : ("Restore failed: " + (d.error || "wrong code"));
      } catch (e) {
        st.textContent = "Restore error: " + String(e);
      }
    });

    fetch("/api/lock/status").then((r) => r.json()).then((s) => {
      lk.querySelector("#v109LockStatus").textContent = s.enabled ? "PIN Enabled" : "Off";
    }).catch(() => {});
    lk.querySelector("#v109SetPinBtn").addEventListener("click", async () => {
      const pin = lk.querySelector("#v109PinInput").value.trim();
      const r = await fetch("/api/lock/set-pin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pin }) });
      const d = await r.json();
      lk.querySelector("#v109LockStatus").textContent = d.ok ? "PIN Enabled" : (d.error || "Failed");
      if (d.ok) lk.querySelector("#v109PinInput").value = "";
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", injectCards);
  else injectCards();
  document.addEventListener("click", (e) => {
    if (e.target && e.target.closest("#modelSettingsBtn")) setTimeout(injectCards, 140);
  });
})();
