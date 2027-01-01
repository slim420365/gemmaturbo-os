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
      '<div style="background:#0b1222;border:1px solid #1e3a5f;border-radius:10px;padding:10px 12px;margin:8px 0 10px;">' +
      '<strong style="color:#38bdf8;font-size:13px;">Debug Capture &amp; Master Bundle (.zip)</strong>' +
      '<div style="font-size:11.5px;color:#94a3b8;margin-top:2px;">Exports one master .zip to ~/Downloads/ with your description, full startup-to-now service logs, and chosen recording level.</div>' +
      '<label style="margin-top:8px;">Privacy / Capture Level</label>' +
      '<select id="gb-rec-level">' +
      '<option value="logs_only">Level 1: Logs + Text Description Only (No Recording)</option>' +
      '<option value="audio_only">Level 2: Voice Note + Logs (Microphone Only, No Screen)</option>' +
      '<option value="screen_only">Level 3: Screen Only + Logs (No Microphone)</option>' +
      '<option value="screen_and_mic" selected>Level 4: Screen + Microphone + Logs (Full Walkthrough)</option>' +
      '</select>' +
      '<label style="margin-top:8px;">Quick Problem Description (Optional — saved in 01_problem_description.txt)</label>' +
      '<textarea id="gb-rec-note" rows="2" placeholder="Briefly describe what happened or what you expected..."></textarea>' +
      '<div class="gb-row" style="margin-top:8px;">' +
      '<button type="button" class="gb-btn" id="gb-rec-toggle" style="background:#dc2626;border-color:#ef4444;">Start Capture (Screen + Mic)</button>' +
      '<button type="button" class="gb-btn" id="gb-rec-open" style="display:none;">Open Downloads Folder</button>' +
      '</div><div id="gb-rec-status" style="font-size:11.5px;color:#94a3b8;margin-top:6px;"></div></div>' +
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
      '<button type="button" class="gb-btn gb-btn-green" id="gb-export-txt">Export Full Service Log (.txt)</button>' +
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
            "Recorded " + (d.report ? d.report.report_id : "bug") + "! Click 'Export Full Service Log (.txt)' to download for Gemini.";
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

    var _recActive = false, _recMode = null, _recLevel = "screen_and_mic", _recTimer = null, _recStart = 0, _mediaRec = null, _recChunks = [], _recStreams = [];
    var recBtn = document.getElementById("gb-rec-toggle");
    var recStatus = document.getElementById("gb-rec-status");
    var recOpen = document.getElementById("gb-rec-open");
    var recLevelEl = document.getElementById("gb-rec-level");
    var recNoteEl = document.getElementById("gb-rec-note");

    function _btnLabelForLevel(lv) {
      if (lv === "logs_only") return "Export Master Debug Bundle (.zip)";
      if (lv === "audio_only") return "Start Voice Note Recording";
      if (lv === "screen_only") return "Start Screen Recording (No Mic)";
      return "Start Capture (Screen + Mic)";
    }
    function _fmtTime(sec) {
      var m = Math.floor(sec / 60), s = Math.floor(sec % 60);
      return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s;
    }
    function _getDesc() {
      var n = (recNoteEl && recNoteEl.value || "").trim();
      var d = (document.getElementById("gb-desc") && document.getElementById("gb-desc").value || "").trim();
      return n || d;
    }
    function _setRecUI(active) {
      _recActive = active;
      if (recLevelEl) recLevelEl.disabled = active;
      if (active) {
        _recStart = Date.now();
        recBtn.textContent = "Finish & Export Master .zip (00:00)";
        recBtn.style.background = "#b91c1c";
        if (_recTimer) clearInterval(_recTimer);
        _recTimer = setInterval(function () {
          recBtn.textContent = "Finish & Export Master .zip (" + _fmtTime((Date.now() - _recStart) / 1000) + ")";
        }, 1000);
      } else {
        if (_recTimer) { clearInterval(_recTimer); _recTimer = null; }
        var lv = recLevelEl ? recLevelEl.value : "screen_and_mic";
        recBtn.textContent = _btnLabelForLevel(lv);
        recBtn.style.background = lv === "logs_only" ? "#059669" : "#dc2626";
      }
    }
    if (recLevelEl) {
      recLevelEl.addEventListener("change", function () { if (!_recActive) _setRecUI(false); });
    }
    recOpen.addEventListener("click", function () {
      _origFetch("/api/debug/record/open-folder", { method: "POST" }).catch(function () {});
    });
    recBtn.addEventListener("click", function () {
      var lv = recLevelEl ? recLevelEl.value : "screen_and_mic";
      var title = (document.getElementById("gb-title").value || "").trim();
      var desc = _getDesc();
      if (!_recActive) {
        _recLevel = lv;
        recStatus.textContent = lv === "logs_only" ? "Building master debug .zip bundle..." : "Starting capture...";
        _origFetch("/api/debug/record/start", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ level: lv, mic: lv === "screen_and_mic" || lv === "audio_only", title: title, description: desc })
        }).then(function (r) { return r.json(); }).then(function (d) {
          if (d.mode === "instant") {
            recStatus.textContent = "Saved master bundle to ~/Downloads/: " + d.bundle_name;
            recOpen.style.display = "inline-block";
          } else if (d.mode === "native") {
            _recMode = "native";
            _setRecUI(true);
            recStatus.textContent = "Recording (" + lv + " via " + d.backend + "). Tap Finish to export one master .zip.";
          } else {
            _recMode = "browser";
            var startStream = (lv === "audio_only")
              ? navigator.mediaDevices.getUserMedia({ audio: true })
              : navigator.mediaDevices.getDisplayMedia({ video: true, audio: lv === "screen_and_mic" });
            startStream.then(function (primary) {
              _recStreams = [primary];
              var tracks = primary.getTracks().slice();
              var finishStart = function () {
                var combined = new MediaStream(tracks);
                _recChunks = [];
                var mime = (lv === "audio_only")
                  ? (MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm")
                  : (MediaRecorder.isTypeSupported("video/webm;codecs=vp8,opus") ? "video/webm;codecs=vp8,opus" : "video/webm");
                _mediaRec = new MediaRecorder(combined, { mimeType: mime });
                _mediaRec.ondataavailable = function (e) { if (e.data && e.data.size > 0) _recChunks.push(e.data); };
                _mediaRec.onstop = function () {
                  _recStreams.forEach(function (s) { s.getTracks().forEach(function (t) { t.stop(); }); });
                  var blob = new Blob(_recChunks, { type: mime });
                  var finalDesc = _getDesc();
                  recStatus.textContent = "Packaging master debug .zip bundle (description + full logs + recording)...";
                  _origFetch("/api/debug/record/upload?level=" + encodeURIComponent(lv) + "&ext=webm&title=" + encodeURIComponent(title) + "&description=" + encodeURIComponent(finalDesc), {
                    method: "POST", body: blob
                  }).then(function (r) { return r.json(); }).then(function (res) {
                    recStatus.textContent = "Saved master bundle to ~/Downloads/: " + res.bundle_name;
                    recOpen.style.display = "inline-block";
                  });
                };
                _mediaRec.start(500);
                _setRecUI(true);
                recStatus.textContent = "Recording (" + lv + "). Tap Finish to export one master .zip.";
              };
              if (lv === "screen_and_mic" && navigator.mediaDevices.getUserMedia) {
                navigator.mediaDevices.getUserMedia({ audio: true }).then(function (micStream) {
                  _recStreams.push(micStream);
                  micStream.getAudioTracks().forEach(function (t) { tracks.push(t); });
                  finishStart();
                }).catch(finishStart);
              } else {
                finishStart();
              }
            }).catch(function (err) {
              recStatus.textContent = "Capture canceled or unavailable: " + err;
            });
          }
        }).catch(function (err) {
          recStatus.textContent = "Failed to start capture: " + err;
        });
      } else {
        _setRecUI(false);
        if (_recMode === "native") {
          recStatus.textContent = "Finalizing master debug .zip bundle (description + full logs + recording)...";
          _origFetch("/api/debug/record/stop", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ title: title, description: desc })
          }).then(function (r) { return r.json(); }).then(function (res) {
            recStatus.textContent = "Saved master bundle to ~/Downloads/: " + (res.bundle_name || "Gemma-Debug-Bundle.zip");
            recOpen.style.display = "inline-block";
          });
        } else if (_mediaRec && _mediaRec.state !== "inactive") {
          _mediaRec.stop();
        }
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", _injectUI);
  } else {
    _injectUI();
  }
})();

