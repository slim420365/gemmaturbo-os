/* Gemma Suite v12.3.4 — Buried Hidden Settings: Opt-In External Model Providers & Custom BYO Stage (OFF by default) */
(function () {
  if (window.__gemmaHiddenExtLoaded) return;
  window.__gemmaHiddenExtLoaded = true;

  var _state = { enabled: false, providers: {}, custom_instances: [] };

  function _esc(s) {
    return String(s || "").replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function _openHiddenModal() {
    var bg = document.getElementById("gemma-ext-modal-bg");
    if (!bg) {
      bg = document.createElement("div");
      bg.id = "gemma-ext-modal-bg";
      bg.style.cssText =
        "display:none;position:fixed;inset:0;z-index:10001;background:rgba(2,6,23,0.78);align-items:center;justify-content:center;padding:16px;";
      bg.innerHTML =
        '<div id="gemma-ext-modal" style="width:min(720px,96vw);max-height:90vh;overflow:auto;background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:14px;padding:18px 20px;font-family:system-ui,-apple-system,sans-serif;box-shadow:0 24px 64px rgba(0,0,0,0.6);">' +
        '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">' +
        '<div><h3 style="margin:0;font-size:16.5px;color:#f8fafc;">Hidden Developer Settings — External Model Providers (BYO)</h3>' +
        '<div style="font-size:11.5px;color:#94a3b8;margin-top:2px;">Optional power-user stage. OFF by default — Gemma Studio stays 100% Gemma &amp; Gemini unless you enable this.</div></div>' +
        '<button type="button" id="ge-close" style="padding:6px 11px;border-radius:8px;border:1px solid #334155;background:#1e293b;color:#f8fafc;cursor:pointer;">Close</button></div>' +
        '<div style="margin-top:12px;padding:10px 12px;background:#1e293b;border:1px solid #334155;border-radius:10px;display:flex;justify-content:space-between;align-items:center;">' +
        '<div><strong>Enable External Model Polling (Claude / OpenAI / Custom BYO)</strong><div style="font-size:11.5px;color:#94a3b8;">Shortcut: Ctrl+Shift+E · Keys stay local &amp; auto-redacted from debug logs</div></div>' +
        '<label style="display:flex;align-items:center;gap:8px;cursor:pointer;"><input type="checkbox" id="ge-enable-toggle" style="width:18px;height:18px;"><span id="ge-enable-lbl" style="font-size:12px;font-weight:700;">OFF</span></label></div>' +
        '<div id="ge-body" style="display:none;margin-top:14px;">' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px;">' +
        '<div style="background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:12px;">' +
        '<div style="font-weight:700;font-size:13px;margin-bottom:6px;">Anthropic (Claude)</div>' +
        '<input id="ge-ant-key" type="password" placeholder="Anthropic API Key (sk-ant-...)" style="width:100%;box-sizing:border-box;margin-bottom:6px;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<input id="ge-ant-model" placeholder="Model ID (e.g. claude-sonnet-4-20250514)" style="width:100%;box-sizing:border-box;margin-bottom:6px;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<div style="display:flex;gap:6px;"><button type="button" id="ge-ant-save" style="padding:6px 10px;border-radius:7px;border:none;background:#2563eb;color:#fff;cursor:pointer;font-size:12px;">Save</button>' +
        '<button type="button" id="ge-ant-test" style="padding:6px 10px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;cursor:pointer;font-size:12px;">Test</button></div></div>' +
        '<div style="background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:12px;">' +
        '<div style="font-weight:700;font-size:13px;margin-bottom:6px;">OpenAI</div>' +
        '<input id="ge-oai-key" type="password" placeholder="OpenAI API Key (sk-...)" style="width:100%;box-sizing:border-box;margin-bottom:6px;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<input id="ge-oai-model" placeholder="Model ID (e.g. gpt-4o)" style="width:100%;box-sizing:border-box;margin-bottom:6px;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<div style="display:flex;gap:6px;"><button type="button" id="ge-oai-save" style="padding:6px 10px;border-radius:7px;border:none;background:#2563eb;color:#fff;cursor:pointer;font-size:12px;">Save</button>' +
        '<button type="button" id="ge-oai-test" style="padding:6px 10px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;cursor:pointer;font-size:12px;">Test</button></div></div></div>' +
        '<div style="margin-top:12px;background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:12px;">' +
        '<div style="font-weight:700;font-size:13px;margin-bottom:6px;">Custom BYO Instance Stage (Any OpenAI-Compatible / Ollama / Self-Hosted Endpoint)</div>' +
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">' +
        '<input id="ge-byo-name" placeholder="Instance Name (e.g. Local vLLM / OpenRouter)" style="padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<select id="ge-byo-fmt" style="padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;"><option value="openai-compatible">OpenAI-Compatible (/v1)</option><option value="ollama">Ollama (/api/chat)</option><option value="anthropic">Anthropic-Compatible</option></select>' +
        '<input id="ge-byo-url" placeholder="Base URL (e.g. http://127.0.0.1:8080/v1)" style="padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<input id="ge-byo-model" placeholder="Model ID" style="padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;"></div>' +
        '<div style="display:flex;gap:6px;margin-top:6px;">' +
        '<input id="ge-byo-key" type="password" placeholder="Optional API Key" style="flex:1;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<button type="button" id="ge-byo-add" style="padding:7px 12px;border-radius:7px;border:none;background:#059669;color:#fff;cursor:pointer;font-size:12px;font-weight:600;">Add Instance</button></div>' +
        '<div id="ge-byo-list" style="margin-top:8px;font-size:12px;color:#cbd5e1;"></div></div>' +
        '<div style="margin-top:12px;background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:12px;">' +
        '<div style="font-weight:700;font-size:13px;margin-bottom:6px;">Quick Poll External / BYO Model</div>' +
        '<div style="display:flex;gap:6px;margin-bottom:6px;">' +
        '<select id="ge-poll-target" style="padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;"></select>' +
        '<input id="ge-poll-prompt" placeholder="Enter a prompt to poll this external model..." style="flex:1;padding:7px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#f8fafc;">' +
        '<button type="button" id="ge-poll-run" style="padding:7px 12px;border-radius:7px;border:none;background:#2563eb;color:#fff;cursor:pointer;font-size:12px;font-weight:600;">Poll</button></div>' +
        '<pre id="ge-poll-out" style="margin:0;max-height:160px;overflow:auto;white-space:pre-wrap;background:#020617;border:1px solid #1e293b;border-radius:8px;padding:8px;font-size:12px;color:#cbd5e1;"></pre></div>' +
        '</div><div id="ge-msg" style="margin-top:8px;font-size:12px;color:#34d399;"></div></div>';
      document.body.appendChild(bg);

      document.getElementById("ge-close").addEventListener("click", function () { bg.style.display = "none"; });
      bg.addEventListener("click", function (ev) { if (ev.target === bg) bg.style.display = "none"; });

      document.getElementById("ge-enable-toggle").addEventListener("change", function (ev) {
        var en = !!ev.target.checked;
        fetch("/api/settings/hidden/external-providers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled: en })
        }).then(function (r) { return r.json(); }).then(_renderState);
      });

      function saveBuiltIn(pid, keyEl, modelEl) {
        fetch("/api/settings/hidden/external-providers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider_update: {
              id: pid,
              api_key: document.getElementById(keyEl).value.trim(),
              model_id: document.getElementById(modelEl).value.trim()
            }
          })
        }).then(function (r) { return r.json(); }).then(function (d) {
          document.getElementById(keyEl).value = "";
          _renderState(d);
          document.getElementById("ge-msg").textContent = "Saved " + pid + " settings.";
        });
      }

      function testTarget(tid) {
        document.getElementById("ge-msg").textContent = "Testing " + tid + "...";
        fetch("/api/settings/hidden/external-providers/test", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target_id: tid })
        }).then(function (r) { return r.json(); }).then(function (d) {
          document.getElementById("ge-msg").textContent = d.ok
            ? ("Connected to " + tid + " (" + d.latency_ms + " ms, " + (d.models || []).length + " models listed)")
            : ("Test failed: " + (d.error || "unknown error"));
        });
      }

      document.getElementById("ge-ant-save").addEventListener("click", function () { saveBuiltIn("anthropic", "ge-ant-key", "ge-ant-model"); });
      document.getElementById("ge-ant-test").addEventListener("click", function () { testTarget("anthropic"); });
      document.getElementById("ge-oai-save").addEventListener("click", function () { saveBuiltIn("openai", "ge-oai-key", "ge-oai-model"); });
      document.getElementById("ge-oai-test").addEventListener("click", function () { testTarget("openai"); });

      document.getElementById("ge-byo-add").addEventListener("click", function () {
        fetch("/api/settings/hidden/external-providers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            custom_instance: {
              name: document.getElementById("ge-byo-name").value.trim(),
              api_format: document.getElementById("ge-byo-fmt").value,
              base_url: document.getElementById("ge-byo-url").value.trim(),
              model_id: document.getElementById("ge-byo-model").value.trim(),
              api_key: document.getElementById("ge-byo-key").value.trim()
            }
          })
        }).then(function (r) { return r.json(); }).then(function (d) {
          if (d.ok) {
            document.getElementById("ge-byo-name").value = "";
            document.getElementById("ge-byo-url").value = "";
            document.getElementById("ge-byo-model").value = "";
            document.getElementById("ge-byo-key").value = "";
            _renderState(d);
            document.getElementById("ge-msg").textContent = "Added custom BYO instance.";
          } else {
            document.getElementById("ge-msg").textContent = d.error || "Could not add instance.";
          }
        });
      });

      document.getElementById("ge-poll-run").addEventListener("click", function () {
        var tid = document.getElementById("ge-poll-target").value;
        var prompt = document.getElementById("ge-poll-prompt").value.trim();
        var out = document.getElementById("ge-poll-out");
        if (!prompt) return;
        out.textContent = "Polling " + tid + "...";
        fetch("/api/settings/hidden/external-providers/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target_id: tid, prompt: prompt })
        }).then(function (r) { return r.json(); }).then(function (d) {
          out.textContent = d.ok ? ("[" + d.model + " · " + d.latency_ms + " ms]\n" + d.reply) : ("Error: " + (d.error || "failed"));
        });
      });
    }
    bg.style.display = "flex";
    fetch("/api/settings/hidden/external-providers").then(function (r) { return r.json(); }).then(_renderState);
  }

  function _renderState(d) {
    _state = d || _state;
    var chk = document.getElementById("ge-enable-toggle");
    var lbl = document.getElementById("ge-enable-lbl");
    var body = document.getElementById("ge-body");
    if (!chk) return;
    chk.checked = !!_state.enabled;
    lbl.textContent = _state.enabled ? "ON" : "OFF";
    lbl.style.color = _state.enabled ? "#34d399" : "#94a3b8";
    body.style.display = _state.enabled ? "block" : "none";

    var ant = (_state.providers && _state.providers.anthropic) || {};
    var oai = (_state.providers && _state.providers.openai) || {};
    document.getElementById("ge-ant-model").value = ant.model_id || "claude-sonnet-4-20250514";
    document.getElementById("ge-oai-model").value = oai.model_id || "gpt-4o";
    document.getElementById("ge-ant-key").placeholder = ant.has_api_key ? ("Saved (" + ant.api_key_preview + ")") : "Anthropic API Key (sk-ant-...)";
    document.getElementById("ge-oai-key").placeholder = oai.has_api_key ? ("Saved (" + oai.api_key_preview + ")") : "OpenAI API Key (sk-...)";

    var list = document.getElementById("ge-byo-list");
    var sel = document.getElementById("ge-poll-target");
    var opts = '<option value="anthropic">Anthropic (' + _esc(ant.model_id || "claude") + ')</option>' +
               '<option value="openai">OpenAI (' + _esc(oai.model_id || "gpt-4o") + ')</option>';
    var insts = _state.custom_instances || [];
    if (!insts.length) {
      list.innerHTML = '<div style="color:#64748b;">No custom BYO instances added yet.</div>';
    } else {
      list.innerHTML = insts.map(function (x) {
        opts += '<option value="' + _esc(x.id) + '">' + _esc(x.name) + ' (' + _esc(x.model_id) + ')</option>';
        return '<div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-top:1px solid #1e293b;">' +
          '<span><strong>' + _esc(x.name) + '</strong> · ' + _esc(x.api_format) + ' · ' + _esc(x.model_id) + ' <span style="color:#64748b;">(' + _esc(x.base_url) + ')</span></span>' +
          '<button type="button" data-del="' + _esc(x.id) + '" style="padding:3px 8px;border-radius:6px;border:1px solid #7f1d1d;background:#450a0a;color:#fca5a5;cursor:pointer;font-size:11px;">Remove</button></div>';
      }).join("");
      list.querySelectorAll("[data-del]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          fetch("/api/settings/hidden/external-providers/instance/" + encodeURIComponent(btn.getAttribute("data-del")), { method: "DELETE" })
            .then(function (r) { return r.json(); }).then(_renderState);
        });
      });
    }
    sel.innerHTML = opts;
  }

  document.addEventListener("keydown", function (ev) {
    if ((ev.ctrlKey || ev.metaKey) && ev.shiftKey && ev.key.toLowerCase() === "e") {
      ev.preventDefault();
      _openHiddenModal();
    }
  });

  function _attachBuriedSettingsLink() {
    var settingsContainer = document.querySelector("#settingsModal, #settings-panel, [data-panel='settings'], .settings-body");
    if (!settingsContainer || document.getElementById("gemma-buried-dev-settings")) return;
    var det = document.createElement("details");
    det.id = "gemma-buried-dev-settings";
    det.style.cssText = "margin-top:18px;padding-top:10px;border-top:1px dashed rgba(148,163,184,0.25);font-size:12px;color:#94a3b8;";
    det.innerHTML =
      '<summary style="cursor:pointer;user-select:none;opacity:0.75;">Advanced / Hidden Developer Settings</summary>' +
      '<div style="margin-top:8px;display:flex;justify-content:space-between;align-items:center;gap:10px;">' +
      '<span>Experimental External Model Providers &amp; Custom BYO Stage (OFF by default)</span>' +
      '<button type="button" id="gemma-open-hidden-ext" style="padding:5px 10px;border-radius:7px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;cursor:pointer;font-size:11.5px;">Configure...</button></div>';
    settingsContainer.appendChild(det);
    document.getElementById("gemma-open-hidden-ext").addEventListener("click", _openHiddenModal);
  }

  window.openGemmaHiddenExternalProviders = _openHiddenModal;
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { setTimeout(_attachBuriedSettingsLink, 600); });
  } else {
    setTimeout(_attachBuriedSettingsLink, 600);
  }
})();
