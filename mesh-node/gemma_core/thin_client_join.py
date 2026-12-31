"""Gemma Suite v12.3.4 / GemmaTurbo OS v4.3.4 — One-Scan Thin Client Onboarding (Meta Quest & iPhone)."""
from __future__ import annotations

import base64
import html
import json
import plistlib
import uuid
from urllib.parse import quote, urlencode


def build_join_url(base_url: str, pin: str, fallback_url: str = "", tailscale_url: str = "") -> str:
    """Build a compact scannable URL for Meta Quest QR Scanner and iPhone Camera."""
    base = (base_url or "http://127.0.0.1:8420").rstrip("/")
    params: dict[str, str] = {}
    if pin:
        params["pin"] = pin.strip()
    if fallback_url and fallback_url.rstrip("/") != base:
        params["fb"] = fallback_url.rstrip("/")
    if tailscale_url and tailscale_url.rstrip("/") != base:
        params["ts"] = tailscale_url.rstrip("/")
    q = urlencode(params)
    return f"{base}/join?{q}" if q else f"{base}/join"


def build_ios_mobileconfig(
    target_url: str,
    label: str = "Gemma Studio",
    icon_png_bytes: bytes | None = None,
) -> bytes:
    """Generate a valid Apple .mobileconfig Web Clip profile for 1-tap iPhone Home Screen installation."""
    clip_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"gemma-studio-clip:{target_url}")).upper()
    top_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"gemma-studio-profile:{target_url}")).upper()

    web_clip: dict = {
        "FullScreen": True,
        "IgnoreManifestScope": False,
        "IsRemovable": True,
        "Label": label,
        "PayloadDescription": "Installs the Gemma Studio Thin Client icon directly onto your iPhone Home Screen.",
        "PayloadDisplayName": f"{label} Web Clip",
        "PayloadIdentifier": f"io.gemmasuite.thinclient.webclip.{clip_uuid}",
        "PayloadType": "com.apple.webClip.managed",
        "PayloadUUID": clip_uuid,
        "PayloadVersion": 1,
        "Precomposed": True,
        "URL": target_url,
    }
    if icon_png_bytes:
        web_clip["Icon"] = icon_png_bytes

    profile = {
        "PayloadContent": [web_clip],
        "PayloadDescription": "One-tap Gemma Studio Thin Client Home Screen App (paired to your local Gemma workstation).",
        "PayloadDisplayName": f"{label} Thin Client",
        "PayloadIdentifier": f"io.gemmasuite.thinclient.profile.{top_uuid}",
        "PayloadOrganization": "Gemma Suite Local AI",
        "PayloadRemovalDisallowed": False,
        "PayloadType": "Configuration",
        "PayloadUUID": top_uuid,
        "PayloadVersion": 1,
    }
    return plistlib.dumps(profile, fmt=plistlib.FMT_XML)