/* Gemma Suite v12.8.0 — Opt-In 60s Rolling Replay Mode + 1-Click Mesh-Wide Debug Bundle */
(function () {
  if (window.__gemmaV1280ReplayMeshLoaded) return;
  window.__gemmaV1280ReplayMeshLoaded = true;
  var _f = window.fetch ? window.fetch.bind(window) : null;
  if (!_f) return;

  function _mountPanel() {
    var modal = document.getElementById("gemma-bug-modal");
    if (!modal || document.getElementById("gb-v1280-panel")) return;
    var box = document.createElement("div");
    box.id = "gb-v1280-panel";
    box.style.cssText = "margin-top:12px;padding:10px 12px;border-radius:10px;background:#020617;border:1px solid #334155;";
    box.innerHTML =
      '<div style="font-weight:700;font-size:12.5px;color:#38bdf8;margin-bottom:6px;">60-Second Rolling Replay Buffer (Opt-In · Zero RAM When Off) & Mesh-Wide Bundle</div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">' +
      '  <button type="button" id="gb-replay-toggle" style="padding:7px 11px;border-radius:8px;border:1px solid #38bdf8;background:#0f172a;color:#e2e8f0;font:600 12px/1 system-ui;cursor:pointer;">Enable Debug Replay Mode (60s)</button>' +
      '  <button type="button" id="gb-replay-save" style="display:none;padding:7px 11px;border-radius:8px;border:1px solid #f59e0b;background:#b45309;color:#fff;font:600 12px/1 system-ui;cursor:pointer;">Save Last 60s Now (Ctrl+Shift+R)</button>' +
      '  <button type="button" id="gb-mesh-collect" style="padding:7px 11px;border-radius:8px;border:1px solid #34d399;background:#065f46;color:#fff;font:600 12px/1 system-ui;cursor:pointer;">Collect Mesh-Wide Bundle (.zip)</button>' +
      '</div>' +
      '<input id="gb-mesh-peers" placeholder="Optional extra peer IPs (comma-separated, e.g. 100.115.148.83:8787) — Tailscale peers auto-discovered" style="margin-top:8px;width:100%;box-sizing:border-box;background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:6px 8px;font-size:12px;" />' +
      '<div id="gb-v1280-status" style="margin-top:6px;font-size:11.5px;color:#94a3b8;">Replay Mode is OFF (zero overhead). Enable when reproducing a bug.</div>';
    modal.appendChild(box);

    var rToggle = document.getElementById("gb-replay-toggle");
    var rSave = document.getElementById("gb-replay-save");
    var mBtn = document.getElementById("gb-mesh-collect");
    var st = document.getElementById("gb-v1280-status");
    var isOn = false;

    function _syncStatus() {
      _f("/api/debug/replay/status").then(function (r) { return r.json(); }).then(function (d) {
        isOn = !!(d && d.active);
        rToggle.textContent = isOn ? "Disable Replay Mode (Free RAM)" : "Enable Debug Replay Mode (60s)";
        rToggle.style.background = isOn ? "#7f1d1d" : "#0f172a";
        rSave.style.display = isOn ? "inline-block" : "none";
        if (isOn) st.textContent = "Replay Mode ACTIVE (" + d.level + ", " + d.sample_count + " telemetry frames). Press Ctrl+Shift+R anytime to save last 60s.";
      }).catch(function () {});
    }
    _syncStatus();

    rToggle.addEventListener("click", function () {
      if (!isOn) {
        var selEl = document.getElementById("gb-rec-level");
        var cardEl = document.querySelector(".gb-priv-card.active, input[name='gb-privacy']:checked");
        var lvl = (selEl && selEl.value) || (cardEl && (cardEl.getAttribute("data-level") || cardEl.value)) || "logs_only";
        st.textContent = "Enabling 60s rolling replay buffer (" + lvl + ")...";
        _f("/api/debug/replay/enable", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ level: lvl }) })
          .then(function (r) { return r.json(); }).then(function () { _syncStatus(); });
      } else {
        st.textContent = "Disabling Replay Mode and freeing buffer...";
        _f("/api/debug/replay/disable", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
          .then(function (r) { return r.json(); }).then(function () {
            isOn = false;
            rToggle.textContent = "Enable Debug Replay Mode (60s)";
            rToggle.style.background = "#0f172a";
            rSave.style.display = "none";
            st.textContent = "Replay Mode OFF (zero overhead).";
          });
      }
    });

    function _doSave60() {
      var descEl = document.getElementById("gb-rec-note") || document.getElementById("gb-desc");
      st.textContent = "Saving last 60s rolling replay + full logs into ~/Downloads/...";
      _f("/api/debug/replay/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description: descEl ? descEl.value : "" })
      }).then(function (r) { return r.json(); }).then(function (res) {
        st.textContent = res && res.ok ? ("Saved 60s Replay Bundle to ~/Downloads/: " + res.bundle_name + " (" + res.size_kb + " KB)") : "Replay save failed.";
      });
    }
    rSave.addEventListener("click", _doSave60);

    mBtn.addEventListener("click", function () {
      var descEl = document.getElementById("gb-rec-note") || document.getElementById("gb-desc");
      var peersVal = (document.getElementById("gb-mesh-peers") || {}).value || "";
      st.textContent = "Collecting logs & telemetry across all reachable mesh devices (iMac, Thor, Tailscale)...";
      _f("/api/debug/mesh/collect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description: descEl ? descEl.value : "", extra_peers: peersVal })
      }).then(function (r) { return r.json(); }).then(function (res) {
        if (res && res.ok) {
          st.textContent = "Saved Mesh-Wide Bundle to ~/Downloads/: " + res.bundle_name + " (" + res.peers_reachable + "/" + res.peers_discovered + " remote peers + local node, " + res.size_kb + " KB)";
        } else {
          st.textContent = "Mesh collection error.";
        }
      });
    });

    window.addEventListener("keydown", function (ev) {
      if (isOn && ev.ctrlKey && ev.shiftKey && (ev.key === "R" || ev.key === "r")) {
        ev.preventDefault();
        _doSave60();
      }
    });
  }

  var obs = new MutationObserver(_mountPanel);
  obs.observe(document.documentElement, { childList: true, subtree: true });
  setTimeout(_mountPanel, 600);
})();

