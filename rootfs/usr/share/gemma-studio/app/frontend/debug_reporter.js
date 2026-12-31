/* Gemma Suite v12.3.4 — Automatic Browser Error/Miscommunication Capture & Instant Bug Reporter */
(function () {
  if (window.__gemmaDebugReporterLoaded) return;
  window.__gemmaDebugReporterLoaded = true;

  var _origFetch = window.fetch ? window.fetch.bind(window) : null;
  var _recentErrors = 0;

  function _sendClientError(payload) {
    if (!_origFetch) return;
    try {
      payload.user_agent = navigator.userAgent || "";
      payload.url = window.location.href || "";
      _origFetch("/api/debug/client-error", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        keepalive: true
      }).catch(function () {});
      _recentErrors += 1;
      _updateBadge();
    } catch (_e) {}
  }

  window.addEventListener("error", function (ev) {
    _sendClientError({
      level: "crash",
      category: "js_error",
      message: (ev && ev.message) || "Uncaught JS error",
      source: (ev && ev.filename) || "",
      line: ev && ev.lineno,
      col: ev && ev.colno,
      stack: (ev && ev.error && ev.error.stack) || ""
    });
  });

  window.addEventListener("unhandledrejection", function (ev) {
    var r = ev && ev.reason;
    _sendClientError({
      level: "error",
      category: "unhandled_promise",
      message: (r && (r.message || String(r))) || "Unhandled promise rejection",
      stack: (r && r.stack) || ""
    });
  });

  if (_origFetch) {
    window.fetch = function (input, init) {
      var urlStr = typeof input === "string" ? input : (input && input.url) || "";
      if (urlStr.indexOf("/api/debug/") !== -1) {
        return _origFetch(input, init);
      }
      return _origFetch(input, init).then(
        function (resp) {
          if (resp && resp.status >= 500) {
            _sendClientError({
              level: "error",
              category: "miscommunication",
              message: "API HTTP " + resp.status + " on " + urlStr,
              status: resp.status
            });
          }
          return resp;
        },
        function (err) {
          _sendClientError({
            level: "error",
            category: "miscommunication",
            message: "Network failure on " + urlStr + ": " + ((err && err.message) || String(err)),
            stack: (err && err.stack) || ""
          });
          throw err;
        }
      );
    };
  }

  function _updateBadge() {
    var b = document.getElementById("gemma-bug-badge");
    if (!b) return;
    if (_recentErrors > 0) {
      b.textContent = String(_recentErrors);
      b.style.display = "inline-flex";
    } else {
      b.style.display = "none";
    }
  }

  function _injectUI() {
    if (document.getElementById("gemma-bug-fab")) return;

    var st = document.createElement("style");
    st.textContent =
      "#gemma-bug-fab{position:fixed;right:14px;bottom:14px;z-index:9998;display:flex;align-items:center;gap:6px;" +
      "padding:8px 13px;border-radius:999px;border:1px solid rgba(148,163,184,0.35);background:rgba(15,23,42,0.92);" +
      "color:#f8fafc;font:600 12.5px/1 system-ui,-apple-system,sans-serif;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,0.35);}" +
      "#gemma-bug-fab:hover{background:#1e293b;border-color:#38bdf8;}" +
      "#gemma-bug-badge{display:none;align-items:center;justify-content:center;min-width:18px;height:18px;padding:0 5px;" +
      "border-radius:999px;background:#ef4444;color:#fff;font-size:11px;font-weight:700;}" +
      "#gemma-bug-modal-bg{display:none;position:fixed;inset:0;z-index:9999;background:rgba(2,6,23,0.72);" +
      "align-items:center;justify-content:center;padding:16px;}" +
      "#gemma-bug-modal{width:min(640px,96vw);max-height:90vh;overflow:auto;background:#0f172a;color:#e2e8f0;" +
      "border:1px solid #334155;border-radius:14px;padding:18px 20px;box-shadow:0 20px 60px rgba(0,0,0,0.55);" +
      "font-family:system-ui,-apple-system,sans-serif;}" +
      "#gemma-bug-modal h3{margin:0 0 8px;font-size:17px;color:#f8fafc;}" +
      "#gemma-bug-modal label{display:block;font-size:12px;color:#94a3b8;margin:10px 0 4px;}" +
      "#gemma-bug-modal input,#gemma-bug-modal select,#gemma-bug-modal textarea{width:100%;box-sizing:border-box;" +
      "background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:8px 10px;font:13px/1.4 system-ui,sans-serif;}" +
      ".gb-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;}" +
      ".gb-btn{padding:8px 13px;border-radius:8px;border:1px solid #334155;background:#1e293b;color:#f8fafc;font-weight:600;font-size:12.5px;cursor:pointer;}" +
      ".gb-btn-primary{background:#2563eb;border-color:#3b82f6;}" +
      ".gb-btn-green{background:#059669;border-color:#10b981;}" +
      ".gb-logbox{margin-top:12px;max-height:170px;overflow:auto;background:#020617;border:1px solid #1e293b;border-radius:8px;padding:8px;font:11.5px/1.45 monospace;color:#cbd5e1;}";
    document.head.appendChild(st);

    var fab = document.createElement("button");
    fab.id = "gemma-bug-fab";
    fab.type = "button";
    fab.title = "Report a Bug or Export Diagnostic Logs (Ctrl+Shift+B)";
    fab.innerHTML = '<span>Report Bug / Logs</span><span id="gemma-bug-badge">0</span>';
    document.body.appendChild(fab);

    var bg = document.createElement("div");
    bg.id = "gemma-bug-modal-bg";
    bg.innerHTML =
      '<div id="gemma-bug-modal">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;">' +
      '<h3>Instant Bug Report &amp; Diagnostic Logs</h3>' +
      '<button type="button" class="gb-btn" id="gb-close">Close</button></div>' +
      '<div id="gb-stats" style="font-size:12px;color:#94a3b8;margin-bottom:6px;">Loading log status...</div>' +
      '<div class="gb-row" style="margin-top:4px;">' +
      '<div style="flex:1;min-width:160px;"><label>Category</label><select id="gb-cat">' +
      '<option value="crash">Crash / Freeze</option><option value="miscommunication">Mesh / Communication Failure</option>' +
      '<option value="model">AI / Gemma Model Issue</option><option value="ui">UI / Display Glitch</option>' +
      '<option value="installer">Installer / Setup</option><option value="other">Other</option></select></div>' +
      '<div style="flex:1;min-width:140px;"><label>Severity</label><select id="gb-sev">' +
      '<option value="crash">Critical / Crash</option><option value="error" selected>Error / Broken</option>' +
      '<option value="warn">Minor / Annoyance</option></select></div></div>' +
      '<label>Short Title</label><input id="gb-title" placeholder="e.g. Thor mesh node did not reply to chat request">' +
      '<label>What happened?</label><textarea id="gb-desc" rows="3" placeholder="Describe what you clicked or ran and what failed..."></textarea>' +
      '<label>What did you expect? (optional)</label><input id="gb-exp" placeholder="e.g. Should stream Gemma 4 response from iMac">' +
      '<div class="gb-row">' +
      '<button type="button" class="gb-btn gb-btn-primary" id="gb-submit">Record Bug Report</button>' +
      '<button type="button" class="gb-btn gb-btn-green" id="gb-export-txt">Export Log File (.txt)</button>' +
      '<button type="button" class="gb-btn" id="gb-export-json">Export JSON (.json)</button>' +
      '</div>' +
      '<div id="gb-msg" style="font-size:12px;margin-top:8px;color:#34d399;"></div>' +
      '<label>Recent Auto-Captured Crashes, Errors &amp; Miscommunications</label>' +
      '<div class="gb-logbox" id="gb-logbox">Loading...</div>' +
      '</div>';
    document.body.appendChild(bg);

    function loadLogs() {
      if (!_origFetch) return;
      _origFetch("/api/debug/logs?limit=25")
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var s = d.status || {};
          document.getElementById("gb-stats").textContent =
            "Auto-logged: " + (s.total_events || 0) + " events (" + (s.crashes || 0) + " crashes, " +
            (s.errors || 0) + " errors, " + (s.miscommunications || 0) + " comm) · " +
            (s.bug_reports || 0) + " bug reports · Secrets auto-redacted";
          var box = document.getElementById("gb-logbox");
          var evs = d.events || [];
          if (!evs.length) {
            box.textContent = "No failures or crashes recorded yet. Everything is clean.";
          } else {
            box.textContent = evs.map(function (e) {
              return "[" + e.ts + "] " + String(e.level || "").toUpperCase() + " (" + e.category + "): " + e.message;
            }).join("\n");
          }
        })
        .catch(function () {});
    }

    function openModal() {
      bg.style.display = "flex";
      document.getElementById("gb-msg").textContent = "";
      loadLogs();
    }

    fab.addEventListener("click", openModal);
    document.getElementById("gb-close").addEventListener("click", function () { bg.style.display = "none"; });
    bg.addEventListener("click", function (ev) { if (ev.target === bg) bg.style.display = "none"; });
    document.addEventListener("keydown", function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && ev.shiftKey && ev.key.toLowerCase() === "b") {
        ev.preventDefault();
        openModal();
      }
    });

    document.getElementById("gb-submit").addEventListener("click", function () {
      var payload = {
        title: document.getElementById("gb-title").value.trim(),
        description: document.getElementById("gb-desc").value.trim(),
        expected: document.getElementById("gb-exp").value.trim(),
        category: document.getElementById("gb-cat").value,
        severity: document.getElementById("gb-sev").value,
        component: "gemma-studio",
        device: navigator.platform + " | " + navigator.userAgent
      };
      if (!payload.description && !payload.title) {
        document.getElementById("gb-msg").textContent = "Please enter a short description of what happened.";
        return;
      }
      _origFetch("/api/debug/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          document.getElementById("gb-msg").textContent =
            "Recorded " + (d.report ? d.report.report_id : "bug") + "! Click 'Export Log File (.txt)' to download for Gemini.";
          document.getElementById("gb-title").value = "";
          document.getElementById("gb-desc").value = "";
          document.getElementById("gb-exp").value = "";
          loadLogs();
        });
    });

    document.getElementById("gb-export-txt").addEventListener("click", function () {
      window.location.href = "/api/debug/export?format=txt";
    });
    document.getElementById("gb-export-json").addEventListener("click", function () {
      window.location.href = "/api/debug/export?format=json";
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", _injectUI);
  } else {
    _injectUI();
  }
})();