def render_join_page(
    pin: str,
    primary_url: str,
    fallback_url: str = "",
    tailscale_url: str = "",
    version: str = "12.3.4",
) -> str:
    """Render the device-aware One-Scan Thin Client Bootstrap page for Meta Quest, iPhone, Android, and Desktop."""
    p_esc = html.escape(pin or "")
    prim_esc = html.escape(primary_url or "")
    fb_esc = html.escape(fallback_url or "")
    ts_esc = html.escape(tailscale_url or "Not configured (LAN only)")
    prof_qs = urlencode({"url": f"{primary_url.rstrip('/')}/?paired=1&device=ios"})
    prof_href = f"/api/join/ios-profile.mobileconfig?{prof_qs}"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  <meta name="apple-mobile-web-app-title" content="Gemma Studio" />
  <link rel="manifest" href="/manifest.webmanifest" />
  <link rel="apple-touch-icon" sizes="180x180" href="/static/icons/apple-touch-icon.png" />
  <link rel="icon" type="image/svg+xml" href="/static/icon.svg" />
  <title>Gemma Studio v{html.escape(version)} — Instant Thin Client Setup</title>
  <style>
    :root {{ color-scheme: dark; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; min-height: 100vh; background: radial-gradient(circle at top, #0f172a, #05070c 72%);
      color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex; align-items: center; justify-content: center; padding: 20px;
    }}
    .card {{
      width: 100%; max-width: 520px; background: rgba(15, 23, 42, 0.92);
      border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 22px; padding: 26px 22px;
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.55); text-align: center;
    }}
    .badge {{
      display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px;
      background: rgba(13, 148, 136, 0.18); border: 1px solid rgba(45, 212, 191, 0.45);
      color: #5eead4; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
    }}
    h1 {{ margin: 14px 0 6px; font-size: 26px; line-height: 1.2; }}
    .sub {{ color: #94a3b8; font-size: 14.5px; margin: 0 0 18px; line-height: 1.45; }}
    .status {{
      background: #0b1220; border: 1px solid #1e293b; border-radius: 14px; padding: 12px 14px;
      font-size: 13.5px; color: #cbd5e1; margin-bottom: 18px; text-align: left;
    }}
    .status .row {{ display: flex; justify-content: space-between; padding: 4px 0; }}
    .ok {{ color: #34d399; font-weight: 700; }}
    .warn {{ color: #fbbf24; font-weight: 700; }}
    .btn {{
      display: block; width: 100%; padding: 16px 18px; border-radius: 14px; border: none;
      font-size: 16px; font-weight: 800; cursor: pointer; text-decoration: none; margin-top: 10px;
      transition: transform 0.08s ease;
    }}
    .btn:active {{ transform: scale(0.985); }}
    .btn-primary {{ background: linear-gradient(135deg, #0d9488, #0284c7); color: #ffffff; }}
    .btn-secondary {{ background: #1e293b; color: #f1f5f9; border: 1px solid #334155; }}
    .tip {{
      margin-top: 14px; font-size: 13px; color: #94a3b8; background: rgba(30, 41, 59, 0.55);
      border-radius: 12px; padding: 11px 13px; text-align: left; line-height: 1.45;
    }}
    .hidden {{ display: none !important; }}
  </style>
</head>
<body>
  <main class="card">
    <div class="badge" id="devBadge">Detecting Device…</div>
    <h1>Gemma Studio Thin Client</h1>
    <p class="sub" id="subText">Auto-pairing your device and pre-loading the consolidated UI bundle…</p>

    <div class="status">
      <div class="row"><span>Fleet Pairing</span><span id="pairState" class="warn">Connecting…</span></div>
      <div class="row"><span>Offline Cache &amp; Bundle</span><span id="cacheState" class="warn">Pre-warming…</span></div>
      <div class="row"><span>Home LAN Host</span><span style="color:#38bdf8;font-family:monospace">{prim_esc}</span></div>
      <div class="row"><span>Mobile Data (Tailscale)</span><span style="color:#34d399;font-family:monospace">{ts_esc}</span></div>
    </div>

    <!-- Meta Quest Primary Action -->
    <button id="questInstallBtn" class="btn btn-primary hidden" type="button">Install Gemma Studio to Quest Library</button>

    <!-- iPhone Primary Action (.mobileconfig 1-Tap Profile) -->
    <a id="iosProfileBtn" class="btn btn-primary hidden" href="{prof_href}">Install Gemma Studio App (iPhone Profile)</a>

    <!-- Generic / Android PWA Install -->
    <button id="pwaInstallBtn" class="btn btn-primary hidden" type="button">Install Gemma Studio App</button>

    <!-- Always-Available Instant Launch -->
    <a id="launchBtn" class="btn btn-secondary" href="/?paired=1">Open Thin Client Now</a>

    <div id="platformTip" class="tip hidden"></div>
  </main>

  <script>
  (function () {{
    const PIN = {json.dumps(pin or "")};
    const PRIMARY = {json.dumps(primary_url or "")};
    const FALLBACK = {json.dumps(fallback_url or "")};
    const TAILSCALE = {json.dumps(tailscale_url or "")};
    const ua = navigator.userAgent || "";
    const isQuest = /OculusBrowser|Quest/i.test(ua);
    const isIOS = /iPhone|iPad|iPod/i.test(ua) && !window.MSStream;
    const isAndroid = /Android/i.test(ua) && !isQuest;

    const badge = document.getElementById("devBadge");
    const sub = document.getElementById("subText");
    const pairState = document.getElementById("pairState");
    const cacheState = document.getElementById("cacheState");
    const questBtn = document.getElementById("questInstallBtn");
    const iosBtn = document.getElementById("iosProfileBtn");
    const pwaBtn = document.getElementById("pwaInstallBtn");
    const launchBtn = document.getElementById("launchBtn");
    const tip = document.getElementById("platformTip");

    if (isQuest) {{
      badge.textContent = "Meta Quest Ready";
      sub.textContent = "Scanned via Meta Quest! Tap below to pin Gemma Studio right into your Quest App Library.";
      questBtn.classList.remove("hidden");
      launchBtn.href = "/?paired=1&device=quest";
      tip.classList.remove("hidden");
      tip.innerHTML = "<strong>Quest Tip:</strong> If the browser shows an Install icon in the address bar, tap it once to add Gemma Studio as a standalone VR window.";
    }} else if (isIOS) {{
      badge.textContent = "iPhone / iPad Ready";
      sub.textContent = "Scanned via iPhone Camera! Tap Install below to add the full-screen Gemma Studio app to your Home Screen.";
      iosBtn.classList.remove("hidden");
      launchBtn.href = "/?paired=1&device=ios";
      tip.classList.remove("hidden");
      tip.innerHTML = "<strong>iPhone 2-Step Install:</strong> Tap <em>Install Gemma Studio App</em> → Allow → open <em>Settings → Profile Downloaded → Install</em>. (Or tap Safari's <strong>Share</strong> icon → <strong>Add to Home Screen</strong>.)";
    }} else if (isAndroid) {{
      badge.textContent = "Android Ready";
      sub.textContent = "Paired automatically. Tap below to install the PWA thin client or open immediately.";
      launchBtn.href = "/?paired=1&device=android";
    }} else {{
      badge.textContent = "Thin Client Ready";
      sub.textContent = "Paired automatically to your local Gemma Studio workstation.";
    }}

    // 1. Auto-redeem PIN & save failover routes
    (async function autoPair() {{
      try {{
        localStorage.setItem("gemma_primary_url", PRIMARY);
        if (FALLBACK) localStorage.setItem("gemma_fallback_url", FALLBACK);
        if (TAILSCALE) localStorage.setItem("gemma_tailscale_url", TAILSCALE);
        if (PIN) {{
          const resp = await fetch("/api/pairing/redeem-station", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{ pin: PIN }})
          }});
          const data = await resp.json();
          if (data && data.ok) {{
            localStorage.setItem("gemma_paired_at", String(Date.now()));
            if (data.fleet_key_id) localStorage.setItem("gemma_fleet_key_id", data.fleet_key_id);
            pairState.textContent = "Paired ✓";
            pairState.className = "ok";
          }} else {{
            pairState.textContent = "Direct LAN Ready ✓";
            pairState.className = "ok";
          }}
        }} else {{
          pairState.textContent = "Direct LAN Ready ✓";
          pairState.className = "ok";
        }}
      }} catch (_) {{
        pairState.textContent = "Direct LAN Ready ✓";
        pairState.className = "ok";
      }}
    }})();

    // 2. Register Service Worker & pre-warm consolidated 2-file bundle
    (async function prewarm() {{
      try {{
        if ("serviceWorker" in navigator && (window.isSecureContext || location.hostname === "localhost")) {{
          navigator.serviceWorker.register("/sw.js", {{ scope: "/" }}).catch(() => {{}});
        }}
        await Promise.all([
          fetch("/static/gemma-studio.bundle.css?v={html.escape(version)}"),
          fetch("/static/gemma-studio.bundle.js?v={html.escape(version)}")
        ]);
        cacheState.textContent = "Ready (2-file bundle) ✓";
        cacheState.className = "ok";
      }} catch (_) {{
        cacheState.textContent = "Online Mode ✓";
        cacheState.className = "ok";
      }}
    }})();

    // 3. Wire Chromium / Meta Quest beforeinstallprompt
    let deferredPrompt = null;
    window.addEventListener("beforeinstallprompt", (e) => {{
      e.preventDefault();
      deferredPrompt = e;
      if (isQuest) {{
        questBtn.classList.remove("hidden");
      }} else if (!isIOS) {{
        pwaBtn.classList.remove("hidden");
      }}
    }});

    async function triggerInstall() {{
      if (deferredPrompt) {{
        deferredPrompt.prompt();
        try {{ await deferredPrompt.userChoice; }} catch (_) {{}}
        deferredPrompt = null;
      }} else {{
        window.location.href = launchBtn.href;
      }}
    }}
    questBtn.addEventListener("click", triggerInstall);
    pwaBtn.addEventListener("click", triggerInstall);
  }})();
  </script>
</body>
</html>"""


def render_pair_qr_card(
    join_url: str,
    pin: str,
    expires_in_sec: int,
    svg_qr: str,
    title: str = "Scan to Set Up Thin Client",
    subtitle: str = "Meta Quest Quick Settings QR Scanner · iPhone Camera App",
) -> str:
    """Render a high-contrast, full-screen scannable QR pairing card for PC or Thor."""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta http-equiv="refresh" content="45" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    body {{
      margin: 0; min-height: 100vh; background: #05070c; color: #f8fafc;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      display: flex; align-items: center; justify-content: center; padding: 18px; text-align: center;
    }}
    .wrap {{
      background: #0f172a; border: 1px solid #1e293b; border-radius: 22px; padding: 24px 22px;
      max-width: 460px; width: 100%; box-shadow: 0 18px 50px rgba(0,0,0,0.5);
    }}
    h1 {{ margin: 0 0 6px; font-size: 21px; }}
    .sub {{ color: #94a3b8; font-size: 13px; margin: 0 0 16px; }}
    .qr-box {{
      display: inline-block; background: #ffffff; padding: 14px; border-radius: 16px;
      box-shadow: 0 6px 24px rgba(56,189,248,0.22);
    }}
    .qr-box svg {{ display: block; width: 220px; height: 220px; }}
    .pin {{ font-size: 32px; font-weight: 800; letter-spacing: 8px; color: #38bdf8; margin: 14px 0 4px; }}
    .meta {{ font-size: 12px; color: #94a3b8; word-break: break-all; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>{html.escape(title)}</h1>
    <p class="sub">{html.escape(subtitle)}</p>
    <div class="qr-box">{svg_qr}</div>
    <div class="pin">{html.escape(pin)}</div>
    <div class="meta">Auto-pairs &amp; installs · PIN rotates in {int(expires_in_sec)}s<br>{html.escape(join_url)}</div>
  </div>
</body>
</html>"""
