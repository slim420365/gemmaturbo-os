
/* === app.js === */
/* Gemma Studio v5.1 — Clean Zero-Bloat Interface, 9 Deep Layout Themes, Smart Tool Router & 4-Level Boost */

(() => {
  "use strict";

  const state = {
    models: [], cloudModels: [], hasGeminiKey: false,
    catalog: [],
    tools: [],
    conversations: [],
    currentConvId: null,
    currentModel: localStorage.getItem("gemma_last_model") || "",
    capabilities: null,
    modelSettings: null,
    hardwarePreset: null,
    hardwareInfo: null,
    pendingImages: [],
    pendingFiles: [],
    activeTag: "All",
    runningModels: {},
    isStreaming: false,
    abortController: null,
    cadPollTimer: null,
    tuneSaveTimer: null,
    lastPromptTokens: 0,
    lastEgpuConnected: null,
    compareResult: null,
    // Native Google Voice (Live Web Speech API + seamless WAV backend fallback)
    isRecording: false,
    voiceMode: "none", // "webspeech" | "wav"
    voiceTargetId: "promptInput",
    voiceOnComplete: null,
    speechRec: null,
    voiceBaseText: "",
    voiceFinalText: "",
    audioCtx: null,
    mediaStream: null,
    scriptNode: null,
    pcmChunks: [],
    sampleRate: 48000,
    analyser: null,
    waveAnimId: null,
  };

  const $ = (id) => document.getElementById(id);

  // ---- 9 Deep Theme-Aware Dynamic SVG Icon Packs ----
  const ICON_PACKS = {
    modern: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><path d="M16 2C16 10.5 21.5 16 30 16C21.5 16 16 21.5 16 30C16 21.5 10.5 16 2 16C10.5 16 16 10.5 16 2Z" fill="var(--accent)"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="52" height="52" fill="none"><path d="M32 4C32 21 43 32 60 32C43 32 32 43 32 60C32 43 21 32 4 32C21 32 32 21 32 4Z" fill="var(--accent)"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="23"/><line x1="8" y1="23" x2="16" y2="23"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l-.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`,
    },
    caliber: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none" stroke="var(--accent)" stroke-width="2"><polygon points="16,3 28,10 28,22 16,29 4,22 4,10"/><line x1="16" y1="3" x2="16" y2="29"/><line x1="4" y1="10" x2="28" y2="22"/><circle cx="16" cy="16" r="3" fill="var(--accent-2, var(--accent))" stroke="none"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="52" height="52" fill="none" stroke="var(--accent)" stroke-width="2.2"><polygon points="32,6 56,20 56,44 32,58 8,44 8,20"/><line x1="32" y1="6" x2="32" y2="58"/><line x1="8" y1="20" x2="56" y2="44"/><line x1="56" y1="20" x2="8" y2="44"/><circle cx="32" cy="32" r="5" fill="var(--accent-2, var(--accent))" stroke="none"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><polyline points="5 12 19 12"/><polyline points="13 6 19 12 13 18"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><rect x="9" y="2" width="6" height="11" rx="1"/><path d="M5 10v2a7 7 0 0 0 14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><line x1="4" y1="6" x2="20" y2="6"/><circle cx="9" cy="6" r="2" fill="var(--bg-elev)"/><line x1="4" y1="12" x2="20" y2="12"/><circle cx="15" cy="12" r="2" fill="var(--bg-elev)"/><line x1="4" y1="18" x2="20" y2="18"/><circle cx="10" cy="18" r="2" fill="var(--bg-elev)"/></svg>`,
    },
    terminal: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none" stroke="var(--accent)" stroke-width="2.5"><rect x="2" y="4" width="28" height="24"/><polyline points="8 12 14 16 8 20"/><line x1="16" y1="20" x2="24" y2="20"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="52" height="52" fill="none" stroke="var(--accent)" stroke-width="3"><rect x="4" y="10" width="56" height="44"/><polyline points="16 24 26 32 16 40"/><line x1="32" y1="40" x2="48" y2="40"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.6"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><rect x="9" y="2" width="6" height="11"/><polyline points="5 11 5 15 19 15 19 11"/><line x1="12" y1="15" x2="12" y2="22"/><line x1="8" y1="22" x2="16" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><rect x="3" y="3" width="18" height="18"/><line x1="7" y1="9" x2="17" y2="9"/><line x1="7" y1="15" x2="17" y2="15"/></svg>`,
    },
    cyberGold: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><polygon points="16,2 29,11 24,29 8,29 3,11" stroke="#ffd700" stroke-width="2" fill="rgba(255,208,0,0.16)"/><polygon points="16,7 23,13 16,25 9,13" fill="#ffd700"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="54" height="54" fill="none"><polygon points="32,4 58,20 48,58 16,58 6,20" stroke="#ffd700" stroke-width="2.5" fill="rgba(255,208,0,0.12)"/><polygon points="32,12 48,25 32,50 16,25" stroke="#ffea75" stroke-width="2" fill="rgba(212,175,55,0.45)"/><circle cx="32" cy="28" r="4" fill="#fff6bf"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><polygon points="3,11 22,3 14,22 11,13"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><polygon points="12,2 16,5 16,13 12,16 8,13 8,5"/><path d="M5 11v2a7 7 0 0 0 14 0v-2"/><line x1="12" y1="20" x2="12" y2="23"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2"><polygon points="12,2 20,7 20,17 12,22 4,17 4,7"/><circle cx="12" cy="12" r="3"/></svg>`,
    },
    cyberpunk: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><polygon points="4,4 28,4 28,22 22,28 4,28" stroke="var(--accent)" stroke-width="2.4"/><polygon points="18,7 10,17 16,17 14,25 22,15 16,15" fill="var(--accent)"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="54" height="54" fill="none"><polygon points="8,8 56,8 56,44 44,56 8,56" stroke="var(--accent)" stroke-width="3" fill="rgba(252,238,10,0.08)"/><polygon points="36,14 20,34 32,34 28,50 44,30 32,30" fill="var(--accent)"/><line x1="8" y1="18" x2="16" y2="18" stroke="#ff003c" stroke-width="3"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><polygon points="13,2 3,14 11,14 9,22 21,10 13,10"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><polygon points="9,2 15,2 15,13 12,15 9,13"/><polyline points="5 10 5 15 9 18 15 18 19 15 19 10"/><line x1="12" y1="18" x2="12" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><polygon points="3,3 21,3 21,17 17,21 3,21"/><circle cx="12" cy="12" r="3"/><line x1="12" y1="6" x2="12" y2="9"/><line x1="12" y1="15" x2="12" y2="18"/></svg>`,
    },
    neon: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><polygon points="16,3 29,26 3,26" stroke="#ff2e97" stroke-width="2.4" fill="rgba(0,245,255,0.12)"/><circle cx="16" cy="19" r="3.5" fill="#00f5ff"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="54" height="54" fill="none"><polygon points="32,6 58,54 6,54" stroke="#ff2e97" stroke-width="3" fill="rgba(255,46,151,0.12)"/><polygon points="32,18 48,48 16,48" stroke="#00f5ff" stroke-width="2.2"/><circle cx="32" cy="39" r="5" fill="#00f5ff"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.4"><polyline points="4 12 20 12"/><polyline points="14 6 20 12 14 18"/><circle cx="5" cy="12" r="2" fill="currentColor"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><rect x="8" y="2" width="8" height="12" rx="4"/><path d="M4 11a8 8 0 0 0 16 0"/><line x1="12" y1="19" x2="12" y2="23"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><line x1="4" y1="7" x2="20" y2="7"/><line x1="4" y1="17" x2="20" y2="17"/><circle cx="8" cy="7" r="2.5" fill="currentColor"/><circle cx="16" cy="17" r="2.5" fill="currentColor"/></svg>`,
    },
    bubblegum: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="16" r="13" fill="var(--accent)" opacity="0.22"/><path d="M16 5C18 11 21 14 27 16C21 18 18 21 16 27C14 21 11 18 5 16C11 14 14 11 16 5Z" fill="var(--accent)"/><circle cx="24" cy="8" r="2.5" fill="#38e8ff"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="54" height="54" fill="none"><circle cx="32" cy="32" r="26" fill="var(--accent)" opacity="0.18"/><path d="M32 10C36 22 42 28 54 32C42 36 36 42 32 54C28 42 22 36 10 32C22 28 28 22 32 10Z" fill="var(--accent)"/><circle cx="48" cy="16" r="5" fill="#38e8ff"/><circle cx="16" cy="48" r="3.5" fill="#7dffb3"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M3.4 20.4l17.45-7.48a1 1 0 0 0 0-1.84L3.4 3.6a1 1 0 0 0-1.39.91L2 9.12c0 .5.37.93.87.99L17 12 2.87 13.88c-.5.07-.87.5-.87 1l.01 4.61a1 1 0 0 0 1.39.91z"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2" stroke-linecap="round"><rect x="9" y="2" width="6" height="11" rx="3"/><path d="M5 10a7 7 0 0 0 14 0"/><line x1="12" y1="17" x2="12" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><circle cx="12" cy="12" r="4"/><circle cx="12" cy="4" r="1.8" fill="currentColor"/><circle cx="12" cy="20" r="1.8" fill="currentColor"/><circle cx="4" cy="12" r="1.8" fill="currentColor"/><circle cx="20" cy="12" r="1.8" fill="currentColor"/></svg>`,
    },
    paper: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none" stroke="var(--accent)" stroke-width="2"><path d="M25 5C17 6 10 13 7 25C19 22 26 15 27 7Z" fill="var(--accent)" fill-opacity="0.18"/><line x1="7" y1="25" x2="19" y2="13"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="52" height="52" fill="none" stroke="var(--accent)" stroke-width="2.4"><path d="M50 10C34 12 20 26 14 50C38 44 52 30 54 14Z" fill="var(--accent)" fill-opacity="0.16"/><line x1="14" y1="50" x2="38" y2="26"/><circle cx="39" cy="25" r="2.5" fill="var(--accent)"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2" stroke-linecap="round"><path d="M20 4L10 14"/><path d="M20 4L13 20L10 14L4 11L20 4Z"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="1.9"><rect x="9" y="2" width="6" height="11" rx="3"/><path d="M6 10v2a6 6 0 0 0 12 0v-2"/><line x1="12" y1="18" x2="12" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="1.9"><rect x="4" y="4" width="16" height="16" rx="3"/><line x1="8" y1="9" x2="16" y2="9"/><line x1="8" y1="15" x2="16" y2="15"/></svg>`,
    },
    retro: {
      brand: `<svg viewBox="0 0 32 32" width="28" height="28" fill="none"><circle cx="16" cy="9" r="4" fill="#0057b8"/><circle cx="23" cy="16" r="4" fill="#d62828"/><circle cx="16" cy="23" r="4" fill="#eab308"/><circle cx="9" cy="16" r="4" fill="#009b4d"/></svg>`,
      hero: `<svg viewBox="0 0 64 64" width="52" height="52" fill="none"><circle cx="32" cy="18" r="9" fill="#0057b8"/><circle cx="46" cy="32" r="9" fill="#d62828"/><circle cx="32" cy="46" r="9" fill="#eab308"/><circle cx="18" cy="32" r="9" fill="#009b4d"/></svg>`,
      send: `<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><polygon points="5,4 21,12 5,20 8,12"/></svg>`,
      mic: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.4"><rect x="8" y="2" width="8" height="11" rx="2"/><path d="M5 10v2a7 7 0 0 0 14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/></svg>`,
      settings: `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2.2"><rect x="4" y="4" width="7" height="7"/><rect x="13" y="4" width="7" height="7"/><rect x="4" y="13" width="7" height="7"/><rect x="13" y="13" width="7" height="7"/></svg>`,
    },
  };

  function getIconPack(t) {
    if (t === "hacker-terminal" || t === "hacker-red") return ICON_PACKS.terminal;
    if (t === "cyber-gold") return ICON_PACKS.cyberGold;
    if (t === "cyberpunk-2099") return ICON_PACKS.cyberpunk;
    if (t === "neon-tokyo" || t === "arctic-violet") return ICON_PACKS.neon;
    if (t === "bubblegum-pop" || t === "sunset") return ICON_PACKS.bubblegum;
    if (t === "parchment-ink" || t === "caliber-paper" || t === "matcha-zen") return ICON_PACKS.paper;
    if (t.startsWith("caliber-") || t === "graph-paper") return ICON_PACKS.caliber;
    if (t === "super-famicom") return ICON_PACKS.retro;
    return ICON_PACKS.modern;
  }

  function applyThemeIcons(theme) {
    const p = getIconPack(theme);
    if ($("brandIcon")) $("brandIcon").innerHTML = p.brand;
    if ($("emptyHeroIcon")) $("emptyHeroIcon").innerHTML = p.hero;
    if ($("sendBtn")) $("sendBtn").innerHTML = p.send;
    if ($("voiceBtn")) $("voiceBtn").innerHTML = p.mic;
    if ($("advisorVoiceBtn")) $("advisorVoiceBtn").innerHTML = p.mic;
    if ($("modelSettingsBtn")) $("modelSettingsBtn").innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`;
  }

  function updatePromptPlaceholder(modelName) {
    const inp = $("promptInput");
    if (!inp) return;
    const raw = String(modelName || state.currentModel || "").trim();
    if (!raw) { inp.placeholder = "Ask Gemma Studio…"; return; }
    if (raw.startsWith("gemini:")) {
      const nice = raw.replace("gemini:", "").replace("-preview", "").replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      inp.placeholder = `Ask ${nice}…`;
    } else {
      const nice = raw.replace(/:latest$/i, "").replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
      inp.placeholder = `Ask ${nice}…`;
    }
  }

  // ---- Utilities ----
  const escapeHtml = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const parseOptInt = (v) => { const s = String(v ?? "").trim(); return s === "" ? null : parseInt(s, 10); };
  const parseOptFloat = (v) => { const s = String(v ?? "").trim(); return s === "" ? null : parseFloat(s); };

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    const u = ["B", "KB", "MB", "GB"];
    let i = 0, n = bytes;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return `${n.toFixed(i >= 2 ? 1 : 0)} ${u[i]}`;
  }

  const _notifState = { local: [], serverJobs: [], serverNotifs: [], expandedLogs: new Set(), seenCompleted: new Set(), timer: null, drawerOpen: false };

  function _recordLocalNotif(msg, type = "info", title = "") {
    const now = new Date();
    const label = title || (type === "error" ? "Error" : type === "success" ? "Done" : type === "warning" ? "Warning" : "Notice");
    _notifState.local.unshift({
      id: `loc_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      title: label,
      message: String(msg || ""),
      level: type,
      timestamp: now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
      ts_epoch: Date.now() / 1000,
      read: _notifState.drawerOpen,
      source: "local",
    });
    if (_notifState.local.length > 80) _notifState.local.length = 80;
    _renderNotifCenter();
  }

  function toast(msg, type = "info", opts = {}) {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    el.title = "Click to open Notifications & Activity";
    el.addEventListener("click", () => { openNotifDrawer(); el.remove(); });
    $("toastContainer").appendChild(el);
    setTimeout(() => el.remove(), opts.duration || 3800);
    if (!opts.silentHistory) _recordLocalNotif(msg, type, opts.title || "");
  }
  window.showToast = toast;

  function _formatElapsed(sec) {
    const s = Math.max(0, Math.round(Number(sec || 0)));
    if (s < 60) return `${s}s`;
    return `${Math.floor(s / 60)}m ${s % 60}s`;
  }

  function _renderNotifCenter() {
    const badge = $("notifBadge");
    const activeDot = $("notifActiveDot");
    const subtitle = $("notifSubtitle");
    const jobsList = $("notifJobsList");
    const histList = $("notifHistoryList");
    if (!badge || !jobsList || !histList) return;

    const jobs = _notifState.serverJobs || [];
    const activeCount = jobs.filter(j => j.status === "queued" || j.status === "running").length;

    const merged = [..._notifState.serverNotifs, ..._notifState.local]
      .sort((a, b) => (b.ts_epoch || 0) - (a.ts_epoch || 0))
      .slice(0, 60);
    const unread = merged.filter(n => !n.read).length;

    if (unread > 0) {
      badge.textContent = unread > 99 ? "99+" : String(unread);
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
    if (activeDot) activeDot.classList.toggle("hidden", activeCount === 0);
    if (subtitle) {
      subtitle.textContent = activeCount > 0
        ? `${activeCount} install${activeCount > 1 ? "s" : ""} in progress`
        : (unread > 0 ? `${unread} unread` : "All caught up");
    }

    if (!jobs.length) {
      jobsList.innerHTML = `<div class="notif-empty">No tool installs running right now.</div>`;
    } else {
      jobsList.innerHTML = "";
      jobs.forEach(j => {
        const card = document.createElement("div");
        card.className = "notif-job-card";
        const expanded = _notifState.expandedLogs.has(j.id);
        const logTail = (j.logs || []).slice(-30).join("\n");
        card.innerHTML = `
          <div class="notif-job-top">
            <strong>${escapeHtml(j.label || j.app_id)}</strong>
            <span class="notif-job-status ${escapeHtml(j.status)}">${escapeHtml(j.status)}</span>
          </div>
          <div class="notif-progress-track"><div class="notif-progress-fill ${escapeHtml(j.status)}" style="width:${Math.max(4, Number(j.progress_pct || 0))}%"></div></div>
          <div class="notif-job-meta">
            <span>${escapeHtml(j.phase || j.method || "")}</span>
            <span>${Number(j.progress_pct || 0)}% · ${_formatElapsed(j.elapsed_sec)}</span>
          </div>
          <button type="button" class="notif-log-toggle">${expanded ? "Hide logs" : "Show live logs"}</button>
          ${expanded ? `<pre class="notif-job-log">${escapeHtml(logTail || "Waiting for installer output…")}</pre>` : ""}
        `;
        card.querySelector(".notif-log-toggle").addEventListener("click", () => {
          if (_notifState.expandedLogs.has(j.id)) _notifState.expandedLogs.delete(j.id);
          else _notifState.expandedLogs.add(j.id);
          _renderNotifCenter();
        });
        jobsList.appendChild(card);
      });
    }

    if (!merged.length) {
      histList.innerHTML = `<div class="notif-empty">No notifications yet.</div>`;
    } else {
      histList.innerHTML = merged.map(n => {
        const ts = n.timestamp && n.timestamp.includes("T") ? n.timestamp.split("T")[1] : (n.timestamp || "");
        return `<div class="notif-item ${escapeHtml(n.level || "info")} ${n.read ? "" : "unread"}">
          <div class="notif-item-head"><strong>${escapeHtml(n.title || "Notice")}</strong><span class="notif-item-time">${escapeHtml(ts)}</span></div>
          <div class="notif-item-msg">${escapeHtml(n.message || "")}</div>
        </div>`;
      }).join("");
    }
  }

  async function refreshJobsAndNotifs() {
    try {
      const r = await api("/api/jobs");
      _notifState.serverJobs = r.jobs || [];
      _notifState.serverNotifs = r.notifications || [];
      for (const j of _notifState.serverJobs) {
        if ((j.status === "completed" || j.status === "failed") && !_notifState.seenCompleted.has(j.id)) {
          _notifState.seenCompleted.add(j.id);
          if (j.status === "completed") {
            toast(`${j.label} finished installing — rescanning apps!`, "success", { silentHistory: true, duration: 5000 });
            if (typeof refreshDesktopApps === "function") {
              try { refreshDesktopApps(true); } catch {}
            }
          } else {
            toast(`${j.label} install failed — open Notifications to inspect logs.`, "error", { silentHistory: true, duration: 5500 });
          }
        }
      }
      _renderNotifCenter();
      const hasActive = _notifState.serverJobs.some(j => j.status === "queued" || j.status === "running");
      clearTimeout(_notifState.timer);
      _notifState.timer = setTimeout(refreshJobsAndNotifs, hasActive ? 1500 : 12000);
    } catch {
      clearTimeout(_notifState.timer);
      _notifState.timer = setTimeout(refreshJobsAndNotifs, 15000);
    }
  }

  function openNotifDrawer() {
    const dr = $("notifDrawer");
    if (!dr) return;
    dr.classList.remove("hidden");
    _notifState.drawerOpen = true;
    _notifState.local.forEach(n => n.read = true);
    refreshJobsAndNotifs();
  }

  function closeNotifDrawer() {
    const dr = $("notifDrawer");
    if (!dr) return;
    dr.classList.add("hidden");
    _notifState.drawerOpen = false;
  }

  async function triggerToolInstallWithPermission(toolObj, skipConfirm = false) {
    if (!skipConfirm) {
      const cmdLine = toolObj.command_hint ? `\nCommand: ${toolObj.command_hint}` : "";
      const sizeLine = toolObj.size_hint ? `\nApprox. size: ${toolObj.size_hint}` : "";
      const ok = confirm(`Gemma Studio requests permission to install ${toolObj.label}.${sizeLine}\nReason: ${toolObj.reason || "Needed for your prompt."}${cmdLine}\n\nInstall now?`);
      if (!ok) {
        toast(`Skipped installing ${toolObj.label}.`, "info");
        return false;
      }
    }
    try {
      const r = await api("/api/integrations/apps/install", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ app_id: toolObj.id }),
      });
      toast(r.message || `Install started for ${toolObj.label}`, r.started === false ? "warning" : "info");
      if (r.job_id) {
        _notifState.seenCompleted.delete(r.job_id);
        openNotifDrawer();
      }
      refreshJobsAndNotifs();
      return true;
    } catch (err) {
      toast(`Install failed: ${err.message}`, "error");
      return false;
    }
  }


  // ---- Wake-from-Sleep Auto-Sync (_wakeSyncHook) ----
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && state.currentConvId && !state.isStreaming) {
      if (typeof openConversation === "function") {
        try { openConversation(state.currentConvId); } catch {}
      }
      if (typeof refreshJobsAndNotifs === "function") {
        try { refreshJobsAndNotifs(); } catch {}
      }
    }
  });


  async function _checkFirstRunOnboarding() {
    try {
      const b = $("firstRunBanner");
      if (!b || window.__GemmaSetupWizardLoaded || sessionStorage.getItem("gs_onboard_dismissed") === "1") return;
      const st = await api("/api/setup/status");
      const issues = [];
      if (!st.ollama_running) issues.push("Ollama is not running yet");
      else if (!st.local_model_count) issues.push("No local Gemma models pulled yet");
      if (!st.has_gemini_key) issues.push("Optional: add a Gemini API key for Smart Verify");
      if (st.overnight && st.overnight.status === "yellow") issues.push("Sleep check: " + st.overnight.headline + " (keep plugged in for overnight runs)");
      if (!issues.length) return;
      $("firstRunText").textContent = "Quick Setup: " + issues.join(" · ");
      b.classList.remove("hidden");
      $("firstRunOpenSettings")?.addEventListener("click", () => {
        if (window.openGemmaSetupWizard) window.openGemmaSetupWizard(0);
        else $("modelSettingsBtn")?.click();
        b.classList.add("hidden");
      });
      $("firstRunDismiss")?.addEventListener("click", () => {
        sessionStorage.setItem("gs_onboard_dismissed", "1");
        b.classList.add("hidden");
      });
    } catch {}
  }
  setTimeout(_checkFirstRunOnboarding, 1200);

  function _initNotifControls() {
    $("notifBellBtn")?.addEventListener("click", () => {
      if (_notifState.drawerOpen) closeNotifDrawer();
      else openNotifDrawer();
    });
    $("notifCloseBtn")?.addEventListener("click", closeNotifDrawer);
    $("notifMarkReadBtn")?.addEventListener("click", async () => {
      _notifState.local.forEach(n => n.read = true);
      try { await api("/api/jobs/notifications/read", { method: "POST" }); } catch {}
      refreshJobsAndNotifs();
    });
    $("notifClearBtn")?.addEventListener("click", async () => {
      _notifState.local = [];
      try { await api("/api/jobs/notifications/clear", { method: "POST" }); } catch {}
      refreshJobsAndNotifs();
    });
    $("notifRescanBtn")?.addEventListener("click", () => {
      if (typeof refreshDesktopApps === "function") {
        refreshDesktopApps(true);
        toast("Rescanning installed desktop apps…", "info");
      }
    });
    refreshJobsAndNotifs();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", _initNotifControls);
  else setTimeout(_initNotifControls, 300);

  async function api(url, opts = {}) {
    const fetchOpts = { ...opts };
    if (typeof fetchOpts.body === "string") {
      const hdrs = new Headers(fetchOpts.headers || {});
      if (!hdrs.has("Content-Type")) hdrs.set("Content-Type", "application/json");
      fetchOpts.headers = hdrs;
    }
    const res = await fetch(url, fetchOpts);
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const j = await res.json();
        const raw = j.detail ?? j.error ?? detail;
        if (Array.isArray(raw)) {
          detail = raw.map((x) => (typeof x === "object" && x ? (x.msg || JSON.stringify(x)) : String(x))).join("; ");
        } else if (typeof raw === "object" && raw !== null) {
          detail = raw.message || raw.msg || JSON.stringify(raw);
        } else {
          detail = String(raw);
        }
      } catch (_) {}
      throw new Error(detail);
    }
    return res.json();
  }

  function speakText(text) {
    if (!("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    const clean = text.replace(/```[\s\S]*?```/g, " code block ").replace(/[*#`_>]/g, "").trim();
    if (!clean) return;
    const u = new SpeechSynthesisUtterance(clean);
    u.lang = localStorage.getItem("gemma_voice_lang") || "en-US";
    window.speechSynthesis.speak(u);
  }

  // ---- Intuitive Live Speed / Quality Impact Evaluators ----
  function setPill(id, cls, text) {
    const el = $(id);
    if (!el) return;
    el.className = `impact-pill ${cls}`;
    el.textContent = text;
  }

  function updateImpactBadges(eff = getEffectiveParams()) {
    const ramGb = state.hardwareInfo?.total_ram_gb || 16;
    const phys = state.hardwareInfo?.physical_cores || 4;
    const recT = state.hardwareInfo?.recommended_num_thread || Math.max(1, phys - 1);

    // Context Window impact
    const ctx = Number(eff.num_ctx || 8192);
    let ctxPill = ["fast", "Fast · Light RAM"];
    if (ctx > 16384 && ramGb <= 18) ctxPill = ["heavy", "Heavy RAM · May Swap"];
    else if (ctx > 8192 && ramGb <= 18) ctxPill = ["balanced", "Deeper · Slower"];
    else if (ctx >= 8192) ctxPill = ["fast", "Sweet Spot"];
    setPill("impCtx", ctxPill[0], ctxPill[1]);
    setPill("dImpCtx", ctxPill[0], ctxPill[1]);

    // CPU Threads impact
    const th = Number(eff.num_thread || recT);
    let thPill = ["fast", "Optimal"];
    if (th < Math.max(1, recT - 1)) thPill = ["balanced", "Slower · Quiet CPU"];
    else if (th > phys) thPill = ["heavy", "Over-subscribed · Lag"];
    else if (th === phys) thPill = ["balanced", "Max CPU · Tight UI"];
    setPill("impThreads", thPill[0], thPill[1]);
    setPill("dImpThreads", thPill[0], thPill[1]);

    // Batch Size impact
    const b = Number(eff.num_batch || 256);
    let bPill = ["fast", "Balanced"];
    if (b < 128) bPill = ["balanced", "Slower Read · Low RAM"];
    else if (b > 512) bPill = ["heavy", "Fast Read · High RAM"];
    setPill("impBatch", bPill[0], bPill[1]);
    setPill("dImpBatch", bPill[0], bPill[1]);

    // Temperature impact
    const temp = Number(eff.temperature ?? 0.7);
    let tPill = ["fast", "Natural"];
    if (temp <= 0.3) tPill = ["precise", "Precise · Code/CAD"];
    else if (temp <= 0.85) tPill = ["fast", "Balanced Chat"];
    else if (temp <= 1.1) tPill = ["balanced", "Creative"];
    else tPill = ["heavy", "Wild · Less Factual"];
    setPill("impTemp", tPill[0], tPill[1]);
    setPill("dImpTemp", tPill[0], tPill[1]);

    // Top-P, Top-K, Repeat, MaxTok, Keep-Alive, Seed
    const tp = Number(eff.top_p ?? 0.95);
    setPill("impTopP", tp <= 0.8 ? "precise" : "fast", tp <= 0.8 ? "Focused" : "Rich");

    const tk = Number(eff.top_k ?? 64);
    setPill("impTopK", tk <= 35 ? "precise" : "fast", tk <= 35 ? "Tight" : "Varied");

    const rep = Number(eff.repeat_penalty ?? 1.05);
    setPill("impRepeat", rep > 1.25 ? "heavy" : "fast", rep > 1.25 ? "Strict · Choppy" : "Anti-Loop");

    const mp = Number(eff.num_predict ?? -1);
    setPill("impMaxTok", mp > 0 && mp <= 1024 ? "fast" : "balanced", mp < 0 ? "Unlimited" : mp <= 1024 ? "Short · Snappy" : "Long Replies");

    const ka = String(eff.keep_alive ?? "-1");
    setPill("impKeep", ka === "-1" ? "fast" : ka === "0" ? "precise" : "balanced", ka === "-1" ? "Instant" : ka === "0" ? "Max Free RAM" : "Auto-Free");

    setPill("impSeed", eff.seed !== null && eff.seed !== undefined ? "precise" : "fast", eff.seed !== null && eff.seed !== undefined ? "Repeatable" : "Random");
    const cm = $("tuneComputeMode")?.value || state.modelSettings?.compute_mode || "auto";
    const hasGpu = Boolean(state.hardwareInfo?.gpu?.gpu_offload);
    setPill("impCompute", cm === "gpu" ? "fast" : (cm === "hybrid" ? "precise" : (cm === "cpu" ? "balanced" : (hasGpu ? "fast" : "balanced"))), cm === "gpu" ? "Full eGPU" : (cm === "hybrid" ? "Hybrid" : (cm === "cpu" ? "CPU Only" : (hasGpu ? "eGPU Auto" : "CPU Auto"))));

    // Thinking mode impact
    const tm = (state.modelSettings?.thinking_mode || "auto").toLowerCase();
    if (tm === "off") setPill("dImpThink", "fast", "Fastest · Direct");
    else if (tm === "auto") setPill("dImpThink", "balanced", "Balanced · Smart");
    else setPill("dImpThink", "deep", "Slower · Deep Reasoning");
  }

  async function applyTunePreset(preset) {
    if (!state.currentModel || !state.modelSettings) return;
    const hw = state.hardwareInfo || {};
    const recT = hw.recommended_num_thread || 3;
    const ramGb = hw.total_ram_gb || 16;

    const presets = {
      fast: {
        num_ctx: 4096, num_thread: recT, num_batch: 256,
        temperature: 0.65, top_p: 0.9, top_k: 40, repeat_penalty: 1.05,
        num_predict: 1024, keep_alive: "-1", thinking_mode: "off",
        label: "⚡ Fast Mode — 4K ctx, Thinking OFF, snappy replies",
      },
      balanced: {
        num_ctx: ramGb <= 18 ? 8192 : 16384, num_thread: recT, num_batch: 256,
        temperature: 0.7, top_p: 0.95, top_k: 64, repeat_penalty: 1.05,
        num_predict: -1, keep_alive: "-1", thinking_mode: "auto",
        label: "⚖️ Balanced Mode — optimal everyday speed & quality",
      },
      deep: {
        num_ctx: ramGb <= 18 ? 16384 : 32768, num_thread: recT, num_batch: 192,
        temperature: 0.6, top_p: 0.95, top_k: 64, repeat_penalty: 1.05,
        num_predict: -1, keep_alive: "-1", thinking_mode: "on",
        label: "🧠 Deep Think Mode — slower, deeper reasoning & larger memory",
      },
      precise: {
        num_ctx: ramGb <= 18 ? 8192 : 16384, num_thread: recT, num_batch: 256,
        temperature: 0.2, top_p: 0.8, top_k: 30, repeat_penalty: 1.08,
        num_predict: -1, keep_alive: "-1", thinking_mode: state.capabilities?.thinking ? "on" : "auto",
        label: "🎯 Precise Mode — low randomness for code, FreeCAD & exact facts",
      },
    };
    const p = presets[preset];
    if (!p) return;
    Object.assign(state.modelSettings, {
      num_ctx: p.num_ctx, num_thread: p.num_thread, num_batch: p.num_batch,
      temperature: p.temperature, top_p: p.top_p, top_k: p.top_k,
      repeat_penalty: p.repeat_penalty, num_predict: p.num_predict,
      keep_alive: p.keep_alive,
      thinking_mode: state.capabilities?.thinking ? p.thinking_mode : state.modelSettings.thinking_mode,
    });
    $("tunePresets").querySelectorAll(".preset-btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === preset));
    syncTuneBar();
    await persistCurrentModelSettings();
    toast(p.label, "success");
  }

  // ---- Safe Markdown Renderer ----
  function renderMarkdown(md) {
    if (!md) return "";
    const blocks = [];
    let text = String(md).replace(/```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```/g, (_, lang, code) => {
      blocks.push({ lang: lang || "code", code: code.replace(/\n$/, "") });
      return `@@CB_${blocks.length - 1}@@`;
    });
    text = escapeHtml(text)
      .replace(/`([^`\n]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*\n]+)\*/g, "<em>$1</em>")
      .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

    const out = [];
    let ul = false, ol = false;
    const close = () => { if (ul) { out.push("</ul>"); ul = false; } if (ol) { out.push("</ol>"); ol = false; } };
    for (const line of text.split("\n")) {
      const t = line.trim();
      if (/^@@CB_\d+@@$/.test(t)) { close(); out.push(t); }
      else if (/^###\s+/.test(line)) { close(); out.push(`<h3>${line.slice(4)}</h3>`); }
      else if (/^##\s+/.test(line)) { close(); out.push(`<h2>${line.slice(3)}</h2>`); }
      else if (/^#\s+/.test(line)) { close(); out.push(`<h1>${line.slice(2)}</h1>`); }
      else if (/^&gt;\s?/.test(line)) { close(); out.push(`<blockquote>${line.replace(/^&gt;\s?/, "")}</blockquote>`); }
      else if (/^\s*[-*]\s+/.test(line)) { if (ol) { out.push("</ol>"); ol = false; } if (!ul) { out.push("<ul>"); ul = true; } out.push(`<li>${line.replace(/^\s*[-*]\s+/, "")}</li>`); }
      else if (/^\s*\d+\.\s+/.test(line)) { if (ul) { out.push("</ul>"); ul = false; } if (!ol) { out.push("<ol>"); ol = true; } out.push(`<li>${line.replace(/^\s*\d+\.\s+/, "")}</li>`); }
      else if (!t) close();
      else { close(); out.push(`<p>${line}</p>`); }
    }
    close();
    let html = out.join("\n");
    blocks.forEach((b, i) => {
      html = html.replace(`@@CB_${i}@@`, `<pre><div class="code-header"><span>${escapeHtml(b.lang)}</span><div class="code-actions"><button class="copy-code-btn" data-code="${encodeURIComponent(b.code)}">Copy</button><button class="save-code-btn tiny-btn" data-lang="${escapeHtml(b.lang)}" data-code="${encodeURIComponent(b.code)}" title="Save to ~/Workspace/Gemma_Snippets">Save</button>${/^(py|python)$/i.test(b.lang) && /FreeCAD|Part\.|Mesh\./.test(b.code) ? `<button class="run-cad-btn tiny-btn" data-code="${encodeURIComponent(b.code)}" title="Run headlessly in FreeCAD">Run FreeCAD</button>` : ""}</div></div><code>${escapeHtml(b.code)}</code></pre>`);
    });
    return html;
  }

  // ---- Theme & Workspace Feature Flips (with Cross-Platform OS Auto-Detect) ----
  let _osDetectedMode = (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) ? "light" : "dark";
  let _themeModePref = localStorage.getItem("gemma_theme_mode_pref") || "auto";

  function syncThemeToBackend(theme, mode, modePref = _themeModePref) {
    fetch("/api/prefs/theme", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme, mode, mode_pref: modePref }),
    })
      .then(() => {
        try { window.pywebview?.api?.sync_theme?.(); } catch (_) {}
      })
      .catch(() => {});
  }

  function setThemeMode(mode, persist = true, modePref = null) {
    if (modePref === "auto" || modePref === "dark" || modePref === "light") {
      _themeModePref = modePref;
    } else if (persist && (mode === "dark" || mode === "light")) {
      _themeModePref = mode;
    }
    const clean = (_themeModePref === "auto" ? _osDetectedMode : (mode === "light" ? "light" : "dark"));
    document.documentElement.setAttribute("data-mode", clean);
    if (persist) {
      localStorage.setItem("gemma_theme_mode_pref", _themeModePref);
      localStorage.setItem("gemma_theme_mode", clean);
      syncThemeToBackend(document.documentElement.getAttribute("data-theme") || "obsidian", clean, _themeModePref);
    }
    const btn = $("themeModeBtn");
    if (btn) {
      if (_themeModePref === "auto") {
        btn.textContent = "◐";
        btn.title = `Auto (OS: ${clean === "dark" ? "Dark" : "Light"}) — click to switch to ${clean === "dark" ? "Light" : "Dark"}`;
      } else {
        btn.textContent = clean === "dark" ? "☀" : "🌙";
        btn.title = clean === "dark"
          ? "Dark Mode (manual) — click for Light, or Shift+Click for OS Auto"
          : "Light Mode (manual) — click for OS Auto";
      }
    }
  }

  async function initOsThemeAutoDetect() {
    try {
      const prefs = await fetch("/api/prefs/theme").then((r) => r.ok ? r.json() : null);
      if (prefs && (prefs.os_mode === "light" || prefs.os_mode === "dark")) {
        _osDetectedMode = prefs.os_mode;
      }
      const pref = (prefs && ["auto", "dark", "light"].includes(prefs.mode_pref))
        ? prefs.mode_pref
        : (_themeModePref || "auto");
      _themeModePref = pref;
      localStorage.setItem("gemma_theme_mode_pref", pref);
      const resolved = pref === "auto" ? _osDetectedMode : pref;
      setThemeMode(resolved, false, pref);
      syncThemeToBackend(document.documentElement.getAttribute("data-theme") || "obsidian", resolved, pref);
    } catch {}
    if (window.matchMedia) {
      const mq = window.matchMedia("(prefers-color-scheme: light)");
      const onOsChange = (ev) => {
        _osDetectedMode = ev.matches ? "light" : "dark";
        if (_themeModePref === "auto") {
          setThemeMode(_osDetectedMode, true, "auto");
        }
      };
      if (mq.addEventListener) mq.addEventListener("change", onOsChange);
      else if (mq.addListener) mq.addListener(onOsChange);
    }
  }

  function setHomeStudioTab(tab) {
    const isCad = tab !== "advisor";
    $("homeTabCad")?.classList.toggle("active", isCad);
    $("homeTabAdvisor")?.classList.toggle("active", !isCad);
    $("homeTabCad")?.setAttribute("aria-selected", String(isCad));
    $("homeTabAdvisor")?.setAttribute("aria-selected", String(!isCad));
    $("cadHeroCard")?.classList.toggle("hidden", !isCad);
    $("homeCadTools")?.classList.toggle("hidden", !isCad);
    $("advisorCard")?.classList.toggle("hidden", isCad);
    $("homeAdvisorTools")?.classList.toggle("hidden", isCad);
  }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    $("themeSelect").value = theme;
    localStorage.setItem("gemma_theme", theme);
    const pref = _themeModePref || "auto";
    const resolvedMode = pref === "auto" ? _osDetectedMode : pref;
    setThemeMode(resolvedMode, false, pref);
    syncThemeToBackend(theme, resolvedMode, pref);
    applyThemeIcons(theme);
  }

  function applyWorkspacePrefs() {
    const compact = localStorage.getItem("gemma_compact") === "true";
    const telemetry = localStorage.getItem("gemma_telemetry") !== "false";
    document.documentElement.setAttribute("data-compact", String(compact));
    document.documentElement.setAttribute("data-telemetry", String(telemetry));
    $("compactModeToggle").checked = compact;
    $("telemetryToggle").checked = telemetry;
    $("ttsAutoRead").checked = localStorage.getItem("gemma_tts_auto") === "true";
  }

  function updateContextMeter(promptTokens = state.lastPromptTokens) {
    const el = $("ctxMeter");
    const activeCtx = state.modelSettings?.num_ctx || state.hardwarePreset?.options?.num_ctx || state.capabilities?.context_length || 8192;
    if (!promptTokens || !activeCtx) { el.classList.add("hidden"); return; }
    const pct = Math.min(100, Math.round((promptTokens / activeCtx) * 100));
    el.className = `ctx-meter ${pct >= 85 ? "hot" : pct >= 60 ? "warn" : ""}`;
    el.textContent = `${(promptTokens / 1000).toFixed(1)}K / ${Math.round(activeCtx / 1024)}K ctx (${pct}%)`;
  }

  // ---- Health, Models, Capabilities & Live Hardware Auto-Calibrator ----
  async function refreshHealth() {
    try {
      const h = await api("/api/health");
      state.hardwareInfo = h.hardware || null;
      state.runningModels = h.running_models || {};
      $("statusDot").className = `status-dot ${h.online ? "online" : "offline"}`;
      $("statusText").textContent = h.online ? `Ollama ${h.version || "online"}` : "Ollama offline";
      if (h.boost) renderBoostUI(h.boost);
      const ramPill = $("liveRamPill");
      const activeRun = Object.entries(state.runningModels)[0];
      if (activeRun && activeRun[1]?.size) {
        ramPill.classList.remove("hidden");
        ramPill.textContent = `● ${formatBytes(activeRun[1].size)} RAM`;
      } else {
        ramPill.classList.add("hidden");
      }
      // Thermal Guard Pill (sysfs)
      const tp = $("thermalPill");
      if (tp) {
        if (typeof h.cpu_temp_c === "number") {
          tp.classList.remove("hidden", "warm", "hot");
          tp.textContent = `🌡 ${Math.round(h.cpu_temp_c)}°C`;
          if (h.cpu_temp_c >= 88) { tp.classList.add("hot"); tp.title = `CPU running hot (${h.cpu_temp_c}°C) — consider lowering threads or pausing long CAD runs`; }
          else if (h.cpu_temp_c >= 78) { tp.classList.add("warm"); tp.title = `CPU warm (${h.cpu_temp_c}°C)`; }
          else { tp.title = `CPU temperature: ${h.cpu_temp_c}°C (healthy)`; }
        } else {
          tp.classList.add("hidden");
        }
      }
      // Live eGPU Hot-Plug Watch
      if (typeof h.egpu_connected === "boolean") {
        if (state.lastEgpuConnected !== null && state.lastEgpuConnected !== h.egpu_connected) {
          const gpuName = h.hardware?.gpu?.name || "eGPU";
          toast(
            h.egpu_connected
              ? `eGPU Connected (${gpuName})! Open ⚡ Tune → Auto-Calibrate to offload to VRAM.`
              : "eGPU Disconnected — switched back to onboard CPU calibration.",
            "success"
          );
          if (state.currentModel) calibrateHardware(false);
        }
        state.lastEgpuConnected = h.egpu_connected;
      }
    } catch (_) {
      $("statusDot").className = "status-dot offline";
      $("statusText").textContent = "Server offline";
    }
  }

  async function calibrateHardware(allModels = false) {
    if (!state.currentModel && !allModels) { toast("Select a Gemma model first.", "error"); return; }
    try {
      const res = await api("/api/hardware/calibrate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: state.currentModel || null, all_models: allModels }),
      });
      state.hardwareInfo = res.hardware;
      if (res.settings) state.modelSettings = res.settings;
      if (res.hardware_preset) state.hardwarePreset = res.hardware_preset;
      renderCapabilitiesUI(state.capabilities, state.modelSettings, state.hardwarePreset);
      syncTuneBar();
      if (!$("settingsBackdrop").classList.contains("hidden")) openSettingsDrawer();
      const hw = res.hardware || {};
      const gpuTag = hw.gpu?.gpu_offload ? `${hw.gpu.name} (${hw.gpu.vram_gb}GB)` : `${hw.physical_cores}C/${hw.logical_threads}T · ${hw.total_ram_gb}GB RAM`;
      toast(
        allModels
          ? `Calibrated ${res.calibrated.length} model(s) for ${gpuTag}`
          : `Calibrated ${state.currentModel}: ${res.hardware_preset?.summary || gpuTag}`,
        "success"
      );
    } catch (err) {
      toast(`Hardware calibration failed: ${err.message}`, "error");
    }
  }

  async function refreshModels(preserveSelection = true, forceCapsRefresh = false) {
    try {
      const data = await api("/api/models");
      state.models = data.models || [];
      state.cloudModels = data.cloud_models || [];
      state.hasGeminiKey = Boolean(data.has_gemini_key);
      const sel = $("modelSelect");
      sel.innerHTML = "";
      const allValid = [...state.models.map((m) => m.name), ...state.cloudModels.map((m) => m.name)];
      if (!allValid.length) {
        sel.innerHTML = `<option value="">No models available</option>`;
        state.currentModel = "";
        renderCapabilitiesUI(null, null, null);
        return;
      }
      if (state.models.length) {
        const ogLocal = document.createElement("optgroup");
        ogLocal.label = "◆ Local Gemma (Ollama)";
        state.models.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.name;
          const meta = [m.parameter_size, m.quantization_level].filter(Boolean).join(" · ");
          opt.textContent = `${m.loaded ? "● " : ""}${m.name}${meta ? ` (${meta})` : ""}`;
          ogLocal.appendChild(opt);
        });
        sel.appendChild(ogLocal);
      }
      if (state.cloudModels.length) {
        const ogCloud = document.createElement("optgroup");
        ogCloud.label = state.hasGeminiKey ? "✦ Google Gemini (Cloud API · Ready)" : "✦ Google Gemini (Cloud API · Add Key)";
        state.cloudModels.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.name;
          opt.textContent = m.label || m.name;
          ogCloud.appendChild(opt);
        });
        sel.appendChild(ogCloud);
      }
      if (!preserveSelection || !allValid.includes(state.currentModel)) {
        const loaded = state.models.find((m) => m.loaded);
        state.currentModel = loaded ? loaded.name : allValid[0];
      }
      sel.value = state.currentModel;
      localStorage.setItem("gemma_last_model", state.currentModel);
      await loadModelCapabilities(state.currentModel, forceCapsRefresh);
    } catch (err) {
      toast(`Could not load Gemma models: ${err.message}`, "error");
    }
  }

  async function loadModelCapabilities(modelName, forceRefresh = false) {
    if (!modelName) { renderCapabilitiesUI(null, null, null); return; }
    try {
      const data = await api(`/api/models/${encodeURIComponent(modelName)}/capabilities${forceRefresh ? "?refresh=true" : ""}`);
      state.capabilities = data.capabilities;
      state.modelSettings = data.settings;
      state.hardwarePreset = data.hardware_preset || null;
      renderCapabilitiesUI(state.capabilities, state.modelSettings, state.hardwarePreset);
      syncTuneBar();
    } catch (err) {
      toast(`Capability check failed: ${err.message}`, "error");
    }
  }

  function getEffectiveParams() {
    const s = state.modelSettings || {};
    const rx = state.hardwarePreset?.options || {};
    return {
      num_thread: s.num_thread ?? rx.num_thread ?? 3,
      num_ctx: s.num_ctx ?? rx.num_ctx ?? 8192,
      num_batch: s.num_batch ?? rx.num_batch ?? 256,
      temperature: s.temperature ?? rx.temperature ?? 0.7,
      top_p: s.top_p ?? rx.top_p ?? 0.95,
      top_k: s.top_k ?? rx.top_k ?? 64,
      repeat_penalty: s.repeat_penalty ?? rx.repeat_penalty ?? 1.05,
      num_predict: s.num_predict ?? rx.num_predict ?? -1,
      keep_alive: s.keep_alive ?? state.hardwarePreset?.keep_alive ?? "-1",
      seed: s.seed ?? null,
    };
  }

  const BOOST_LEVEL_INFO = {
    0: { name: "Off", desc: "Normal desktop — nothing changed." },
    1: { name: "Light", desc: "GNOME UI animations OFF · SyncThing, Tailscale & all background apps stay ON." },
    2: { name: "Balanced", desc: "Animations OFF + Performance power + pauses GNOME indexers · SyncThing & Tailscale stay ON." },
    3: { name: "Maximum", desc: "All of Balanced + temporarily pauses SyncThing while open (Tailscale/SSH/fans stay ON)." },
  };

  function renderBoostUI(boost) {
    if (!boost) return;
    state.boostStatus = boost;
    const lvl = Number(boost.level ?? (boost.active ? 1 : 0));
    const meta = BOOST_LEVEL_INFO[lvl] || BOOST_LEVEL_INFO[0];
    const badgeText = `L${lvl} · ${meta.name}`;
    const badgeCls = `ram-fit ${lvl === 0 ? "" : lvl === 3 ? "heavy" : "good"}`;

    const btn = $("quickBoostBtn"), dot = $("quickBoostDot"), lbl = $("quickBoostLabel");
    if (btn) {
      btn.classList.toggle("active", lvl > 0);
      btn.title = boost.summary || `System Turbo Boost ${badgeText} (auto-restores on close)`;
    }
    if (dot) dot.className = `pill-dot ${lvl > 0 ? "on" : ""}`;
    if (lbl) lbl.textContent = lvl > 0 ? `Boost L${lvl}` : "Boost Off";

    if ($("boostDrawerStatus")) $("boostDrawerStatus").textContent = boost.summary || "Boost Off (Normal Desktop)";
    if ($("boostAutoToggle")) $("boostAutoToggle").checked = Boolean(boost.prefs?.auto_boost_on_launch ?? true);

    ["boostPopSlider", "boostLevelSlider"].forEach((id) => { if ($(id)) $(id).value = String(lvl); });
    ["boostPopBadge", "boostLevelBadge"].forEach((id) => { if ($(id)) { $(id).textContent = badgeText; $(id).className = badgeCls; } });
    document.querySelectorAll(".boost-lvl-row").forEach((row) => {
      row.classList.toggle("active", Number(row.dataset.boostLvl) === lvl);
    });
  }

  async function setSystemBoostLevel(level, persistDefault = true) {
    const lvl = Math.max(0, Math.min(3, parseInt(level, 10) || 0));
    try {
      const res = await api("/api/system/boost/level", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ level: lvl, persist_default: persistDefault }),
      });
      renderBoostUI(res);
      toast(lvl === 0 ? "Boost Off — all Fedora settings & services restored." : res.summary, "success");
    } catch (err) { toast(`Boost change failed: ${err.message}`, "error"); }
  }

  async function saveBoostPrefs() {
    try {
      const res = await api("/api/system/boost/prefs", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          auto_boost_on_launch: $("boostAutoToggle").checked,
          default_level: parseInt($("boostLevelSlider")?.value ?? "1", 10),
        }),
      });
      renderBoostUI(res);
    } catch (_) {}
  }


  async function refreshZramAndTailscale() {
    try {
      const [z, ts, updCfg] = await Promise.all([
        api("/api/system/zram").catch(() => null),
        api("/api/system/tailscale").catch(() => null),
        api("/api/system/updates/config").catch(() => null),
      ]);
      if (updCfg) {
        const _curVer = updCfg.current_version || "10.5.2";
        if ($("updateCurrentVer")) $("updateCurrentVer").textContent = `v${_curVer}`;
        if ($("appHeaderVersion")) $("appHeaderVersion").textContent = `v${_curVer}`;
        document.title = `Gemma Studio v${_curVer}`;
        if ($("updateFeedUrlInput") && !$("updateFeedUrlInput").value) $("updateFeedUrlInput").value = updCfg.feed_url || "";
      }
      if (z) {
        if ($("zramToggle")) $("zramToggle").checked = Boolean(z.safety_net_enabled);
        if ($("zramStatusText")) {
          $("zramStatusText").textContent = z.active_swap
            ? `Active /dev/zram0: ${z.size_gb} GB (${z.safety_net_enabled ? "8 GB safety net ON" : "default size"} · temporary, reverts on reboot).`
            : "Linux zram0 not active on this host.";
        }
      }
      if (ts) {
        if ($("tailscaleToggle")) $("tailscaleToggle").checked = Boolean(ts.enabled);
        if ($("tailscaleUrlCode")) $("tailscaleUrlCode").textContent = ts.remote_url || "http://<tailscale-ip>:8420";
        if ($("tailscaleStatusText")) {
          $("tailscaleStatusText").textContent = ts.enabled
            ? `Remote Mesh ON (${ts.tailscale_ip || "Tailscale"}) — open URL below on your phone/handheld.`
            : `Local-only (127.0.0.1). Flip ON to reach Gemma Studio over Tailscale${ts.tailscale_ip ? ` (${ts.tailscale_ip})` : ""}.`;
        }
      }
    } catch (_) {}
  }

  // ---- Built-In Help & Tool Reference Modal ----
  const HELP_CAT_META = [
    ["bridge", "Gemma ↔ Gemini Bridge", 'Try: "Ask Gemini 2.5 Pro to double-check this architecture"'],
    ["gemini", "Gemini Link Vault", 'Try: "Find what Gemini told me about my workshop setup"'],
    ["web", "Live Web Access", 'Try: "Look up the latest Linux kernel release notes"'],
    ["mail", "Multi-Inbox Email (Hotmail, Gmail, Yahoo, iCloud & Business)", 'Try: "Scan all my email accounts for unwanted subscriptions and clean them up"'],
    ["google", "Google Workspace Suite", 'Try: "Find my invoice from last month in Drive or Gmail"'],
    ["cad", "3D CAD & Slicers", 'Try: "Design a wall mount with 4mm screw holes and export an STL"'],
    ["apps", "Desktop App Launcher", 'Try: "Open OrcaSlicer" or "What apps are installed?"'],
    ["creative", "Creative & Media Studio", 'Try: "Resize this PNG to 512px" or "Trim this video to 15 seconds"'],
    ["dev", "Dev, Android & Workspace", 'Try: "Check git status in ExCaliber" or "List connected ADB devices"'],
    ["office", "Office, PDF & Clipboard", 'Try: "Extract text from this PDF" or "Copy that summary to my clipboard"'],
    ["sysnet", "Sync, Tailscale & Bench", 'Try: "Check my CPU temps, SSD health, and Tailscale status"'],
    ["local", "Local Utilities", 'Try: "Calculate 18.5 * 24 / 3.2" or "How much RAM is free?"'],
  ];

  function renderHelpTools(filter = "") {
    const container = $("helpToolsList");
    if (!container) return;
    const q = (filter || "").trim().toLowerCase();
    container.innerHTML = "";
    if ($("helpToolsCount")) $("helpToolsCount").textContent = String(state.tools.length);
    let shown = 0;
    HELP_CAT_META.forEach(([cat, title, example]) => {
      const items = state.tools.filter((t) => (t.category || "local") === cat && (!q || t.label.toLowerCase().includes(q) || t.description.toLowerCase().includes(q) || title.toLowerCase().includes(q)));
      if (!items.length) return;
      shown += items.length;
      const card = document.createElement("div");
      card.className = "info-card mb-14 mt-0";
      card.innerHTML = `<div class="section-head-row"><strong class="card-title">${escapeHtml(title)}</strong><span class="muted">${escapeHtml(example)}</span></div><div class="help-tool-items mt-8">${items.map((t) => `<div class="help-tool-row"><strong>${escapeHtml(t.label)}</strong><span class="muted">${escapeHtml(t.description)}</span></div>`).join("")}</div>`;
      container.appendChild(card);
    });
    if (!shown) container.innerHTML = '<div class="muted" style="padding:12px;">No matching tools found.</div>';
  }

  function openHelpModal(tab = "start") {
    renderHelpTools($("helpToolSearch")?.value || "");
    $("helpTabs")?.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.htab === tab));
    ["start", "tools", "boost", "api"].forEach((k) => $(`htab-${k}`)?.classList.toggle("hidden", k !== tab));
    $("helpBackdrop")?.classList.remove("hidden");
  }

  function syncAgentModeUI(caps, settings) {
    const toggle = $("composerAgentToggle");
    const box = $("composerBox");
    const capable = Boolean(caps && caps.agentic_capable);
    if (!toggle) return;
    if (!capable) {
      toggle.classList.add("hidden");
      box?.classList.remove("agent-active");
      return;
    }
    const mode = settings?.agent_mode === "agent" ? "agent" : "quick";
    toggle.classList.remove("hidden");
    toggle.querySelectorAll(".agent-seg").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
    box?.classList.toggle("agent-active", mode === "agent");
  }

  async function setAgentMode(mode) {
    if (!state.currentModel || !state.capabilities?.agentic_capable) return;
    const next = mode === "agent" ? "agent" : "quick";
    const s = state.modelSettings || {};
    try {
      const payload = {
        ...s,
        agent_mode: next,
        tools_enabled: next === "agent" ? true : Boolean(s.tools_enabled ?? true),
        thinking_mode: state.capabilities.thinking ? (next === "agent" ? "on" : "off") : (s.thinking_mode || "auto"),
      };
      const res = await api(`/api/models/${encodeURIComponent(state.currentModel)}/settings`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
      });
      state.modelSettings = res.settings;
      renderCapabilitiesUI(state.capabilities, state.modelSettings, state.hardwarePreset);
      toast(
        next === "agent"
          ? `${state.currentModel}: Deep Agent ON (Action Agent: prices, tickets, bookings, web tasks — up to 16 steps; auto-frees RAM when idle)`
          : `${state.currentModel}: Quick Chat ON (fast direct responses)`,
        "success"
      );
    } catch (err) { toast(`Could not switch mode: ${err.message}`, "error"); }
  }

  function renderCapabilitiesUI(caps, settings, hwPreset) {
    const bar = $("capabilityBar");
    if (bar) bar.innerHTML = "";
    if (!caps) {
      ["quickThinkingWrap", "composerAgentToggle"].forEach((id) => $(id)?.classList.add("hidden"));
      $("composerBox")?.classList.remove("agent-active");
      $("attachImageBtn").disabled = true;
      return;
    }

    const eff = getEffectiveParams();
    const badges = [];
    if (caps.vision) badges.push(["vision", "Vision"]);
    if (caps.tools) badges.push(["tools", "Tools"]);
    if (caps.thinking) badges.push(["thinking", "Thinking"]);
    if (caps.agentic_capable) badges.push(["agent", "Deep Agent Ready"]);
    if (caps.audio) badges.push(["audio", "Audio"]);
    if (caps.quantization_level) badges.push(["meta", caps.quantization_level]);
    badges.push(["hw", `⚡ ${eff.num_thread}T · ${Math.round(eff.num_ctx / 1024)}K · T${Number(eff.temperature).toFixed(1)}`]);

    badges.forEach(([cls, label]) => {
      const span = document.createElement("span");
      span.className = `cap-badge ${cls}`;
      span.textContent = label;
      bar.appendChild(span);
    });

    // Home screen kept clean without non-interactive model telemetry clutter
    $("attachImageBtn").disabled = false;
    $("attachImageBtn").title = caps.vision ? "Attach images or code/text files (drag & drop)" : "Attach code/text files (.py, .scad, .txt, .json, .csv, .log)";
    if (!caps.vision && state.pendingImages.length) { state.pendingImages = []; renderAttachments(); }

    const thinkWrap = $("quickThinkingWrap");
    if (caps.thinking) {
      thinkWrap.classList.remove("hidden");
      const mode = settings?.thinking_mode || "auto";
      populateThinkingSelect($("quickThinkingSelect"), caps, mode);
      thinkWrap.classList.toggle("active", mode !== "off");
      $("quickThinkingDot").className = `pill-dot ${mode === "off" ? "" : "on"}`;
    } else thinkWrap.classList.add("hidden");


    syncAgentModeUI(caps, settings);
    updateContextMeter();
    updateImpactBadges(eff);
  }

  function populateThinkingSelect(selectEl, caps, currentMode) {
    selectEl.innerHTML = "";
    const opts = [["auto", "Auto · Smart"], ["on", "On · Deep"], ["off", "Off · Fast"]];
    (caps.thinking_values || []).filter((v) => typeof v === "string").forEach((lvl) => opts.push([lvl, lvl[0].toUpperCase() + lvl.slice(1)]));
    opts.forEach(([v, l]) => { const o = document.createElement("option"); o.value = v; o.textContent = l; selectEl.appendChild(o); });
    selectEl.value = opts.some(([v]) => v === currentMode) ? currentMode : "auto";
  }

  async function persistCurrentModelSettings() {
    if (!state.currentModel || !state.modelSettings) return;
    const res = await api(`/api/models/${encodeURIComponent(state.currentModel)}/settings`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state.modelSettings),
    });
    state.modelSettings = res.settings;
    renderCapabilitiesUI(state.capabilities, state.modelSettings, state.hardwarePreset);
  }

  // ---- On-the-Fly Live Parameter Tuning Bar ----
  function syncTuneBar() {
    if (!state.modelSettings) return;
    const eff = getEffectiveParams();
    const ctxSel = $("tuneCtxSelect");
    const stdCtx = ["2048", "4096", "8192", "16384", "32768", "65536", "131072"];
    if (stdCtx.includes(String(eff.num_ctx))) {
      ctxSel.value = String(eff.num_ctx);
      $("tuneCtxCustomWrap").classList.add("hidden");
    } else {
      ctxSel.value = "custom";
      $("tuneCtxCustomWrap").classList.remove("hidden");
      $("tuneCtxCustom").value = eff.num_ctx;
    }
    $("tuneThreads").value = eff.num_thread;
    $("tuneBatch").value = eff.num_batch;
    $("tuneTemp").value = eff.temperature;
    $("tuneTempVal").textContent = Number(eff.temperature).toFixed(2);
    $("tuneTopP").value = eff.top_p;
    $("tuneTopK").value = eff.top_k;
    $("tuneRepeat").value = eff.repeat_penalty;
    $("tuneMaxTok").value = eff.num_predict;
    $("tuneKeepAlive").value = String(eff.keep_alive);
    $("tuneSeed").value = eff.seed ?? "";
    if ($("tuneComputeMode")) $("tuneComputeMode").value = state.modelSettings?.compute_mode || "auto";
    const hw = state.hardwareInfo;
    $("tuneHwBadge").textContent = hw ? `${hw.physical_cores}C/${hw.logical_threads}T · ${hw.total_ram_gb}GB RAM · auto-saved` : "Auto-saved per model";
    updateImpactBadges(eff);
  }

  function scheduleTuneBarSave() {
    if (!state.currentModel || !state.modelSettings) return;
    const ctxVal = $("tuneCtxSelect").value === "custom" ? parseOptInt($("tuneCtxCustom").value) : parseInt($("tuneCtxSelect").value, 10);
    Object.assign(state.modelSettings, {
      num_ctx: ctxVal,
      num_thread: parseOptInt($("tuneThreads").value),
      num_batch: parseOptInt($("tuneBatch").value),
      temperature: parseOptFloat($("tuneTemp").value),
      top_p: parseOptFloat($("tuneTopP").value),
      top_k: parseOptInt($("tuneTopK").value),
      repeat_penalty: parseOptFloat($("tuneRepeat").value),
      num_predict: parseOptInt($("tuneMaxTok").value),
      keep_alive: $("tuneKeepAlive").value,
      seed: parseOptInt($("tuneSeed").value),
      compute_mode: $("tuneComputeMode")?.value || state.modelSettings?.compute_mode || "auto",
    });
    $("tunePresets").querySelectorAll(".preset-btn").forEach((b) => b.classList.remove("active"));
    renderCapabilitiesUI(state.capabilities, state.modelSettings, state.hardwarePreset);
    clearTimeout(state.tuneSaveTimer);
    state.tuneSaveTimer = setTimeout(() => persistCurrentModelSettings().catch(() => {}), 350);
  }

  // ---- Per-Model Settings Drawer ----
  function openSettingsDrawer() {
    if (!state.currentModel || !state.capabilities) { toast("Select a Gemma model first.", "error"); return; }
    const caps = state.capabilities, s = state.modelSettings || {};
    $("settingsModelTitle").textContent = state.currentModel;
    $("settingsModelSub").textContent = `${caps.family || "Gemma"} · ${caps.parameter_size || ""} · ${caps.quantization_level || ""}`;

    const capGrid = $("settingsCapGrid"); capGrid.innerHTML = "";
    [["Vision", caps.vision, "vision"], ["Tool Calling", caps.tools, "tools"], ["Thinking", caps.thinking, "thinking"], ["Audio", caps.audio, "audio"]].forEach(([label, ok, cls]) => {
      const b = document.createElement("span");
      b.className = `cap-badge ${ok ? cls : "meta"}`;
      b.textContent = `${ok ? "✓" : "✕"} ${label}`;
      capGrid.appendChild(b);
    });

    const hw = state.hardwareInfo, rx = state.hardwarePreset;
    $("autoOptimizeToggle").checked = s.auto_optimize !== false;
    $("hwPresetSummary").innerHTML = hw && rx
      ? `<strong>${escapeHtml(hw.cpu_model)}</strong> (${hw.physical_cores}C/${hw.logical_threads}T · ${hw.total_ram_gb} GB RAM · ${escapeHtml(hw.gpu?.name || "CPU")})<br/>Optimal: <strong>${escapeHtml(rx.summary)}</strong>`
      : "Hardware auto-tuning active.";

    $("settingsNumThread").value = s.num_thread ?? "";
    $("settingsNumCtx").value = s.num_ctx ?? "";
    $("settingsNumBatch").value = s.num_batch ?? "";
    $("settingsKeepAlive").value = String(s.keep_alive ?? "-1");
    if ($("settingsComputeMode")) $("settingsComputeMode").value = s.compute_mode || "auto";
    if (state.boostStatus) renderBoostUI(state.boostStatus);
    $("streamEnabledToggle").checked = s.stream_enabled !== false;

    const toolsToggle = $("modelToolsToggle"), webToggle = $("modelWebToggle"), googleToggle = $("modelGoogleSuiteToggle"), cadToggle = $("modelCadToggle"), deskToggle = $("modelDesktopAppsToggle");
    const checklist = $("toolsChecklist"); checklist.innerHTML = "";

    if (caps.tools) {
      toolsToggle.disabled = false; toolsToggle.checked = Boolean(s.tools_enabled);
      [webToggle, googleToggle, cadToggle, deskToggle].forEach((el) => (el.disabled = !toolsToggle.checked));
      webToggle.checked = Boolean(s.web_access_enabled ?? true);
      googleToggle.checked = Boolean(s.google_suite_enabled ?? true);
      cadToggle.checked = Boolean(s.cad_tools_enabled ?? true);
      deskToggle.checked = Boolean(s.desktop_apps_enabled ?? true);
      $("toolsSupportNote").textContent = "OFF = faster pure-chat replies · ON = Gemma can invoke enabled tools below.";
      [["bridge", "Gemma ↔ Gemini Live Bridge"], ["gemini", "Gemini Link Vault"], ["web", "Google Web"], ["google", "Google Workspace Suite"], ["cad", "3D CAD & Slicers"], ["apps", "Desktop App Launcher"], ["creative", "Creative & Media Studio"], ["dev", "Dev, Android & Workspace"], ["office", "Office, PDF & Clipboard"], ["sysnet", "Sync, Tailscale & Bench"], ["local", "Local Fedora Utilities"]].forEach(([cat, title]) => {
        const items = state.tools.filter((t) => (t.category || "local") === cat);
        if (!items.length) return;
        const h = document.createElement("div"); h.className = "tool-cat-label"; h.textContent = title; checklist.appendChild(h);
        items.forEach((t) => {
          const row = document.createElement("label"); row.className = "tool-check-row";
          row.innerHTML = `<input type="checkbox" value="${escapeHtml(t.id)}" ${(s.enabled_tools || []).includes(t.id) ? "checked" : ""} ${toolsToggle.checked ? "" : "disabled"} /><div><strong>${escapeHtml(t.label)}</strong><span>${escapeHtml(t.description)}</span></div>`;
          checklist.appendChild(row);
        });
      });
    } else {
      [toolsToggle, webToggle, googleToggle, cadToggle, deskToggle].forEach((el) => { el.checked = false; el.disabled = true; });
      $("toolsSupportNote").textContent = `${state.currentModel} does not advertise tool-calling support in Ollama.`;
    }

    const agentSec = $("agentModeSection");
    if (caps?.agentic_capable) {
      agentSec.classList.remove("hidden");
      $("settingsAgentModeToggle").checked = (s.agent_mode === "agent");
      $("agentModeReason").textContent = caps.agentic_reason || "Supports multi-step autonomous agent workflows.";
    } else {
      agentSec.classList.add("hidden");
    }
    $("thinkingSettingsSection").classList.toggle("hidden", !caps.thinking);
    if (caps.thinking) populateThinkingSelect($("settingsThinkingSelect"), caps, s.thinking_mode || "auto");
    $("settingsSystemPrompt").value = s.system_prompt || "";

    const tempRange = $("settingsTempRange");
    if (s.temperature !== null && s.temperature !== undefined) {
      tempRange.value = s.temperature; tempRange.dataset.isDefault = "false"; $("tempValueLabel").textContent = Number(s.temperature).toFixed(2);
    } else {
      tempRange.value = 0.7; tempRange.dataset.isDefault = "true"; $("tempValueLabel").textContent = "Default";
    }
    $("settingsTopP").value = s.top_p ?? "";
    $("settingsTopK").value = s.top_k ?? "";
    $("settingsRepeat").value = s.repeat_penalty ?? "";
    $("settingsNumPredict").value = s.num_predict ?? "";
    $("voiceLangSelect").value = localStorage.getItem("gemma_voice_lang") || "en-US";
    updateImpactBadges();
    refreshZramAndTailscale();
    $("settingsBackdrop").classList.remove("hidden");
  }

  async function saveModelSettingsFromDrawer() {
    const enabledTools = Array.from($("toolsChecklist").querySelectorAll('input[type="checkbox"]:checked')).map((el) => el.value);
    const tempRange = $("settingsTempRange");
    localStorage.setItem("gemma_voice_lang", $("voiceLangSelect").value);

    state.modelSettings = {
      model_name: state.currentModel,
      tools_enabled: $("modelToolsToggle").checked,
      web_access_enabled: $("modelWebToggle").checked,
      google_suite_enabled: $("modelGoogleSuiteToggle").checked,
      cad_tools_enabled: $("modelCadToggle").checked,
      desktop_apps_enabled: $("modelDesktopAppsToggle").checked,
      enabled_tools: enabledTools,
      thinking_mode: state.capabilities?.thinking ? $("settingsThinkingSelect").value : "auto",
      auto_optimize: $("autoOptimizeToggle").checked,
      num_thread: parseOptInt($("settingsNumThread").value),
      num_ctx: parseOptInt($("settingsNumCtx").value),
      num_batch: parseOptInt($("settingsNumBatch").value),
      keep_alive: $("settingsKeepAlive").value,
      system_prompt: $("settingsSystemPrompt").value,
      temperature: tempRange.dataset.isDefault === "true" ? null : parseFloat(tempRange.value),
      top_p: parseOptFloat($("settingsTopP").value),
      top_k: parseOptInt($("settingsTopK").value),
      repeat_penalty: parseOptFloat($("settingsRepeat").value),
      num_predict: parseOptInt($("settingsNumPredict").value),
      seed: state.modelSettings?.seed ?? null,
      stream_enabled: $("streamEnabledToggle").checked,
      agent_mode: (state.capabilities?.agentic_capable && $("settingsAgentModeToggle").checked) ? "agent" : "quick",
      compute_mode: $("settingsComputeMode")?.value || "auto",
    };
    try {
      await persistCurrentModelSettings();
      syncTuneBar();
      $("settingsBackdrop").classList.add("hidden");
      toast(`Saved settings for ${state.currentModel}`, "success");
    } catch (err) {
      toast(`Failed to save settings: ${err.message}`, "error");
    }
  }

  // ---- Integrations Hub & Autonomous 3D Design Lab ----
  // ---- v5.1 Multi-Account Email Hub (IMAP + SMTP) ----
  let _mailPresets = {};
  async function refreshMailAccounts() {
    const list = $("mailAccountsList");
    if (!list) return;
    try {
      const data = await api("/api/mail/accounts");
      _mailPresets = data.presets || {};
      const accts = data.accounts || [];
      if (!accts.length) {
        list.innerHTML = '<div class="muted" style="padding:8px;">No email accounts linked yet. Add your Hotmail, Outlook, Gmail, Yahoo, iCloud, or business email above.</div>';
        return;
      }
      list.innerHTML = "";
      accts.forEach((a) => {
        const card = document.createElement("div");
        card.className = "all-app-row";
        card.innerHTML = `
          <div>
            <strong>${escapeHtml(a.label)}</strong> <span class="muted">(${escapeHtml(a.email)})</span>
            <div class="muted" style="font-size:11px;">${escapeHtml(a.imap_host)}:${a.imap_port} · SMTP ${escapeHtml(a.smtp_host || "—")}:${a.smtp_port}</div>
          </div>
          <div class="flex-row" style="gap:6px;">
            <button type="button" class="tiny-btn" data-mail-test="${escapeHtml(a.id)}">Test</button>
            <button type="button" class="tiny-btn" data-mail-scan="${escapeHtml(a.email)}">Scan Subs</button>
            <button type="button" class="tiny-btn" data-mail-del="${escapeHtml(a.id)}" style="color:var(--red);">Remove</button>
          </div>
        `;
        list.appendChild(card);
      });
      list.querySelectorAll("[data-mail-test]").forEach((b) => b.addEventListener("click", async () => {
        toast("Testing IMAP connection…");
        const r = await api(`/api/mail/accounts/${encodeURIComponent(b.dataset.mailTest)}/test`, { method: "POST" });
        toast(r.ok ? r.message : (r.error || "Connection failed"), r.ok ? "success" : "error");
      }));
      list.querySelectorAll("[data-mail-scan]").forEach((b) => b.addEventListener("click", () => {
        closeIntegrationsModal();
        sendMessage(`Scan my linked email account ${b.dataset.mailScan} for unnecessary subscriptions, newsletters, and promotional emails. List them grouped by sender with unsubscribe links and ask which ones I want you to clean up.`);
      }));
      list.querySelectorAll("[data-mail-del]").forEach((b) => b.addEventListener("click", async () => {
        await api(`/api/mail/accounts/${encodeURIComponent(b.dataset.mailDel)}`, { method: "DELETE" });
        toast("Email account removed.", "success");
        refreshMailAccounts();
      }));
    } catch (_) {}
  }


  const CUSTOM_API_PRESETS = {
    custom: { name: "", base_url: "", auth_type: "bearer", header_name: "X-API-Key", key_url: "", hint: "Enter any website name, its API Base URL, and your key." },
    github: { name: "GitHub", base_url: "https://api.github.com", auth_type: "bearer", header_name: "Authorization", key_url: "https://github.com/settings/tokens", hint: "Generate a Personal Access Token on GitHub and paste it above." },
    octoprint: { name: "OctoPrint", base_url: "http://octopi.local/api", auth_type: "header", header_name: "X-Api-Key", key_url: "http://octopi.local/", hint: "Find your Application Key in OctoPrint Settings → API (adjust IP if not octopi.local)." },
    homeassistant: { name: "Home Assistant", base_url: "http://homeassistant.local:8123/api", auth_type: "bearer", header_name: "Authorization", key_url: "http://homeassistant.local:8123/profile/security", hint: "Create a Long-Lived Access Token under Home Assistant Profile → Security." },
    tmdb: { name: "TMDB", base_url: "https://api.themoviedb.org/3", auth_type: "bearer", header_name: "Authorization", key_url: "https://www.themoviedb.org/settings/api", hint: "Paste your TMDB API Read Access Token (Bearer)." },
    igdb: { name: "IGDB", base_url: "https://api.igdb.com/v4", auth_type: "bearer", header_name: "Authorization", key_url: "https://dev.twitch.tv/console/apps", hint: "Uses a Twitch/IGDB OAuth Bearer token for game metadata." },
    openweather: { name: "OpenWeather", base_url: "https://api.openweathermap.org/data/2.5", auth_type: "query", header_name: "appid", key_url: "https://home.openweathermap.org/api_keys", hint: "Free weather API key passed automatically as ?appid=." },
    notion: { name: "Notion", base_url: "https://api.notion.com/v1", auth_type: "bearer", header_name: "Authorization", key_url: "https://www.notion.so/my-integrations", hint: "Create a Notion Internal Integration secret and share pages with it." },
  };

  function syncCustomApiAuthVisibility() {
    const auth = $("customApiAuthSelect")?.value || "bearer";
    const showHdr = auth === "header" || auth === "query";
    $("customApiHeaderWrap")?.classList.toggle("hidden", !showHdr);
    if ($("customApiHeaderLabel")) {
      $("customApiHeaderLabel").textContent = auth === "query" ? "Query Param Name (e.g. appid)" : "Header Name (e.g. X-API-Key)";
    }
  }

  function applyCustomApiPreset() {
    const pid = $("customApiPresetSelect")?.value || "custom";
    const pr = CUSTOM_API_PRESETS[pid] || CUSTOM_API_PRESETS.custom;
    if (pid !== "custom") {
      if ($("customApiNameInput")) $("customApiNameInput").value = pr.name;
      if ($("customApiBaseInput")) $("customApiBaseInput").value = pr.base_url;
      if ($("customApiAuthSelect")) $("customApiAuthSelect").value = pr.auth_type;
      if ($("customApiHeaderInput")) $("customApiHeaderInput").value = pr.header_name;
    }
    if ($("customApiPortalInput")) $("customApiPortalInput").value = pr.key_url || "";
    if ($("customApiHint")) $("customApiHint").textContent = pr.hint || "";
    $("customApiGetKeyBtn")?.classList.toggle("hidden", !pr.key_url);
    syncCustomApiAuthVisibility();
  }

  let _gamingProvidersCache = [];

  function syncGamingProviderForm() {
    const sel = $("gamingProviderSelect");
    if (!sel) return;
    const pid = sel.value;
    const p = _gamingProvidersCache.find((x) => x.id === pid);
    if (!p) return;
    if ($("gamingProviderHint")) $("gamingProviderHint").textContent = p.hint || "";
    $("gamingKeyWrap")?.classList.toggle("hidden", !p.needs_key);
    if (p.secondary_label) {
      $("gamingSecWrap")?.classList.remove("hidden");
      if ($("gamingSecLabel")) $("gamingSecLabel").textContent = p.secondary_label;
      if ($("gamingSecInput")) $("gamingSecInput").placeholder = p.secondary_placeholder || "";
    } else {
      $("gamingSecWrap")?.classList.add("hidden");
    }
  }

  async function refreshSavedKeysVault() {
    const list = $("savedKeysList");
    if (!list) return;
    try {
      const data = await api("/api/keys/vault");
      const keys = data.keys || [];
      if ($("savedKeysCount")) $("savedKeysCount").textContent = String(keys.length);
      list.innerHTML = "";
      if (!keys.length) {
        list.innerHTML = '<div class="muted" style="padding:8px;text-align:center;">No API keys saved yet. Add Gemini, Gaming, or Custom Website keys below—they will appear here for 1-click copy &amp; refresh.</div>';
        return;
      }
      keys.forEach((k) => {
        const row = document.createElement("div");
        row.className = "saved-key-row";
        const metaSub = [k.status, k.last_checked ? `Checked ${k.last_checked}` : ""].filter(Boolean).join(" · ");
        row.innerHTML = `
          <div class="saved-key-meta">
            <div class="saved-key-head">
              <strong>${escapeHtml(k.name)}</strong>
              <code class="saved-key-code" data-masked="${escapeHtml(k.masked_key)}">${escapeHtml(k.masked_key)}</code>
            </div>
            <div class="muted" style="font-size:11px;">${escapeHtml(metaSub)}</div>
          </div>
          <div class="flex-row" style="gap:4px;flex-wrap:wrap;">
            ${k.can_reveal ? '<button type="button" class="tiny-btn" data-kshow title="Show or hide key">Show</button><button type="button" class="tiny-btn" data-kcopy title="Copy API key to clipboard">Copy</button>' : ""}
            <button type="button" class="tiny-btn" data-krefresh title="Refresh token or verify key is active">🔄 Check</button>
            ${k.key_url ? `<a class="tiny-btn" href="${escapeHtml(k.key_url)}" target="_blank" rel="noopener noreferrer" title="Open provider key page">Portal ↗</a>` : ""}
          </div>`;

        const codeEl = row.querySelector(".saved-key-code");
        const showBtn = row.querySelector("button[data-kshow]");
        let revealedVal = "";

        showBtn?.addEventListener("click", async () => {
          if (revealedVal) {
            revealedVal = "";
            codeEl.textContent = k.masked_key;
            showBtn.textContent = "Show";
            return;
          }
          try {
            const res = await api(`/api/keys/vault/${encodeURIComponent(k.source)}/${encodeURIComponent(k.id)}/reveal`);
            revealedVal = res.key || "";
            codeEl.textContent = revealedVal;
            showBtn.textContent = "Hide";
          } catch (err) { toast(`Could not reveal key: ${err.message}`, "error"); }
        });

        row.querySelector("button[data-kcopy]")?.addEventListener("click", async () => {
          try {
            const val = revealedVal || (await api(`/api/keys/vault/${encodeURIComponent(k.source)}/${encodeURIComponent(k.id)}/reveal`)).key;
            await navigator.clipboard.writeText(val);
            toast(`Copied ${k.name} key!`, "success");
          } catch (err) { toast(`Copy failed: ${err.message}`, "error"); }
        });

        row.querySelector("button[data-krefresh]")?.addEventListener("click", async (ev) => {
          const btn = ev.currentTarget;
          btn.disabled = true; btn.textContent = "…";
          try {
            const res = await api(`/api/keys/vault/${encodeURIComponent(k.source)}/${encodeURIComponent(k.id)}/refresh`, { method: "POST" });
            toast(`${k.name}: ${res.status}`, res.ok ? "success" : "error");
            await refreshSavedKeysVault();
          } catch (err) { toast(`Check failed: ${err.message}`, "error"); }
          finally { btn.disabled = false; btn.textContent = "🔄 Check"; }
        });

        list.appendChild(row);
      });
    } catch (_) {}
  }

  async function refreshGamingStatus() {
    try {
      const data = await api("/api/gaming/status");
      _gamingProvidersCache = data.providers || [];
      syncGamingProviderForm();

      const list = $("gamingServicesList");
      if (list) {
        list.innerHTML = "";
        const connected = _gamingProvidersCache.filter((p) => p.connected);
        const loc = data.local_libraries || {};
        const localBadges = [];
        if (loc.steam_local) localBadges.push("Steam Local");
        if ((loc.heroic_epic || []).length) localBadges.push(`Heroic Epic (${loc.heroic_epic.length})`);
        if ((loc.heroic_gog || []).length) localBadges.push(`Heroic GOG (${loc.heroic_gog.length})`);
        if ((loc.lutris || []).length) localBadges.push(`Lutris (${loc.lutris.length})`);

        if (localBadges.length) {
          const lrow = document.createElement("div");
          lrow.className = "all-app-row";
          lrow.innerHTML = `<div><strong>Auto-Detected Local Libraries</strong><div class="muted" style="font-size:11px;">${escapeHtml(localBadges.join(" · "))} · CheapShark Live Deals Active (No Key)</div></div><span class="ram-fit good">Ready</span>`;
          list.appendChild(lrow);
        }

        if (!connected.length && !localBadges.length) {
          list.innerHTML = '<div class="muted" style="padding:6px;">No gaming accounts linked yet (CheapShark live deals work automatically without a key).</div>';
        }
        connected.forEach((p) => {
          const row = document.createElement("div");
          row.className = "all-app-row";
          row.innerHTML = `<div><strong>${escapeHtml(p.name)}</strong>${p.secondary ? ` <span class="muted">(${escapeHtml(p.secondary)})</span>` : ""}<div class="muted" style="font-size:11px;">${escapeHtml(p.hint)}</div></div><div class="flex-row" style="gap:4px;"><span class="ram-fit good">Linked</span><button type="button" class="tiny-btn danger" data-gdel="${escapeHtml(p.id)}">Remove</button></div>`;
          row.querySelector("button[data-gdel]")?.addEventListener("click", async () => {
            await api(`/api/gaming/services/${encodeURIComponent(p.id)}`, { method: "DELETE" });
            toast(`Removed ${p.name}.`);
            await Promise.all([refreshGamingStatus(), refreshSavedKeysVault()]);
          });
          list.appendChild(row);
        });
      }

      const clist = $("customApisList");
      if (clist) {
        clist.innerHTML = "";
        const apis = data.custom_apis || [];
        if (!apis.length) {
          clist.innerHTML = '<div class="muted" style="padding:6px;">No custom APIs saved yet.</div>';
        }
        apis.forEach((c) => {
          const row = document.createElement("div");
          row.className = "all-app-row";
          row.innerHTML = `<div><strong>${escapeHtml(c.name)}</strong> <span class="muted">(${escapeHtml(c.auth_type)})</span><div class="muted" style="font-size:11px;">${escapeHtml(c.base_url)}</div></div><div class="flex-row" style="gap:4px;">${c.key_url ? `<a class="tiny-btn" href="${escapeHtml(c.key_url)}" target="_blank" rel="noopener noreferrer">Key ↗</a>` : ""}<button type="button" class="tiny-btn danger" data-cdel="${escapeHtml(c.id)}">Remove</button></div>`;
          row.querySelector("button[data-cdel]")?.addEventListener("click", async () => {
            await api(`/api/gaming/custom-apis/${encodeURIComponent(c.id)}`, { method: "DELETE" });
            toast(`Removed ${c.name}.`);
            await Promise.all([refreshGamingStatus(), refreshSavedKeysVault()]);
          });
          clist.appendChild(row);
        });
      }
    } catch (_) {}
  }

  const INTEGRATION_TABS = ["apps", "accounts", "lab"];

  function switchIntegrationsTab(tabKey) {
    const key = INTEGRATION_TABS.includes(tabKey) ? tabKey : "apps";
    $("integrationsTabs")?.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.itab === key);
    });
    INTEGRATION_TABS.forEach((k) => $(`itab-${k}`)?.classList.toggle("hidden", k !== key));
  }

  async function openIntegrationsModal(tabKey = "apps") {
    $("integrationsBackdrop").classList.remove("hidden");
    switchIntegrationsTab(tabKey);
    await Promise.all([refreshIntegrationsStatus(), refreshCadJobs(), refreshMailAccounts(), refreshGeminiVault(), refreshGamingStatus(), refreshSavedKeysVault()]);
  }

  function closeIntegrationsModal() {
    $("integrationsBackdrop").classList.add("hidden");
    if (state.cadPollTimer) { clearInterval(state.cadPollTimer); state.cadPollTimer = null; }
  }

  let _cachedDesktopApps = [];
  let _cachedCuratedApps = [];
  let _activeAppCategory = "All";

  function renderCuratedApps() {
    const curWrap = $("desktopCuratedContainer");
    if (!curWrap) return;
    const q = ($("appsFilterInput")?.value || "").trim().toLowerCase();
    const cat = _activeAppCategory;
    const list = _cachedCuratedApps.filter((a) => {
      if (cat === "Installed" && !a.installed) return false;
      if (cat !== "All" && cat !== "Installed" && a.category !== cat) return false;
      if (q && !`${a.label} ${a.id} ${a.category} ${a.mode} ${a.custom_path || ""}`.toLowerCase().includes(q)) return false;
      return true;
    });
    curWrap.innerHTML = "";
    if (!list.length) {
      curWrap.innerHTML = '<div class="muted" style="padding:10px;grid-column:1/-1;text-align:center;">No matching apps in this view.</div>';
      return;
    }
    list.forEach((a) => {
      const card = document.createElement("div");
      card.className = "app-card";
      const badgeText = a.installed ? (a.mode === "custom" ? "Custom ✓" : a.mode) : "Not Installed";
      const subText = a.custom_path ? a.custom_path : a.category;
      const actions = [];
      if (a.installed) {
        actions.push(`<button type="button" class="tiny-btn" data-launch="${escapeHtml(a.id)}">Launch</button>`);
      } else if (a.can_install) {
        actions.push(`<button type="button" class="tiny-btn" data-install="${escapeHtml(a.id)}" title="Install directly">Install</button>`);
      }
      actions.push(`<button type="button" class="tiny-btn" data-locate="${escapeHtml(a.id)}" title="Point to an existing binary, AppImage, Flatpak ID, or GNOME extension">${a.custom_path ? "Edit Path" : "Locate"}</button>`);

      card.innerHTML = `<div class="model-card-head"><strong class="card-title">${escapeHtml(a.label)}</strong><span class="ram-fit ${a.installed ? "good" : "heavy"}">${escapeHtml(badgeText)}</span></div><div class="app-card-foot"><span class="muted app-card-sub" title="${escapeHtml(subText)}">${escapeHtml(subText)}</span><div class="flex-row" style="gap:4px;">${actions.join("")}</div></div>`;

      card.querySelector("button[data-launch]")?.addEventListener("click", async () => {
        try {
          const r = await api("/api/integrations/apps/launch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ app: a.id }) });
          toast(r.message || `Launched ${a.label}`, "success");
        } catch (err) { toast(`Launch failed: ${err.message}`, "error"); }
      });

      card.querySelector("button[data-install]")?.addEventListener("click", async () => {
        await triggerToolInstallWithPermission({ id: a.id, label: a.label, reason: `Selected from ${a.category || "Apps"}`, command_hint: a.pkg || "" }, true);
      });

      card.querySelector("button[data-locate]")?.addEventListener("click", async () => {
        const cur = a.custom_path || "";
        const hint = a.id === "kdeconnect"
          ? "gsconnect@andyholmes.github.io or /usr/bin/kdeconnect-cli"
          : "/path/to/binary, ~/Applications/App.AppImage, or Flatpak ID";
        const next = prompt(`Point "${a.label}" to its installed binary, AppImage, Flatpak ID, or extension (leave blank to clear override):
Example: ${hint}`, cur);
        if (next === null) return;
        try {
          if (!next.trim()) {
            await api(`/api/integrations/apps/override/${encodeURIComponent(a.id)}`, { method: "DELETE" });
            toast(`Cleared custom path for ${a.label}.`);
          } else {
            await api("/api/integrations/apps/override", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ app_id: a.id, custom_path: next.trim() }) });
            toast(`Linked ${a.label} → ${next.trim()}`, "success");
          }
          await refreshIntegrationsStatus(true);
        } catch (err) { toast(`Could not save path: ${err.message}`, "error"); }
      });

      curWrap.appendChild(card);
    });
  }

  function renderAllDesktopApps(filter = "") {
    const list = $("desktopAllAppsList");
    if (!list) return;
    const q = filter.trim().toLowerCase();
    const items = q
      ? _cachedDesktopApps.filter((a) => `${a.name} ${a.id} ${a.categories} ${a.comment}`.toLowerCase().includes(q))
      : _cachedDesktopApps;
    list.innerHTML = "";
    if (!items.length) {
      list.innerHTML = '<div class="muted" style="padding:8px;">No matching installed apps.</div>';
      return;
    }
    items.slice(0, 60).forEach((a) => {
      const row = document.createElement("div");
      row.className = "all-app-row";
      row.innerHTML = `<div><strong>${escapeHtml(a.name)}</strong> <span class="muted">(${escapeHtml(a.source)})</span>${a.comment ? `<div class="muted" style="font-size:11px;">${escapeHtml(a.comment)}</div>` : ""}</div><button class="tiny-btn" data-launch="${escapeHtml(a.name)}">Launch</button>`;
      row.querySelector("button").addEventListener("click", async () => {
        try {
          const r = await api("/api/integrations/apps/launch", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ app: a.name }) });
          toast(r.message || `Launched ${a.name}`, "success");
        } catch (err) { toast(`Launch failed: ${err.message}`, "error"); }
      });
      list.appendChild(row);
    });
  }

  async function refreshGeminiVault(search = "", sync = false) {
    try {
      const data = await api(`/api/gemini-link?q=${encodeURIComponent(search)}&sync=${sync ? "true" : "false"}`);
      const items = data.items || [];
      if ($("geminiVaultCount")) $("geminiVaultCount").textContent = String(items.length);
      if ($("geminiInboxPath") && data.inbox_dir) $("geminiInboxPath").textContent = data.inbox_dir;
      const list = $("geminiVaultList");
      if (!list) return;
      list.innerHTML = "";
      if (!items.length) {
        list.innerHTML = '<div class="muted" style="padding:8px;text-align:center;">No Gemini chats imported yet.</div>';
        return;
      }
      items.forEach((it) => {
        const row = document.createElement("div");
        row.className = "all-app-row";
        row.innerHTML = `<div style="min-width:0;flex:1;"><strong>${escapeHtml(it.title)}</strong> <span class="muted">(${escapeHtml(it.source_type)} · ${escapeHtml((it.created_at || "").slice(0, 10))})</span><div class="muted" style="font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(it.preview || "")}</div></div><div class="flex-row"><button class="tiny-btn" data-continue="${escapeHtml(it.id)}" title="Open a new Gemma chat pre-loaded with this Gemini conversation">Continue →</button><button class="tiny-btn" data-del="${escapeHtml(it.id)}" title="Remove from vault">✕</button></div>`;
        row.querySelector("button[data-continue]").addEventListener("click", async () => {
          if (!state.currentModel) { toast("Select a Gemma model first.", "error"); return; }
          try {
            const res = await api(`/api/gemini-link/${encodeURIComponent(it.id)}/to-chat`, {
              method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: state.currentModel }),
            });
            closeIntegrationsModal();
            await refreshConversations($("historySearch").value);
            if (res.conversation?.id) await openConversation(res.conversation.id);
            toast(`Loaded "${it.title}" into Gemma!`, "success");
          } catch (err) { toast(`Could not open chat: ${err.message}`, "error"); }
        });
        row.querySelector("button[data-del]").addEventListener("click", async () => {
          await api(`/api/gemini-link/${encodeURIComponent(it.id)}`, { method: "DELETE" });
          toast("Removed from Gemini Vault.");
          refreshGeminiVault($("geminiVaultSearch")?.value || "");
        });
        list.appendChild(row);
      });
    } catch (err) { toast(`Gemini Vault error: ${err.message}`, "error"); }
  }

  async function refreshIntegrationsStatus(forceRefresh = false) {
    try {
      const data = await api(`/api/integrations/status${forceRefresh ? "?refresh=true" : ""}`);
      const desk = data.desktop || {};
      _cachedCuratedApps = desk.curated || [];
      _cachedDesktopApps = desk.desktop_apps || [];
      if ($("desktopAppsSummary")) {
        $("desktopAppsSummary").textContent = `${desk.installed_curated_count || 0} of ${desk.total_curated_count || _cachedCuratedApps.length} integrated tools ready · ${desk.total_desktop_count || 0} total Linux apps discovered`;
      }
      if ($("allAppsCount")) $("allAppsCount").textContent = String(_cachedDesktopApps.length);
      renderCuratedApps();
      renderAllDesktopApps($("desktopAppSearch")?.value || "");

      const g = data.google || {}, badge = $("googleStatusBadge");
      if (badge) {
        if (g.connected) {
          badge.className = "ram-fit good"; badge.textContent = "Connected ✓";
          $("googleStatusText").textContent = "Active OAuth access to Drive, Docs, Sheets, Gmail & Calendar.";
          $("disconnectGoogleBtn")?.classList.remove("hidden");
        } else if (g.has_credentials_json) {
          badge.className = "ram-fit heavy"; badge.textContent = "Ready to Sign In";
          $("googleStatusText").textContent = "credentials.json saved. Click '2. Connect Google' to authorize.";
          $("disconnectGoogleBtn")?.classList.add("hidden");
        } else {
          badge.className = "ram-fit heavy"; badge.textContent = "Not Configured";
          $("googleStatusText").textContent = "Upload Google OAuth credentials.json to connect.";
          $("disconnectGoogleBtn")?.classList.add("hidden");
        }
      }

      const cad = data.cad || {};
      if ($("cadWorkspacePath")) $("cadWorkspacePath").textContent = cad.workspace_dir || "~/Workspace/Gemma_CAD";
    } catch (err) { toast(`Integration check failed: ${err.message}`, "error"); }
  }

  async function refreshCadJobs() {
    try {
      const jobs = (await api("/api/cad/jobs")).jobs || [];
      const list = $("cadJobsList");
      if (!list) return;
      list.innerHTML = "";
      const hasRunning = jobs.some((j) => j.status === "running");
      const modalOpen = !$("integrationsBackdrop")?.classList.contains("hidden");
      if (hasRunning && modalOpen) {
        if (!state.cadPollTimer) {
          state.cadPollTimer = setInterval(() => { if (!document.hidden) refreshCadJobs(); }, 6000);
        }
      } else if (state.cadPollTimer) {
        clearInterval(state.cadPollTimer);
        state.cadPollTimer = null;
      }
      if (!jobs.length) {
        list.innerHTML = '<div class="muted" style="padding:12px;text-align:center;">No autonomous 3D design runs started yet.</div>';
        return;
      }
      jobs.forEach((j) => {
        const card = document.createElement("div"); card.className = "job-card";
        const isRun = j.status === "running";
        card.innerHTML = `
          <div class="model-card-head">
            <div><strong>${escapeHtml(j.project_name)}</strong><div class="muted">${escapeHtml(j.software.toUpperCase())} · ${escapeHtml(j.model)} · Iter ${j.current_iteration}/${j.max_iterations}</div></div>
            <div class="flex-row"><span class="ram-fit ${isRun ? "heavy" : "good"}">${escapeHtml(j.status)}</span>${isRun ? `<button class="pill-btn small danger" data-stop="${escapeHtml(j.id)}">Stop</button>` : ""}</div>
          </div>
          <div class="muted">Output: <code>${escapeHtml(j.output_dir)}</code></div>
          <div class="job-log">${escapeHtml((j.logs || []).slice(-8).join("\n"))}</div>`;
        card.querySelector("button[data-stop]")?.addEventListener("click", async () => {
          await api(`/api/cad/jobs/${j.id}/stop`, { method: "POST" });
          toast(`Stopped ${j.project_name}`); refreshCadJobs();
        });
        list.appendChild(card);
      });
    } catch (_) {}
  }

  // ---- Conversations & History ----
  async function refreshConversations(search = "") {
    try {
      const tagQ = state.activeTag && state.activeTag !== "All" ? `&tag=${encodeURIComponent(state.activeTag)}` : "";
      state.conversations = (await api(`/api/conversations?q=${encodeURIComponent(search)}${tagQ}`)).conversations || [];
      renderHistoryList();
    } catch (_) {}
  }

  function renderHistoryList() {
    const list = $("historyList"); list.innerHTML = "";
    if (!state.conversations.length) { list.innerHTML = '<div class="muted" style="padding:14px 10px;text-align:center;">No saved chats yet</div>'; return; }
    state.conversations.forEach((c) => {
      const item = document.createElement("div");
      item.className = `history-item ${c.id === state.currentConvId ? "active" : ""}`;
      item.innerHTML = `
        <div class="history-meta">
          <div class="history-title">${c.pinned ? "📌 " : ""}${escapeHtml(c.title)}</div>
          <div class="history-sub"><span>${escapeHtml(c.model)}</span><span>·</span><span>${escapeHtml(c.tag || "General")}</span><span>·</span><span>${c.message_count || 0}</span></div>
        </div>
        <div class="history-actions">
          <button class="tiny-btn" data-act="pin" title="${c.pinned ? "Unpin" : "Pin"}">${c.pinned ? "★" : "☆"}</button>
          <button class="tiny-btn" data-act="tag" title="Set Tag">#</button>
          <button class="tiny-btn" data-act="fork" title="Fork Chat">⑂</button>
          <button class="tiny-btn" data-act="rename" title="Rename">✎</button>
          <button class="tiny-btn" data-act="export" title="Export Markdown">⇩</button>
          <button class="tiny-btn danger" data-act="delete" title="Delete">✕</button>
        </div>`;
      item.addEventListener("click", (e) => {
        const btn = e.target.closest("button[data-act]");
        if (btn) { e.stopPropagation(); handleHistoryAction(btn.dataset.act, c); }
        else openConversation(c.id);
      });
      list.appendChild(item);
    });
  }

  async function handleHistoryAction(act, conv) {
    if (act === "pin") {
      await api(`/api/conversations/${conv.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pinned: !conv.pinned }) });
      refreshConversations($("historySearch").value);
    } else if (act === "tag") {
      const nextTag = prompt("Set chat tag (General, CAD, Code, Google, Workshop):", conv.tag || "General");
      if (nextTag && nextTag.trim()) {
        await api(`/api/conversations/${conv.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tag: nextTag.trim() }) });
        refreshConversations($("historySearch").value);
      }
    } else if (act === "fork") {
      const forked = (await api(`/api/conversations/${conv.id}/fork`, { method: "POST" })).conversation;
      await refreshConversations($("historySearch").value);
      openConversation(forked.id);
      toast("Forked conversation", "success");
    } else if (act === "rename") {
      const next = prompt("Rename chat:", conv.title);
      if (next && next.trim()) {
        await api(`/api/conversations/${conv.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: next.trim() }) });
        refreshConversations($("historySearch").value);
      }
    } else if (act === "export") {
      await exportConversation(conv.id, "workspace");
    } else if (act === "delete") {
      if (!confirm(`Delete "${conv.title}"?`)) return;
      await api(`/api/conversations/${conv.id}`, { method: "DELETE" });
      if (state.currentConvId === conv.id) startNewChatUI();
      refreshConversations($("historySearch").value);
    }
  }

  function startNewChatUI() {
    state.currentConvId = null; state.lastPromptTokens = 0;
    $("messagesContainer").innerHTML = ""; $("emptyState").classList.remove("hidden");
    updateContextMeter(0); renderHistoryList(); $("promptInput").focus();
  }

  async function openConversation(cid) {
    try {
      const conv = (await api(`/api/conversations/${cid}`)).conversation;
      state.currentConvId = conv.id; state.lastPromptTokens = 0;
      $("emptyState").classList.add("hidden"); $("messagesContainer").innerHTML = "";
      (conv.messages || []).forEach((m) => {
        appendMessageEl(m);
        if (m.metrics?.prompt_eval_count) state.lastPromptTokens = m.metrics.prompt_eval_count + (m.metrics.eval_count || 0);
      });
      updateContextMeter(); renderHistoryList(); scrollToBottom();
      if (conv.model && state.models.some((m) => m.name === conv.model)) {
        state.currentModel = conv.model; $("modelSelect").value = conv.model; loadModelCapabilities(conv.model);
      }
      $("sidebar").classList.remove("open");
    } catch (err) { toast(`Failed to load chat: ${err.message}`, "error"); }
  }

  // ---- Chat Rendering, Regenerate & rAF Streaming ----
  const scrollToBottom = (force = false) => {
    const vp = $("chatViewport");
    if (force || vp.scrollHeight - vp.scrollTop - vp.clientHeight < 140) vp.scrollTop = vp.scrollHeight;
  };

  async function runGeminiVerification(parentEl, { originalContent, originalModel, userPrompt = "", category = "", label = "", target = "gemini" }) {
    const isCloudReply = target === "gemma";
    const card = document.createElement("div");
    card.className = "second-opinion-card";
    const soCtrl = new AbortController();
    const headTitle = label ? `✦ Gemini Verification · ${escapeHtml(label)}` : `✦ Requesting second opinion from ${isCloudReply ? "Local Gemma" : "Cloud Gemini"}…`;
    card.innerHTML = `<div class="second-opinion-head"><span>${headTitle}</span><button type="button" class="tiny-btn so-stop-btn" style="color:var(--red,#ef4444);">Stop</button></div>`;
    card.querySelector(".so-stop-btn")?.addEventListener("click", () => soCtrl.abort());
    parentEl.appendChild(card);
    try {
      const res = await api("/api/chat/second-opinion", {
        method: "POST",
        signal: soCtrl.signal,
        body: JSON.stringify({
          conversation_id: state.currentConvId || "",
          user_prompt: userPrompt || "",
          original_content: originalContent || "",
          original_model: originalModel || state.currentModel || "",
          target,
          category: category || "",
        }),
      });
      card.innerHTML = `<div class="second-opinion-head"><span>✦ ${label ? `Gemini Verified (${escapeHtml(label)})` : "Second Opinion"} · ${escapeHtml(res.reviewer || "")}</span><button type="button" class="tiny-btn so-copy-btn">Copy</button></div><div class="md-body">${renderMarkdown(res.content || "")}</div>`;
      card.querySelector(".so-copy-btn")?.addEventListener("click", () => { navigator.clipboard.writeText(res.content || ""); toast("Copied verification"); });
      if (typeof toast === "function") toast(`Verification complete (${res.reviewer || "Gemini"})`, "success");
    } catch (e) {
      card.innerHTML = `<div class="second-opinion-head" style="color:var(--text-muted);"><span>${e.name === "AbortError" ? "Verification stopped." : "Verification unavailable: " + escapeHtml(e.message)}</span></div>`;
    }
  }

  function populateAssistantFooter(foot, modelName, metrics, rawContent, msgId = "") {
    const parts = [modelName || state.currentModel];
    if (metrics?.ttft_ms) parts.push(`${(metrics.ttft_ms / 1000).toFixed(2)}s TTFT`);
    if (metrics?.tok_per_sec) parts.push(`${metrics.tok_per_sec} tok/s`);
    if (metrics?.eval_count) parts.push(`${metrics.eval_count} tok`);
    let spark = "";
    const samples = metrics?.tok_samples;
    if (Array.isArray(samples) && samples.length >= 2) {
      const mx = Math.max(...samples, 1), mn = Math.min(...samples, 0), span = Math.max(0.5, mx - mn);
      const pts = samples.map((v, i) => `${((i / (samples.length - 1)) * 42 + 1).toFixed(1)},${(13 - ((v - mn) / span) * 11).toFixed(1)}`).join(" ");
      spark = ` <svg class="tok-spark" viewBox="0 0 44 14" width="44" height="14" aria-hidden="true"><polyline fill="none" stroke="var(--accent)" stroke-width="1.5" points="${pts}"/></svg>`;
    }
    foot.innerHTML = `<span class="msg-telemetry">${escapeHtml(parts.join(" · "))}${spark}</span>`;
    const actions = document.createElement("span");
    actions.className = "flex-row";
    const addBtn = (label, title, fn) => {
      const b = document.createElement("button");
      b.className = "tiny-btn"; b.textContent = label; b.title = title; b.addEventListener("click", fn);
      actions.appendChild(b);
    };
    addBtn("Copy", "Copy response", () => { navigator.clipboard.writeText(rawContent || ""); toast("Copied"); });
    const isCloudReply = String(modelName || state.currentModel || "").startsWith("gemini:");
    addBtn(isCloudReply ? "✦ Ask Gemma" : "✦ Verify", isCloudReply ? "Second opinion from Local Gemma" : "Verify / Second Opinion with Cloud Gemini", async () => {
      const card = document.createElement("div");
      card.className = "second-opinion-card";
      const soCtrl = new AbortController();
      card.innerHTML = `<div class="second-opinion-head"><span>✦ Requesting second opinion from ${isCloudReply ? "Local Gemma" : "Cloud Gemini"}…</span><button type="button" class="tiny-btn so-stop-btn" style="color:var(--red,#ef4444);">Stop</button></div>`;
      card.querySelector(".so-stop-btn")?.addEventListener("click", () => soCtrl.abort());
      foot.parentElement.appendChild(card);
      try {
        const res = await api("/api/chat/second-opinion", {
          method: "POST",
          signal: soCtrl.signal,
          body: JSON.stringify({
            conversation_id: state.currentConvId || "",
            original_content: rawContent || "",
            original_model: modelName || state.currentModel || "",
            target: isCloudReply ? "gemma" : "gemini",
          }),
        });
        card.innerHTML = `<div class="second-opinion-head"><span>✦ Second Opinion · ${escapeHtml(res.reviewer || "")}</span><button type="button" class="tiny-btn so-copy-btn">Copy</button></div><div class="md-body">${renderMarkdown(res.content || "")}</div>`;
        card.querySelector(".so-copy-btn")?.addEventListener("click", () => { navigator.clipboard.writeText(res.content || ""); toast("Copied second opinion"); });
      } catch (e) {
        card.innerHTML = `<div class="second-opinion-head" style="color:var(--text-muted);"><span>${e.name === "AbortError" ? "Second opinion stopped." : "Second opinion unavailable: " + escapeHtml(e.message)}</span></div>`;
      }
    });
    addBtn("🔊", "Read aloud", () => speakText(rawContent || ""));
    addBtn("↻", "Regenerate last reply", () => sendMessage("", true));
    if (state.currentConvId) {
      addBtn("⑂", "Fork chat from here", async () => {
        const q = msgId ? `?up_to=${encodeURIComponent(msgId)}` : "";
        const forked = (await api(`/api/conversations/${state.currentConvId}/fork${q}`, { method: "POST" })).conversation;
        await refreshConversations($("historySearch").value);
        openConversation(forked.id);
        toast("Forked chat from this reply", "success");
      });
    }
    foot.appendChild(actions);
  }

  function buildToolCardEl(tc) {
    const det = document.createElement("details");
    det.className = "tool-card";
    det.innerHTML = `<summary>Tool: ${escapeHtml(tc.name)}</summary><div class="tool-detail"><strong>Args:</strong>\n${escapeHtml(JSON.stringify(tc.arguments || {}, null, 2))}\n\n<strong>Result:</strong>\n${escapeHtml(tc.result || "Running…")}</div>`;
    return det;
  }

  function appendMessageEl(msg) {
    const row = document.createElement("div"); row.className = `msg-row ${msg.role}`;
    const bubble = document.createElement("div"); bubble.className = "msg-bubble";

    if (msg.images?.length) {
      const imgWrap = document.createElement("div"); imgWrap.className = "msg-images";
      msg.images.forEach((b64) => { const img = document.createElement("img"); img.src = b64.startsWith("data:") ? b64 : `data:image/png;base64,${b64}`; imgWrap.appendChild(img); });
      bubble.appendChild(imgWrap);
    }

    if (msg.role === "assistant") {
      if (msg.thinking) {
        const det = document.createElement("details"); det.className = "thinking-box";
        det.innerHTML = `<summary>Thinking trace</summary><div class="thinking-content">${escapeHtml(msg.thinking)}</div>`;
        bubble.appendChild(det);
      }
      if (msg.tool_calls?.length) {
        const tw = document.createElement("div"); tw.className = "tool-calls-wrap";
        msg.tool_calls.forEach((tc) => tw.appendChild(buildToolCardEl(tc)));
        bubble.appendChild(tw);
      }
      const body = document.createElement("div"); body.className = "md-body"; body.innerHTML = renderMarkdown(msg.content);
      bubble.appendChild(body);
    } else {
      const body = document.createElement("div"); body.style.whiteSpace = "pre-wrap"; body.textContent = msg.content;
      bubble.appendChild(body);
    }

    row.appendChild(bubble);
    if (msg.role === "user" && msg.id && state.currentConvId) {
      const uact = document.createElement("div"); uact.className = "msg-user-actions";
      const eb = document.createElement("button"); eb.className = "tiny-btn"; eb.textContent = "✎ Edit"; eb.title = "Edit & re-run from this message";
      eb.addEventListener("click", async () => {
        if (state.isStreaming) return;
        await api(`/api/conversations/${state.currentConvId}/truncate/${msg.id}`, { method: "POST" });
        await openConversation(state.currentConvId);
        $("promptInput").value = msg.content || "";
        autoResizeTextarea(); $("promptInput").focus();
        toast("Editing message — press Enter to re-run");
      });
      uact.appendChild(eb); row.appendChild(uact);
    }
    if (msg.role === "assistant") {
      const foot = document.createElement("div"); foot.className = "msg-footer";
      populateAssistantFooter(foot, msg.model, msg.metrics, msg.content, msg.id || "");
      row.appendChild(foot);
    }
    $("messagesContainer").appendChild(row);
    return row;
  }

  function _setGeneratingUI(active) {
    document.body.classList.toggle("streaming", active);
    const sendB = $("sendBtn");
    const stopB = $("stopBtn");
    if (sendB) {
      sendB.classList.toggle("streaming", active);
      sendB.classList.toggle("hidden", active);
    }
    if (stopB) {
      stopB.classList.toggle("hidden", !active);
      stopB.disabled = false;
    }
  }

  function stopActiveGeneration() {
    if (!state.isStreaming && !state.abortController) return;
    try { state.abortController?.abort(); } catch {}
    const cid = state.currentConvId || "";
    try {
      fetch("/api/chat/stop", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ conversation_id: cid }),
      }).catch(() => {});
    } catch {}
    const stopB = $("stopBtn");
    if (stopB) stopB.disabled = true;
    if (typeof toast === "function") toast("Stopping current prompt…", "info");
  }

  async function sendMessage(overrideText = null, regenerate = false) {
    if (state.isStreaming) { stopActiveGeneration(); return; }
    if (!state.currentModel) { toast("Install or select a Gemma model first.", "error"); return; }

    const input = $("promptInput");
    const text = (overrideText !== null ? overrideText : input.value).trim();
    if (!regenerate && !text && !state.pendingImages.length && !state.pendingFiles.length) return;
    if (regenerate && !state.currentConvId) return;

    if (!state.currentConvId) {
      const created = await api("/api/conversations", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model: state.currentModel, title: "New Chat" }),
      });
      state.currentConvId = created.conversation.id;
    }

    $("emptyState").classList.add("hidden");
    let imagesToSend = [], finalPrompt = text;
    if (regenerate) {
      const rows = $("messagesContainer").querySelectorAll(".msg-row.assistant");
      if (rows.length) rows[rows.length - 1].remove();
    } else {
      imagesToSend = [...state.pendingImages]; state.pendingImages = [];
      const filesToSend = [...state.pendingFiles]; state.pendingFiles = [];
      renderAttachments();
      input.value = ""; autoResizeTextarea();
      const filePrefix = filesToSend.map((f) => `[Attached file: ${f.name}]\n\`\`\`\n${f.content}\n\`\`\``).join("\n\n");
      finalPrompt = [filePrefix, text].filter(Boolean).join("\n\n");
      appendMessageEl({ role: "user", content: finalPrompt, images: imagesToSend });
      scrollToBottom();
    }

    const row = document.createElement("div"); row.className = "msg-row assistant";
    const bubble = document.createElement("div"); bubble.className = "msg-bubble";
    const thinkingWrap = document.createElement("details");
    thinkingWrap.className = "thinking-box hidden"; thinkingWrap.open = true;
    thinkingWrap.innerHTML = `<summary>Thinking…</summary><div class="thinking-content"></div>`;
    const toolsWrap = document.createElement("div"); toolsWrap.className = "tool-calls-wrap hidden";
    const mdBody = document.createElement("div"); mdBody.className = "md-body";
    mdBody.innerHTML = '<span class="muted">Gemma is responding…</span>';
    const foot = document.createElement("div"); foot.className = "msg-footer";

    bubble.append(thinkingWrap, toolsWrap, mdBody);
    row.append(bubble, foot);
    $("messagesContainer").appendChild(row);
    scrollToBottom();

    state.isStreaming = true; state.abortController = new AbortController();
    _setGeneratingUI(true);

    let accContent = "", accThinking = "", renderTimer = null, sparkT = performance.now(), sparkChars = 0;
    const tokSamples = [];
    const toolCards = [];
    const flushRender = () => {
      if (renderTimer) { clearTimeout(renderTimer); renderTimer = null; }
      if (accThinking) { thinkingWrap.classList.remove("hidden"); thinkingWrap.querySelector(".thinking-content").textContent = accThinking; }
      if (accContent) mdBody.innerHTML = renderMarkdown(accContent);
      scrollToBottom();
    };
    const scheduleRender = () => { if (!renderTimer) renderTimer = setTimeout(flushRender, 100); };

    try {
      const resp = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.abortController.signal,
        body: JSON.stringify({
          conversation_id: state.currentConvId,
          model: state.currentModel,
          content: typeof finalPrompt !== "undefined" ? finalPrompt : text,
          images: imagesToSend,
          thinking_override: state.capabilities?.thinking ? $("quickThinkingSelect").value : null,
          web_access_override: state.capabilities?.tools ? Boolean(state.modelSettings?.web_access_enabled ?? true) : null,
          agent_mode_override: state.capabilities?.agentic_capable ? (state.modelSettings?.agent_mode || "quick") : "quick",
          auto_escalate_override: state.smartPrefs?.auto_escalate_mode || null,
          regenerate,
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

      const reader = resp.body.getReader(), decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n"); buffer = events.pop() || "";

        for (const ev of events) {
          const line = ev.trim();
          if (!line.startsWith("data:")) continue;
          let p; try { p = JSON.parse(line.slice(5).trim()); } catch (_) { continue; }

          if (p.type === "auto_escalated") {
            const esc = document.createElement("div");
            esc.className = "escalation-banner";
            const niceTo = (p.to_model || "Gemini").replace("gemini:", "");
            esc.innerHTML = `<span>✦</span><span><strong>Auto-escalated to ${escapeHtml(niceTo)}</strong> · ${escapeHtml(p.reason || "Heavy workload")}</span>`;
            mdBody.parentElement.insertBefore(esc, mdBody);
            state._lastTurnModel = p.to_model;
          } else if (p.type === "tool_suggestion" && Array.isArray(p.tools) && p.tools.length) {
            const box = document.createElement("div");
            box.className = "tool-permission-card";
            box.innerHTML = `<div class="tool-permission-head"><span>🧩</span><span>Optional tool${p.tools.length > 1 ? "s" : ""} recommended for this prompt (requires your permission)</span></div>`;
            p.tools.forEach(t => {
              const row = document.createElement("div");
              row.className = "tool-permission-row";
              row.innerHTML = `
                <div class="tool-permission-info">
                  <strong>${escapeHtml(t.label)} <small>(${escapeHtml(t.size_hint || "size varies")})</small></strong>
                  <small>${escapeHtml(t.reason || "")}</small>
                  ${t.command_hint ? `<span class="tool-permission-cmd">${escapeHtml(t.command_hint)}</span>` : ""}
                </div>
                <div class="tool-permission-actions">
                  <button type="button" class="btn-approve">Install…</button>
                  <button type="button" class="btn-skip">Skip</button>
                </div>`;
              row.querySelector(".btn-approve").addEventListener("click", async () => {
                const ok = await triggerToolInstallWithPermission(t, false);
                if (ok) row.querySelector(".btn-approve").textContent = "Installing…";
              });
              row.querySelector(".btn-skip").addEventListener("click", () => {
                row.remove();
                if (!box.querySelector(".tool-permission-row")) box.remove();
              });
              box.appendChild(row);
            });
            mdBody.parentElement.insertBefore(box, mdBody);
          } else if (p.type === "memory_saved") {
            const mp = document.createElement("div");
            mp.className = "memory-saved-pill";
            mp.innerHTML = `<span>🧠</span><span>Saved to Memory: ${escapeHtml(p.memory?.content || "")}</span>`;
            mdBody.parentElement.insertBefore(mp, mdBody);
            if (typeof refreshSmartPrefs === "function") refreshSmartPrefs();
          } else if (p.type === "agent_step") { foot.innerHTML = `<span class="agent-step-badge">🤖 Deep Agent · Step ${p.step} / ${p.max_steps}</span>`; }
          else if (p.type === "thinking") { accThinking += p.delta; scheduleRender(); }
          else if (p.type === "tool_call") {
            toolsWrap.classList.remove("hidden");
            const card = buildToolCardEl({ name: p.name, arguments: p.arguments, result: "Running…" });
            toolsWrap.appendChild(card); toolCards.push({ name: p.name, el: card, args: p.arguments }); scrollToBottom();
          } else if (p.type === "tool_result") {
            const match = [...toolCards].reverse().find((t) => t.name === p.name);
            if (match) match.el.querySelector(".tool-detail").innerHTML = `<strong>Args:</strong>\n${escapeHtml(JSON.stringify(match.args || {}, null, 2))}\n\n<strong>Result:</strong>\n${escapeHtml(p.result)}`;
            scrollToBottom();
          } else if (p.type === "content") {
            if (!accContent && accThinking) { thinkingWrap.querySelector("summary").textContent = "Thinking trace"; thinkingWrap.open = false; }
            accContent += p.delta; sparkChars += (p.delta || "").length;
            const now = performance.now();
            if (now - sparkT >= 350 && tokSamples.length < 18) { tokSamples.push(Number(((sparkChars / 4) / ((now - sparkT) / 1000)).toFixed(1))); sparkT = now; sparkChars = 0; }
            scheduleRender();
          } else if (p.type === "done") {
            flushRender();
            const m = { ...(p.metrics || {}), tok_samples: tokSamples };
            if (m.prompt_eval_count) { state.lastPromptTokens = m.prompt_eval_count + (m.eval_count || 0); updateContextMeter(); }
            const usedModel = p.message?.model || state._lastTurnModel || state.currentModel;
            state._lastTurnModel = null;
            populateAssistantFooter(foot, usedModel, m, accContent, p.message?.id || "");
            if ($("ttsAutoRead").checked && accContent) speakText(accContent);
          } else if (p.type === "verify_suggestion" && p.suggestion?.recommended) {
            const s = p.suggestion;
            const bar = document.createElement("div");
            bar.className = "smart-verify-bar";
            bar.innerHTML = `
              <div class="smart-verify-text">
                <strong>✦ Smart Verify · ${escapeHtml(s.label || "High-Intensity Output")}</strong>
                <span>${escapeHtml(s.reason || "Would you like Gemini to double-check and verify this local response?")}</span><span class="smart-verify-privacy">Privacy note: sends this prompt &amp; reply to Google&rsquo;s Gemini API — avoid verifying private credentials.</span>
              </div>
              <div class="smart-verify-actions">
                <button type="button" class="sv-go-btn">Verify with Gemini</button>
                <button type="button" class="sv-dismiss-btn">Dismiss</button>
              </div>`;
            bar.querySelector(".sv-go-btn").addEventListener("click", async () => {
              bar.remove();
              await runGeminiVerification(foot.parentElement, {
                originalContent: s.original_content || accContent,
                originalModel: s.original_model || state.currentModel,
                userPrompt: s.user_prompt || "",
                category: s.category || "",
                label: s.label || "",
                target: "gemini",
              });
            });
            bar.querySelector(".sv-dismiss-btn").addEventListener("click", () => bar.remove());
            foot.parentElement.appendChild(bar);
          } else if (p.type === "stopped") {
            foot.textContent = "Generation stopped";
          } else if (p.type === "error") {
            mdBody.innerHTML = `<p style="color:var(--red);">Error: ${escapeHtml(p.error)}</p>`;
          }
        }
      }
    } catch (err) {
      if (err.name === "AbortError") foot.textContent = "Generation stopped";
      else mdBody.innerHTML = `<p style="color:var(--red);">Error: ${escapeHtml(err.message)}</p>`;
    } finally {
      state.isStreaming = false; state.abortController = null;
      _setGeneratingUI(false);
      refreshConversations($("historySearch").value);
    }
  }

  // ---- Vision Attachments ----
  function renderAttachments() {
    const strip = $("attachmentStrip"); strip.innerHTML = "";
    if (!state.pendingImages.length && !state.pendingFiles.length) { strip.classList.add("hidden"); return; }
    strip.classList.remove("hidden");
    state.pendingImages.forEach((b64, idx) => {
      const div = document.createElement("div"); div.className = "att-thumb";
      div.innerHTML = `<img src="data:image/png;base64,${b64}" /><button class="att-remove" title="Remove">&times;</button>`;
      div.querySelector(".att-remove").addEventListener("click", () => { state.pendingImages.splice(idx, 1); renderAttachments(); });
      strip.appendChild(div);
    });
    state.pendingFiles.forEach((f, idx) => {
      const chip = document.createElement("div"); chip.className = "att-file-chip";
      const _icon = f.icon || "📄";
      const _badge = f.badge ? ` <small style="opacity:0.75">(${escapeHtml(f.badge)})</small>` : "";
      chip.innerHTML = `<span>${_icon} ${escapeHtml(f.name)}${_badge}</span><button title="Remove">&times;</button>`;
      chip.querySelector("button").addEventListener("click", () => { state.pendingFiles.splice(idx, 1); renderAttachments(); });
      strip.appendChild(chip);
    });
  }

  function _pickFileIconAndBadge(name, meta) {
    const ext = (name.split(".").pop() || "").toLowerCase();
    if (["stl", "obj", "3mf", "step", "stp", "ply", "gcode", "scad", "dxf"].includes(ext)) {
      const tris = meta && meta.triangles ? `${meta.triangles.toLocaleString()} tris` : ext.toUpperCase();
      return { icon: "🧊", badge: tris };
    }
    if (["pdf", "docx", "doc", "odt", "pptx", "rtf"].includes(ext)) return { icon: "📄", badge: ext.toUpperCase() };
    if (["csv", "tsv", "json", "jsonl", "xlsx", "xml", "yaml", "yml", "toml", "sql", "ipynb"].includes(ext)) return { icon: "📊", badge: ext.toUpperCase() };
    if (["py", "js", "ts", "jsx", "tsx", "html", "css", "c", "cpp", "h", "rs", "go", "java", "kt", "sh", "bat", "ps1"].includes(ext)) return { icon: "💻", badge: ext.toUpperCase() };
    if (["zip", "tar", "gz", "tgz", "bz2", "xz"].includes(ext)) return { icon: "📦", badge: "ARCHIVE" };
    return { icon: "📎", badge: ext ? ext.toUpperCase() : "FILE" };
  }

  function handleAttachFiles(files) {
    Array.from(files).forEach(async (file) => {
      if (file.type && file.type.startsWith("image/")) {
        if (!state.capabilities?.vision && !(state.smartPrefs?.auto_escalate_mode && state.smartPrefs.auto_escalate_mode !== "off" && state.smartPrefs.has_gemini_key)) { toast(`${state.currentModel} does not support Vision (enable Auto-Escalate to route images to Gemini).`, "error"); return; }
        const r = new FileReader();
        r.onload = () => { const s = String(r.result || ""); state.pendingImages.push(s.includes(",") ? s.split(",")[1] : s); renderAttachments(); };
        r.readAsDataURL(file);
        return;
      }
      // Route all non-image files through the universal backend parser (handles binary/ASCII .stl, Office, PDF, archives, code, data, & fallback inspection)
      try {
        const fd = new FormData();
        fd.append("file", file, file.name);
        const res = await fetch("/api/files/parse", { method: "POST", body: fd });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const parsed = await res.json();
        const { icon, badge } = _pickFileIconAndBadge(parsed.name || file.name, parsed.meta);
        state.pendingFiles.push({
          name: parsed.name || file.name,
          content: String(parsed.content || ""),
          meta: parsed.meta || {},
          icon,
          badge,
        });
        renderAttachments();
        if (parsed.meta && parsed.meta.kind === "stl" && parsed.meta.bbox_mm) {
          const b = parsed.meta.bbox_mm;
          toast(`STL parsed (${parsed.meta.format.toUpperCase()}): ${b.x}×${b.y}×${b.z} mm · ${parsed.meta.triangles.toLocaleString()} tris`, "success");
        } else if (parsed.meta && parsed.meta.truncated) {
          toast(`${file.name} parsed (preview truncated to fit context window)`);
        }
      } catch (_err) {
        // Fallback to direct client-side read for plain text files if backend parser is unreachable
        if (file.size > 200_000) { toast(`${file.name} is >200KB — truncating to first 200KB for speed`); }
        const r = new FileReader();
        r.onload = () => {
          const { icon, badge } = _pickFileIconAndBadge(file.name, null);
          state.pendingFiles.push({ name: file.name, content: String(r.result || "").slice(0, 60000), icon, badge });
          renderAttachments();
        };
        r.readAsText(file);
      }
    });
  }

  // ---- Native Live Google Speech Recognition (Chrome Web Speech API -> seamless WAV Google Speech fallback) ----
  function encodeWav16k(chunks, inRate) {
    const total = chunks.reduce((n, c) => n + c.length, 0);
    const merged = new Float32Array(total);
    let off = 0; chunks.forEach((c) => { merged.set(c, off); off += c.length; });
    const ratio = inRate / 16000, len = Math.max(1, Math.round(merged.length / ratio));
    const pcm = new Int16Array(len);
    for (let i = 0; i < len; i++) {
      const s = Math.max(-1, Math.min(1, merged[Math.min(merged.length - 1, Math.floor(i * ratio))]));
      pcm[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    const buf = new ArrayBuffer(44 + pcm.length * 2), v = new DataView(buf);
    const w = (o, str) => { for (let i = 0; i < str.length; i++) v.setUint8(o + i, str.charCodeAt(i)); };
    w(0, "RIFF"); v.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, 16000, true); v.setUint32(28, 32000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
    w(36, "data"); v.setUint32(40, pcm.length * 2, true);
    for (let i = 0; i < pcm.length; i++) v.setInt16(44 + i * 2, pcm[i], true);
    return new Blob([buf], { type: "audio/wav" });
  }

  function drawWaveform() {
    if (!state.isRecording || !state.analyser) return;
    const c = $("voiceWaveform"), ctx = c.getContext("2d"), data = new Uint8Array(state.analyser.fftSize);
    state.analyser.getByteTimeDomainData(data);
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#818cf8";
    ctx.lineWidth = 2; ctx.beginPath();
    const step = c.width / data.length;
    for (let i = 0; i < data.length; i++) {
      const y = ((data[i] / 128.0) * c.height) / 2;
      i ? ctx.lineTo(i * step, y) : ctx.moveTo(0, y);
    }
    ctx.stroke();
    state.waveAnimId = requestAnimationFrame(drawWaveform);
  }

  function finishVoiceUI() {
    state.isRecording = false;
    state.voiceMode = "none";
    $("voiceBtn").classList.remove("recording");
    $("advisorVoiceBtn")?.classList.remove("recording");
    $("voiceBar").classList.add("hidden");
    $("voiceInterimText").textContent = "";
    $("voiceWaveform").classList.remove("hidden");
  }

  async function startWavGoogleFallback() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const src = ctx.createMediaStreamSource(stream), analyser = ctx.createAnalyser(), proc = ctx.createScriptProcessor(4096, 1, 1);
      analyser.fftSize = 256;
      Object.assign(state, { pcmChunks: [], sampleRate: ctx.sampleRate, mediaStream: stream, audioCtx: ctx, analyser, scriptNode: proc, isRecording: true, voiceMode: "wav" });
      proc.onaudioprocess = (e) => { if (state.isRecording) state.pcmChunks.push(new Float32Array(e.inputBuffer.getChannelData(0))); };
      src.connect(analyser); analyser.connect(proc); proc.connect(ctx.destination);
      $("voiceBtn").classList.add("recording");
      $("voiceBar").classList.remove("hidden");
      $("voiceWaveform").classList.remove("hidden");
      $("voiceStatusLabel").textContent = "Listening (Google Speech)…";
      $("stopVoiceBtn").textContent = "Stop & Transcribe";
      drawWaveform();
    } catch (_err) {
      // Seamless Fedora PipeWire/PulseAudio/ALSA native mic fallback (never blocked by WebKitGTK permissions)
      try {
        const res = await api("/api/voice/native/start", { method: "POST" });
        if (!res.ok) {
          finishVoiceUI();
          toast(`Microphone error: ${res.error || "Unable to open microphone"}`, "error");
          return;
        }
        state.isRecording = true;
        state.voiceMode = "native";
        $(state.voiceTargetId === "advisorInput" ? "advisorVoiceBtn" : "voiceBtn")?.classList.add("recording");
        $("voiceBar").classList.remove("hidden");
        $("voiceWaveform").classList.add("hidden");
        $("voiceStatusLabel").textContent = `Listening (${res.tool || "Linux Mic"})…`;
        $("stopVoiceBtn").textContent = "Stop & Transcribe";
      } catch (nErr) {
        finishVoiceUI();
        toast(`Microphone error: ${nErr.message}`, "error");
      }
    }
  }

  function startGoogleVoice(targetInputId = "promptInput", onComplete = null) {
    state.voiceTargetId = targetInputId;
    state.voiceOnComplete = onComplete;
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) { startWavGoogleFallback(); return; }

    try {
      const rec = new SpeechRec();
      rec.lang = localStorage.getItem("gemma_voice_lang") || "en-US";
      rec.continuous = true;
      rec.interimResults = true;

      const inp = $(state.voiceTargetId || "promptInput");
      state.voiceBaseText = inp.value.trim();
      state.voiceFinalText = "";
      state.speechRec = rec;
      state.isRecording = true;
      state.voiceMode = "webspeech";

      $(state.voiceTargetId === "advisorInput" ? "advisorVoiceBtn" : "voiceBtn").classList.add("recording");
      $("voiceBar").classList.remove("hidden");
      $("voiceWaveform").classList.add("hidden");
      $("voiceStatusLabel").textContent = "Live Google Voice — speak now…";
      $("voiceInterimText").textContent = "";
      $("stopVoiceBtn").textContent = "Done";

      rec.onresult = (ev) => {
        let finalSeg = "", interimSeg = "";
        for (let i = 0; i < ev.results.length; i++) {
          const r = ev.results[i];
          if (r.isFinal) finalSeg += r[0].transcript;
          else interimSeg += r[0].transcript;
        }
        state.voiceFinalText = finalSeg.trim();
        const combined = [state.voiceBaseText, state.voiceFinalText, interimSeg.trim()].filter(Boolean).join(" ");
        inp.value = combined;
        autoResizeTextarea();
        $("voiceInterimText").textContent = interimSeg.trim() ? `“${interimSeg.trim()}”` : "";
      };

      rec.onerror = (ev) => {
        if (ev.error === "aborted") return;
        // Seamlessly fall back to backend Google Speech WAV if Chrome Web Speech service is unavailable
        if (["network", "service-not-allowed", "language-not-supported"].includes(ev.error)) {
          try { rec.abort(); } catch (_) {}
          state.speechRec = null;
          startWavGoogleFallback();
          return;
        }
        finishVoiceUI();
        toast(`Google Voice: ${ev.error}`, "error");
      };

      rec.onend = () => {
        if (state.voiceMode !== "webspeech") return;
        const finalAll = [state.voiceBaseText, state.voiceFinalText].filter(Boolean).join(" ").trim();
        if (finalAll) { inp.value = finalAll; if (state.voiceTargetId === "promptInput") autoResizeTextarea(); inp.focus(); }
        const cb = state.voiceOnComplete;
        const hadText = Boolean(state.voiceFinalText);
        const isMain = state.voiceTargetId === "promptInput";
        finishVoiceUI();
        state.speechRec = null;
        state.voiceOnComplete = null;
        if (cb && hadText) cb();
        else if (isMain && $("voiceAutoSend").checked && hadText) sendMessage();
      };

      rec.start();
    } catch (_) {
      startWavGoogleFallback();
    }
  }

  async function stopGoogleVoice() {
    if (!state.isRecording) return;
    if (state.voiceMode === "webspeech") {
      try { state.speechRec?.stop(); } catch (_) { finishVoiceUI(); }
      return;
    }
    if (state.voiceMode === "native") {
      state.isRecording = false;
      $("voiceBtn").classList.remove("recording");
      $("advisorVoiceBtn")?.classList.remove("recording");
      $("voiceStatusLabel").textContent = "Transcribing via Google Speech…";
      try {
        const res = await api(`/api/voice/native/stop?lang=${encodeURIComponent(localStorage.getItem("gemma_voice_lang") || "en-US")}`, { method: "POST" });
        finishVoiceUI();
        if (res.error) { toast(res.error, "error"); return; }
        if (res.text) {
          const inp = $(state.voiceTargetId || "promptInput");
          inp.value = inp.value ? `${inp.value.trim()} ${res.text}` : res.text;
          if (state.voiceTargetId === "promptInput") autoResizeTextarea();
          inp.focus();
          const cb = state.voiceOnComplete;
          state.voiceOnComplete = null;
          if (cb) cb();
          else if (state.voiceTargetId === "promptInput" && $("voiceAutoSend").checked) sendMessage();
        }
      } catch (err) { finishVoiceUI(); toast(`Google Voice failed: ${err.message}`, "error"); }
      return;
    }
    state.isRecording = false;
    cancelAnimationFrame(state.waveAnimId);
    $("voiceBtn").classList.remove("recording");
    $("voiceStatusLabel").textContent = "Transcribing via Google Speech…";
    try { state.scriptNode?.disconnect(); state.analyser?.disconnect(); state.mediaStream?.getTracks().forEach((t) => t.stop()); await state.audioCtx?.close(); } catch (_) {}
    const form = new FormData(); form.append("audio", encodeWav16k(state.pcmChunks, state.sampleRate), "dictation.wav");
    try {
      const res = await api(`/api/voice/transcribe?lang=${encodeURIComponent(localStorage.getItem("gemma_voice_lang") || "en-US")}`, { method: "POST", body: form });
      finishVoiceUI();
      if (res.error) { toast(res.error, "error"); return; }
      if (res.text) {
        const inp = $(state.voiceTargetId || "promptInput");
        inp.value = inp.value ? `${inp.value.trim()} ${res.text}` : res.text;
        if (state.voiceTargetId === "promptInput") autoResizeTextarea();
        inp.focus();
        const cb = state.voiceOnComplete;
        state.voiceOnComplete = null;
        if (cb) cb();
        else if (state.voiceTargetId === "promptInput" && $("voiceAutoSend").checked) sendMessage();
      }
    } catch (err) { finishVoiceUI(); toast(`Google Voice failed: ${err.message}`, "error"); }
  }

  // ---- Gemma Model Manager ----
  async function openModelsModal() {
    $("modelsBackdrop").classList.remove("hidden");
    await Promise.all([refreshModels(true, false), loadCatalog()]);
    renderInstalledModelsList();
    const cmBase = $("cmBase");
    if (cmBase) {
      cmBase.innerHTML = state.models.map((m) => `<option value="${escapeHtml(m.name)}">${escapeHtml(m.name)}</option>`).join("");
    }
  }

  async function loadCatalog() {
    try { state.catalog = (await api("/api/models/catalog")).catalog || []; renderCatalogGrid(); }
    catch (err) { toast(`Catalog error: ${err.message}`, "error"); }
  }

  function renderCatalogGrid() {
    const grid = $("catalogGrid"); grid.innerHTML = "";
    state.catalog.forEach((m) => {
      const card = document.createElement("div"); card.className = "model-card";
      const fits16 = m.size_gb <= 9.5;
      card.innerHTML = `
        <div class="model-card-head">
          <div><div class="model-card-title">${escapeHtml(m.name)}</div><div class="model-card-tag">${escapeHtml(m.tag)} · ${escapeHtml(m.size)} · ${escapeHtml(m.context)}</div></div>
          <span class="ram-fit ${fits16 ? "good" : "heavy"}">${fits16 ? "Fits 16 GB" : "24 GB+ RAM"}</span>
        </div>
        <div class="capability-bar">${(m.capabilities || []).map((c) => `<span class="cap-badge ${escapeHtml(c)}">${escapeHtml(c)}</span>`).join("")}</div>
        <div class="model-card-desc">${escapeHtml(m.description)}</div>
        <div class="model-card-foot"><span class="muted">${escapeHtml(m.family)}</span><button class="pill-btn small" data-pull="${escapeHtml(m.tag)}" ${m.installed ? "disabled" : ""}>${m.installed ? "Installed ✓" : "Install"}</button></div>`;
      if (!m.installed) card.querySelector("button[data-pull]")?.addEventListener("click", () => pullGemmaModel(m.tag));
      grid.appendChild(card);
    });
  }

  function renderInstalledModelsList() {
    $("installedCount").textContent = String(state.models.length);
    const list = $("installedList"); list.innerHTML = "";
    if (!state.models.length) { list.innerHTML = '<div class="muted" style="padding:18px;text-align:center;">No Gemma models installed yet.</div>'; return; }
    state.models.forEach((m) => {
      const row = document.createElement("div"); row.className = "installed-row";
      row.innerHTML = `
        <div><div style="font-weight:700;">${m.loaded ? "● " : ""}${escapeHtml(m.name)}</div><div class="muted">${formatBytes(m.size)} · ${escapeHtml(m.parameter_size || "")} ${escapeHtml(m.quantization_level || "")} ${m.loaded ? "· Loaded in RAM" : ""}</div></div>
        <div class="flex-row">${m.loaded ? `<button class="pill-btn small" data-unload>Unload</button>` : ""}<button class="pill-btn small" data-use>Use</button><button class="pill-btn small danger" data-del>Delete</button></div>`;
      row.querySelector("[data-use]").addEventListener("click", () => {
        state.currentModel = m.name; $("modelSelect").value = m.name; localStorage.setItem("gemma_last_model", m.name);
        loadModelCapabilities(m.name, false); $("modelsBackdrop").classList.add("hidden");
      });
      row.querySelector("[data-unload]")?.addEventListener("click", async () => {
        await api(`/api/models/${encodeURIComponent(m.name)}/unload`, { method: "POST" });
        toast(`Unloaded ${m.name}`, "success"); await refreshModels(true, false); refreshSavedKeysVault(); renderInstalledModelsList();
      });
      row.querySelector("[data-del]").addEventListener("click", async () => {
        if (!confirm(`Delete ${m.name} from Ollama?`)) return;
        await api(`/api/models/${encodeURIComponent(m.name)}`, { method: "DELETE" });
        toast(`Deleted ${m.name}`, "success"); await refreshModels(false, true); await loadCatalog(); renderInstalledModelsList();
      });
      list.appendChild(row);
    });
  }

  async function pullGemmaModel(tag) {
    const cleanTag = tag.trim(); if (!cleanTag) return;
    // v10.5.2 (3-1): Intercept model install when Ollama is missing/stopped
    try {
      const diag = await fetch("/api/setup/diagnostics").then((r) => r.json()).catch(() => null);
      if (diag && diag.ollama && !diag.ollama.running) {
        if (typeof toast === "function") {
          toast(diag.ollama.installed
            ? "Ollama is stopped — opening Setup Wizard Step 2 to start it."
            : "Ollama is not installed yet — opening Setup Wizard Step 2.", "error");
        }
        if (window.openGemmaSetupWizard) window.openGemmaSetupWizard(1);
        return;
      }
    } catch (_) {}
    $("pullProgressWrap").classList.remove("hidden"); $("pullModelName").textContent = `Installing ${cleanTag}`;
    $("pullStatusText").textContent = "Connecting to Ollama…"; $("pullProgressFill").style.width = "0%";
    try {
      const resp = await fetch("/api/models/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: cleanTag }) });
      if (!resp.ok) { const j = await resp.json().catch(() => ({})); throw new Error(j.detail || `HTTP ${resp.status}`); }
      const reader = resp.body.getReader(), decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { done, value } = await reader.read(); if (done) break;
        buf += decoder.decode(value, { stream: true });
        const events = buf.split("\n\n"); buf = events.pop() || "";
        for (const ev of events) {
          if (!ev.trim().startsWith("data:")) continue;
          const d = JSON.parse(ev.trim().slice(5).trim());
          if (d.error) throw new Error(d.error);
          if (d.total && d.completed) {
            const pct = Math.min(100, Math.round((d.completed / d.total) * 100));
            $("pullProgressFill").style.width = `${pct}%`;
            $("pullStatusText").textContent = `${d.status || "downloading"} · ${pct}% (${formatBytes(d.completed)} / ${formatBytes(d.total)})`;
          } else if (d.status) $("pullStatusText").textContent = d.status;
          if (d.done) { $("pullProgressFill").style.width = "100%"; toast(`Installed ${cleanTag}!`, "success"); }
        }
      }
      await refreshModels(true, true); await loadCatalog(); renderInstalledModelsList();
    } catch (err) { toast(`Install failed: ${err.message}`, "error"); }
    finally { setTimeout(() => $("pullProgressWrap").classList.add("hidden"), 1500); }
  }

  function autoResizeTextarea() {
    const ta = $("promptInput"); ta.style.height = "auto"; ta.style.height = Math.min(180, ta.scrollHeight) + "px";
  }

  // ---- Model Advisor ("Which Gemma should I use?") ----
  const PRESET_LABELS = {
    fast: ["fast", "⚡ Fast"],
    balanced: ["balanced", "⚖️ Balanced"],
    deep: ["deep", "🧠 Deep Think"],
    precise: ["precise", "🎯 Precise"],
  };

  // ---- v4.5 Guaranteed-Contrast Themed Select Popover (Fixes WebKitGTK GTK Menu Contrast Across All 9 Themes) ----
  let _activeSelectPopover = null;
  function closeThemedSelectPopover() {
    if (_activeSelectPopover) {
      _activeSelectPopover.remove();
      _activeSelectPopover = null;
    }
  }

  function openThemedSelectPopover(sel) {
    if (!sel || sel.disabled) return;
    const wasSame = _activeSelectPopover && _activeSelectPopover._forSelect === sel;
    closeThemedSelectPopover();
    if (wasSame) return;

    const menu = document.createElement("div");
    menu.className = "gs-select-popover";
    menu._forSelect = sel;
    menu.setAttribute("role", "listbox");

    const buildOptionBtn = (opt) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gs-select-item" + (opt.value === sel.value ? " selected" : "");
      btn.textContent = opt.textContent;
      btn.disabled = Boolean(opt.disabled);
      btn.addEventListener("mousedown", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        if (opt.disabled) return;
        const changed = sel.value !== opt.value;
        sel.value = opt.value;
        closeThemedSelectPopover();
        if (changed) sel.dispatchEvent(new Event("change", { bubbles: true }));
      });
      return btn;
    };

    Array.from(sel.children).forEach((child) => {
      if (child.tagName === "OPTGROUP") {
        const grp = document.createElement("div");
        grp.className = "gs-select-group";
        grp.textContent = child.label || "";
        menu.appendChild(grp);
        Array.from(child.children).forEach((opt) => {
          if (opt.tagName === "OPTION") menu.appendChild(buildOptionBtn(opt));
        });
      } else if (child.tagName === "OPTION") {
        menu.appendChild(buildOptionBtn(child));
      }
    });

    document.body.appendChild(menu);
    const rect = sel.getBoundingClientRect();
    const menuW = Math.max(rect.width, 190);
    menu.style.minWidth = `${Math.min(menuW, 340)}px`;
    const mRect = menu.getBoundingClientRect();
    let left = rect.left;
    if (left + mRect.width > window.innerWidth - 8) left = Math.max(8, window.innerWidth - mRect.width - 8);
    let top = rect.bottom + 4;
    if (top + mRect.height > window.innerHeight - 8 && rect.top - mRect.height - 4 > 8) {
      top = rect.top - mRect.height - 4;
    }
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
    _activeSelectPopover = menu;

    const selItem = menu.querySelector(".gs-select-item.selected");
    if (selItem) selItem.scrollIntoView({ block: "nearest" });
  }

  function initThemedSelectPopovers() {
    document.addEventListener("mousedown", (e) => {
      const sel = e.target?.closest?.("select");
      if (sel) {
        e.preventDefault();
        sel.focus();
        openThemedSelectPopover(sel);
        return;
      }
      if (_activeSelectPopover && !_activeSelectPopover.contains(e.target)) {
        closeThemedSelectPopover();
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && _activeSelectPopover) {
        e.preventDefault();
        closeThemedSelectPopover();
        return;
      }
      if ((e.key === " " || e.key === "Enter" || e.key === "ArrowDown") && document.activeElement?.tagName === "SELECT" && !_activeSelectPopover) {
        e.preventDefault();
        openThemedSelectPopover(document.activeElement);
      }
    });
    window.addEventListener("resize", closeThemedSelectPopover);
    window.addEventListener("blur", closeThemedSelectPopover);
  }

  // ---- v4.9 Customizable 4-Slot 1-Click Home Shortcuts ----
  async function openIntegrationsTab(tabKey) {
    await openIntegrationsModal(tabKey);
  }

  const HOME_SHORTCUT_CATALOG = [
    { id: "cad_queue", title: "🧊 3D Lab Queue", sub: "Multi-run STLs & jobs", run: () => openIntegrationsTab("lab") },
    { id: "split_compare", title: "⚖️ Split Compare", sub: "Gemma vs. Gemini", run: () => openCompareModal() },
    { id: "bench_diag", title: "🩺 Bench Diagnostics", sub: "Thermals, SSD & ADB", run: () => sendMessage("Run my Linux bench diagnostics (CPU thermals, SSD SMART health, Tailscale status) and list any connected Android ADB devices.") },
    { id: "model_manager", title: "✨ Gemma Models", sub: "Pull & custom Modelfiles", run: () => openModelsModal() },
    { id: "desktop_apps", title: "🖥 Apps & Tools Hub", sub: "Launch, install & locate", run: () => openIntegrationsTab("apps") },
    { id: "accounts_hub", title: "📧 Email & Cloud", sub: "Hotmail, Gmail & Gemini", run: () => openIntegrationsTab("accounts") },
    { id: "live_tune", title: "⚡ Live Speed & eGPU", sub: "Toggle tuning bar", run: () => $("quickTuneBtn")?.click() },
    { id: "unload_ram", title: "🧹 Unload Model RAM", sub: "Free RAM for FreeCAD", run: () => $("unloadModelBtn")?.click() },
    { id: "zen_mode", title: "🧘 Focus / Zen Mode", sub: "Distraction-free view", run: () => toggleZenMode() },
    { id: "settings_updates", title: "⚙️ Settings & Updates", sub: "Boost, ZRAM & Rollout", run: () => openSettingsDrawer() },
    { id: "help_guide", title: "❓ Tools & API Guide", sub: "48 tools & Gemini setup", run: () => openHelpModal("start") },
  ];

  const DEFAULT_HOME_SHORTCUTS = ["cad_queue", "split_compare", "bench_diag", "model_manager"];

  function getSavedHomeShortcuts() {
    try {
      const parsed = JSON.parse(localStorage.getItem("gemma_home_shortcuts") || "null");
      if (Array.isArray(parsed) && parsed.length === 4) {
        return parsed.map((id, i) => (HOME_SHORTCUT_CATALOG.some((s) => s.id === id) ? id : DEFAULT_HOME_SHORTCUTS[i]));
      }
    } catch (_) {}
    return [...DEFAULT_HOME_SHORTCUTS];
  }

  function saveHomeShortcuts(ids) {
    localStorage.setItem("gemma_home_shortcuts", JSON.stringify(ids));
    renderHomeShortcuts();
  }

  function openShortcutPickerMenu(slotIndex, anchorBtn, currentId) {
    const wasSame = _activeSelectPopover && _activeSelectPopover._forSlot === slotIndex;
    closeThemedSelectPopover();
    if (wasSame) return;

    const menu = document.createElement("div");
    menu.className = "gs-select-popover";
    menu._forSlot = slotIndex;
    menu.setAttribute("role", "menu");

    const hdr = document.createElement("div");
    hdr.className = "gs-select-group";
    hdr.textContent = `Assign Slot ${slotIndex + 1}`;
    menu.appendChild(hdr);

    HOME_SHORTCUT_CATALOG.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gs-select-item" + (item.id === currentId ? " selected" : "");
      btn.textContent = item.title;
      btn.addEventListener("mousedown", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        const cur = getSavedHomeShortcuts();
        cur[slotIndex] = item.id;
        closeThemedSelectPopover();
        saveHomeShortcuts(cur);
        toast(`Slot ${slotIndex + 1} set to ${item.title}`, "success");
      });
      menu.appendChild(btn);
    });

    document.body.appendChild(menu);
    const rect = anchorBtn.getBoundingClientRect();
    menu.style.minWidth = "215px";
    const mRect = menu.getBoundingClientRect();
    let left = rect.right - mRect.width;
    if (left < 8) left = 8;
    if (left + mRect.width > window.innerWidth - 8) left = window.innerWidth - mRect.width - 8;
    let top = rect.bottom + 4;
    if (top + mRect.height > window.innerHeight - 8 && rect.top - mRect.height - 4 > 8) {
      top = rect.top - mRect.height - 4;
    }
    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
    _activeSelectPopover = menu;
  }

  function renderHomeShortcuts() {
    const grid = $("homeShortcutsGrid");
    if (!grid) return;
    const ids = getSavedHomeShortcuts();
    grid.innerHTML = "";
    ids.forEach((id, idx) => {
      const item = HOME_SHORTCUT_CATALOG.find((s) => s.id === id) || HOME_SHORTCUT_CATALOG[idx];
      const tile = document.createElement("div");
      tile.className = "home-shortcut-tile";
      tile.setAttribute("role", "button");
      tile.setAttribute("tabindex", "0");
      tile.title = `${item.title} — ${item.sub}`;
      tile.innerHTML = `<span class="home-shortcut-title">${escapeHtml(item.title)}</span><span class="home-shortcut-sub">${escapeHtml(item.sub)}</span>`;

      const cfgBtn = document.createElement("button");
      cfgBtn.type = "button";
      cfgBtn.className = "home-shortcut-cfg";
      cfgBtn.textContent = "▾";
      cfgBtn.title = `Change Slot ${idx + 1} shortcut`;
      cfgBtn.setAttribute("aria-label", `Change Slot ${idx + 1} shortcut`);
      cfgBtn.addEventListener("mousedown", (e) => { e.preventDefault(); e.stopPropagation(); openShortcutPickerMenu(idx, cfgBtn, item.id); });
      cfgBtn.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); });

      tile.addEventListener("click", () => item.run());
      tile.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); item.run(); } });
      tile.appendChild(cfgBtn);
      grid.appendChild(tile);
    });
  }


  // ---- v4.5 Front-and-Center Autonomous 3D Design Studio ----
  async function openCadLabDirect() {
    await openIntegrationsModal("lab");
  }

  async function startGuided3dDesign() {
    const inp = $("cadQuickInput");
    const idea = (inp?.value || "").trim();
    if (!idea) {
      toast("Describe the 3D part or enclosure you want to design first.", "error");
      inp?.focus();
      return;
    }
    const engine = $("cadQuickEngine")?.value || "freecad";
    const engineLabel = engine === "blender" ? "Blender (Python Mesh)" : "FreeCAD (Parametric CAD)";
    const goBtn = $("cadQuickGoBtn");
    if (goBtn) { goBtn.disabled = true; goBtn.textContent = "Selecting Best Model…"; }

    try {
      const rec = await api("/api/models/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: `Autonomous 3D CAD ${engineLabel} parametric design & STL export: ${idea}` }),
      }).catch(() => null);

      if (rec?.recommended_model && rec.installed) {
        state.currentModel = rec.recommended_model;
        if ($("modelSelect")) $("modelSelect").value = rec.recommended_model;
        localStorage.setItem("gemma_last_model", rec.recommended_model);
        await loadModelCapabilities(rec.recommended_model, false);
      }
      await applyTunePreset("precise").catch(() => {});

      const guidedPrompt = [
        `[Autonomous 3D Design Studio — Engine: ${engineLabel}]`,
        `Design Idea: ${idea}`,
        ``,
        `Before writing any ${engine === "blender" ? "Blender" : "FreeCAD"} script or generating an STL, let's do a quick back-and-forth to nail the exact engineering specs:`,
        `1. Ask me concise, numbered clarifying questions for any missing parameters (overall L×W×H dimensions in mm, wall thickness, mounting holes/screws/heat-set inserts, clearances/tolerances, cutouts/ports, fillets/chamfers, and filament/print orientation).`,
        `2. Wait for my answers — do NOT generate the 3D file yet unless I gave every required dimension.`,
        `3. As soon as I reply with the specs (or say "use sensible defaults and build"), confirm the final spec table and use your 3D CAD tools to autonomously generate the parametric file + ready-to-slice .STL.`,
      ].join("\n");

      inp.value = "";
      inp.style.height = "auto";
      toast(`Armed ${state.currentModel || "best model"} + ${engineLabel} tools`, "success");
      await sendMessage(guidedPrompt);
    } catch (err) {
      toast(`3D Lab launch error: ${err.message}`, "error");
    } finally {
      if (goBtn) { goBtn.disabled = false; goBtn.textContent = "Start 3D Design →"; }
    }
  }


  async function runModelAdvisor() {
    const inp = $("advisorInput");
    const task = (inp?.value || "").trim();
    if (!task) { toast("Type or speak what you want to do first.", "error"); inp?.focus(); return; }
    const box = $("advisorResult");
    box.classList.remove("hidden");
    box.innerHTML = '<div class="muted">Finding the best Gemma model for your task…</div>';
    try {
      const rec = await api("/api/models/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: task }),
      });
      const [pCls, pLabel] = PRESET_LABELS[rec.preset] || PRESET_LABELS.balanced;
      const caps = rec.capabilities || {};
      const capBadges = ["vision", "tools", "thinking", "audio"]
        .filter((k) => caps[k])
        .map((k) => `<span class="cap-badge ${k}">${k}</span>`)
        .join("");

      const installHtml = rec.install_suggestion
        ? `<div class="advisor-install-tip"><span>Tip: <strong>${escapeHtml(rec.install_suggestion.tag)}</strong> — ${escapeHtml(rec.install_suggestion.reason)}</span><button class="pill-btn small" id="advInstallBtn">Install ${escapeHtml(rec.install_suggestion.tag)}</button></div>`
        : "";

      box.innerHTML = `
        <div class="advisor-rec-top">
          <div class="flex-row">
            <span class="advisor-rec-model">${escapeHtml(rec.recommended_model)}</span>
            <span class="impact-pill ${pCls}">${pLabel}</span>
            ${capBadges}
          </div>
          <span class="muted" style="font-size:11px;">via ${escapeHtml(rec.engine || "Advisor")}</span>
        </div>
        <div class="advisor-rec-reason">${escapeHtml(rec.reason)}</div>
        <div class="advisor-rec-actions">
          ${rec.installed
            ? `<button class="advisor-start-link" id="advStartNowBtn">Start Chat with ${escapeHtml(rec.recommended_model)} →</button>
               <button class="pill-btn small" id="advLoadOnlyBtn">Just Load Model</button>`
            : `<button class="advisor-start-link" id="advInstallMainBtn">Install ${escapeHtml(rec.recommended_model)}</button>`}
        </div>
        ${installHtml}
      `;

      const launchWithRec = async (autoSend) => {
        state.currentModel = rec.recommended_model;
        $("modelSelect").value = rec.recommended_model;
        localStorage.setItem("gemma_last_model", rec.recommended_model);
        await loadModelCapabilities(rec.recommended_model, false);
        if (rec.preset) await applyTunePreset(rec.preset);
        box.classList.add("hidden");
        inp.value = "";
        if (autoSend) sendMessage(task);
        else { $("promptInput").focus(); toast(`Loaded ${rec.recommended_model}`, "success"); }
      };

      $("advStartNowBtn")?.addEventListener("click", () => launchWithRec(true));
      $("advLoadOnlyBtn")?.addEventListener("click", () => launchWithRec(false));
      $("advInstallMainBtn")?.addEventListener("click", () => { openModelsModal(); pullGemmaModel(rec.recommended_model); });
      $("advInstallBtn")?.addEventListener("click", () => { openModelsModal(); pullGemmaModel(rec.install_suggestion.tag); });
    } catch (err) {
      box.innerHTML = `<div style="color:var(--red);">Advisor error: ${escapeHtml(err.message)}</div>`;
    }
  }

  // ---- Slash Commands & Persona Templates ----
  const SLASH_COMMANDS = [
    { cmd: "/cad", label: "3D CAD Engineer", desc: "Precise preset + FreeCAD/OrcaSlicer parametric prompt", preset: "precise", prefix: "Act as a parametric 3D CAD & FreeCAD/OrcaSlicer engineer (dimensions in mm, print-ready tolerances): " },
    { cmd: "/code", label: "Clean Code Mode", desc: "Precise preset + concise production code", preset: "precise", prefix: "Write clean, minimal, well-tested code for: " },
    { cmd: "/debug", label: "Root-Cause Debugger", desc: "Deep Think preset + step-by-step diagnosis", preset: "deep", prefix: "Diagnose the root cause and give the exact fix for: " },
    { cmd: "/quick", label: "Ultra-Fast Answer", desc: "Fast preset + Thinking OFF + 2-sentence answer", preset: "fast", prefix: "Answer concisely in 2-3 sentences: " },
    { cmd: "/gemini", label: "Gemini Link Vault", desc: "Search and continue an imported Gemini chat from on the go", preset: "balanced", prefix: "Search my linked Gemini chats in the Gemini Vault for " },
    { cmd: "/google", label: "Google Workspace", desc: "Search Drive, Docs, Sheets, Gmail or Calendar", preset: "balanced", prefix: "Using my connected Google Workspace tools, " },
    { cmd: "/summarize", label: "Tight Summary", desc: "Fast bullet-point summary of pasted text or file", preset: "fast", prefix: "Summarize the key points concisely: " },
    { cmd: "/app", label: "Any Fedora App", desc: "Discover or launch any installed app on this computer", preset: "fast", prefix: "Using my installed Fedora desktop apps, " },
    { cmd: "/creative", label: "Creative & Media Studio", desc: "ImageMagick, Inkscape, FFmpeg, GIMP, Kdenlive or Audacity", preset: "balanced", prefix: "Using my local creative and media tools (ImageMagick/Inkscape/FFmpeg/GIMP), " },
    { cmd: "/android", label: "Android / Gradle / ADB", desc: "Build ExCaliber/Caliber Planner, run ADB or inspect logcat", preset: "precise", prefix: "Using my local Android Studio, Gradle, Git, and ADB tools, " },
    { cmd: "/thermals", label: "Thermal Check (Suite Parity)", desc: "Analyze CPU/GPU temperatures, throttling & cooling baselines", preset: "fast", prefix: "Run a thermal and cooling diagnostic analysis (matching Gemma Bench /thermals): " },
    { cmd: "/smart", label: "SMART & Storage Health", desc: "Inspect SSD/NVMe/HDD SMART attributes, wear level & bad sectors", preset: "fast", prefix: "Analyze storage SMART health, wear level, and failure risks (matching Gemma Bench /smart): " },
    { cmd: "/triage", label: "Full Hardware Triage", desc: "Complete diagnostic triage across thermals, storage, RAM & logs", preset: "balanced", prefix: "Perform a full hardware diagnostic triage and prioritize repair steps (matching Gemma Bench /triage): " },
    { cmd: "/spec-check", label: "System Spec Sheet", desc: "Inspect and summarize hardware specs, RAM, GPU & upgrade bottlenecks", preset: "fast", prefix: "Review this system specification sheet and identify upgrade or compatibility bottlenecks (matching Gemma Bench /spec-check): " },
    { cmd: "/bench", label: "Bench & Sync Diagnostics", desc: "Check thermals, SSD SMART, Tailscale, SyncThing & KDE Connect", preset: "fast", prefix: "Check my Fedora bench diagnostics, Tailscale mesh, and SyncThing status: " },
  ];

  function updateSlashPopover() {
    const val = $("promptInput").value;
    const pop = $("slashPopover");
    if (!val.startsWith("/") || val.includes(" ")) { pop.classList.add("hidden"); return; }
    const q = val.toLowerCase();
    const matches = SLASH_COMMANDS.filter((c) => c.cmd.startsWith(q));
    if (!matches.length) { pop.classList.add("hidden"); return; }
    pop.classList.remove("hidden");
    pop.innerHTML = matches.map((c) => `<button class="slash-item" data-cmd="${c.cmd}"><span><code>${c.cmd}</code> — <strong>${c.label}</strong></span><span class="muted">${c.desc}</span></button>`).join("");
    pop.querySelectorAll(".slash-item").forEach((btn) => btn.addEventListener("click", async () => {
      const c = SLASH_COMMANDS.find((x) => x.cmd === btn.dataset.cmd);
      if (!c) return;
      pop.classList.add("hidden");
      $("promptInput").value = c.prefix;
      autoResizeTextarea(); $("promptInput").focus();
      if (c.preset) await applyTunePreset(c.preset);
    }));
  }


  // ---- v4.1 Zen Mode, Export, Project Pins & Split Compare ----
  function toggleZenMode(force) {
    const on = typeof force === "boolean" ? force : !document.body.classList.contains("zen-mode");
    document.body.classList.toggle("zen-mode", on);
    $("exitZenBtn")?.classList.toggle("hidden", !on);
  }

  async function exportConversation(convId = state.currentConvId, target = "workspace") {
    if (!convId) { toast("Open or start a chat first.", "error"); return; }
    try {
      const r = await api(`/api/conversations/${convId}/export`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target }),
      });
      if (target === "google_docs") toast("Exported chat to Google Docs!", "success");
      else if (target === "download" && r.markdown) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown" }));
        a.download = r.filename || "gemma_chat.md";
        a.click();
      } else toast(`Exported Markdown to ${r.saved_path}`, "success");
    } catch (err) { toast(`Export failed: ${err.message}`, "error"); }
  }

  async function openPinsModal() {
    $("pinsBackdrop")?.classList.remove("hidden");
    const box = $("pinsList");
    if (!box) return;
    box.innerHTML = '<div class="muted">Loading project pins…</div>';
    try {
      const res = await api("/api/projects");
      box.innerHTML = "";
      (res.pins || []).forEach((p) => {
        const card = document.createElement("div");
        card.className = "info-card mt-0";
        card.innerHTML = `<div class="section-head-row"><strong class="card-title">${escapeHtml(p.tag)}</strong><button class="pill-btn small active pin-save-btn">Save</button></div><div class="hw-inputs mt-8"><label>Pinned Folder<input type="text" class="form-input pin-folder" value="${escapeHtml(p.folder_path || "")}" placeholder="~/Workspace/..." /></label><label>Context Note<input type="text" class="form-input pin-notes" value="${escapeHtml(p.notes || "")}" placeholder="Conventions, hardware, or repo notes…" /></label></div>`;
        card.querySelector(".pin-save-btn").addEventListener("click", async () => {
          try {
            await api("/api/projects", {
              method: "PUT",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ tag: p.tag, folder_path: card.querySelector(".pin-folder").value, notes: card.querySelector(".pin-notes").value }),
            });
            toast(`Saved workspace pin for ${p.tag}`, "success");
          } catch (err) { toast(`Save failed: ${err.message}`, "error"); }
        });
        box.appendChild(card);
      });
    } catch (err) { box.innerHTML = `<div class="muted">${escapeHtml(err.message)}</div>`; }
  }

  function openCompareModal() {
    const all = [...state.models.map((m) => [m.name, `◆ ${m.name}`]), ...state.cloudModels.map((m) => [m.name, m.label || m.name])];
    ["compareLeftModel", "compareRightModel"].forEach((id, idx) => {
      const sel = $(id);
      if (!sel) return;
      sel.innerHTML = all.map(([v, l]) => `<option value="${escapeHtml(v)}">${escapeHtml(l)}</option>`).join("");
      if (idx === 0 && state.currentModel) sel.value = state.currentModel;
      else if (idx === 1) {
        const alt = state.cloudModels[0]?.name || state.models[1]?.name || state.currentModel;
        if (alt) sel.value = alt;
      }
    });
    const draft = $("promptInput")?.value?.trim();
    if (draft && $("comparePromptInput")) $("comparePromptInput").value = draft;
    $("compareBackdrop")?.classList.remove("hidden");
    $("comparePromptInput")?.focus();
  }

  async function runSplitCompare() {
    const prompt = $("comparePromptInput")?.value?.trim();
    const left_model = $("compareLeftModel")?.value;
    const right_model = $("compareRightModel")?.value;
    if (!prompt || !left_model || !right_model) { toast("Enter a prompt and pick two models.", "error"); return; }
    $("compareStatus").textContent = "Running both models in parallel…";
    $("compareLeftTitle").textContent = left_model;
    $("compareRightTitle").textContent = right_model;
    $("compareLeftOut").innerHTML = '<span class="muted">Generating…</span>';
    $("compareRightOut").innerHTML = '<span class="muted">Generating…</span>';
    $("keepLeftBtn").classList.add("hidden");
    $("keepRightBtn").classList.add("hidden");
    try {
      const res = await api("/api/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, left_model, right_model }),
      });
      state.compareResult = { prompt, ...res };
      [["left", "Left"], ["right", "Right"]].forEach(([k, cap]) => {
        const d = res[k] || {};
        $(`compare${cap}Metrics`).textContent = d.metrics?.tokens_per_sec ? `${(d.metrics.ttft_ms / 1000).toFixed(2)}s · ${d.metrics.tokens_per_sec} tok/s` : "";
        $(`compare${cap}Out`).innerHTML = d.error ? `<span style="color:var(--red)">${escapeHtml(d.error)}</span>` : renderMarkdown(d.content || "(empty)");
        if (d.content) $(`keep${cap}Btn`).classList.remove("hidden");
      });
      $("compareStatus").textContent = "Done — pick the reply you want to keep.";
    } catch (err) {
      $("compareStatus").textContent = `Compare failed: ${err.message}`;
    }
  }

  async function keepCompareReply(side) {
    const r = state.compareResult;
    const picked = r?.[side];
    if (!r || !picked?.content) return;
    try {
      if (!state.currentConvId) {
        const c = await api("/api/conversations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model: picked.model, title: "New Chat", tag: state.activeTag === "All" ? "General" : state.activeTag }) });
        state.currentConvId = c.conversation.id;
      }
      await api(`/api/conversations/${state.currentConvId}/append-compare`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: r.prompt, reply: picked.content, model: picked.model, metrics: picked.metrics || {} }),
      });
      $("compareBackdrop").classList.add("hidden");
      await refreshConversations($("historySearch").value);
      await openConversation(state.currentConvId);
      toast(`Kept ${picked.model} reply in chat!`, "success");
    } catch (err) { toast(`Could not save reply: ${err.message}`, "error"); }
  }

  // ---- Command Palette (Ctrl+K) ----
  const THEMES_LIST = [
    ["obsidian", "Obsidian Gem"], ["light", "Alabaster Light"], ["caliber-steel", "Caliber Steel (CAD)"],
    ["caliber-blueprint", "Caliber Blueprint"], ["caliber-paper", "Caliber Planner Paper"],
    ["hacker-terminal", "Terminal / Hacker CRT"], ["fedora", "Fedora Workstation"],
    ["super-famicom", "Super Famicom"], ["sunset", "Sunset Rose"],
  ];

  function buildPaletteItems() {
    const items = [
      { title: "New Chat", cat: "Action", run: startNewChatUI },
      ...(state.capabilities?.agentic_capable ? [{ title: state.modelSettings?.agent_mode === "agent" ? "Switch to ⚡ Quick Chat Mode" : "Switch to 🤖 Deep Agent Mode (25 steps)", cat: "Mode", run: () => setAgentMode(state.modelSettings?.agent_mode === "agent" ? "quick" : "agent") }] : []),
      { title: "Open Help, Tools & Gemini API Guide (F1)", cat: "Help", run: () => openHelpModal("start") },
      { title: "Side-by-Side Split Compare (Gemma vs. Gemini)", cat: "Action", run: openCompareModal },
      { title: "Toggle Focus / Zen Mode (Alt+Z)", cat: "View", run: () => toggleZenMode() },
      { title: "Configure Per-Project Workspace Pins", cat: "Workspace", run: openPinsModal },
      { title: "Export Active Chat → ~/Workspace Markdown", cat: "Export", run: () => exportConversation(state.currentConvId, "workspace") },
      { title: "Export Active Chat → Google Docs", cat: "Export", run: () => exportConversation(state.currentConvId, "google_docs") },
      { title: "Compact & Optimize SQLite Database", cat: "Maintenance", run: async () => { const r = await api("/api/db/optimize", { method: "POST" }); toast(r.ok ? `Database optimized (${formatBytes(r.size_bytes)})` : "Optimize failed", "success"); } },
      { title: "System Turbo Boost → Level 1 (Light · SyncThing ON)", cat: "Hardware", run: () => setSystemBoostLevel(1, true) },
      { title: "System Turbo Boost → Level 2 (Balanced · SyncThing ON)", cat: "Hardware", run: () => setSystemBoostLevel(2, true) },
      { title: "System Turbo Boost → Level 3 (Maximum)", cat: "Hardware", run: () => setSystemBoostLevel(3, true) },
      { title: "System Turbo Boost → Off (Restore Desktop)", cat: "Hardware", run: () => setSystemBoostLevel(0, true) },
      { title: "Auto-Calibrate Hardware & Rescan eGPU", cat: "Hardware", run: () => calibrateHardware(false) },
      { title: "Toggle Live Tuning Bar (Alt+T)", cat: "Tuning", run: () => $("quickTuneBtn").click() },
      { title: "Unload Active Model from RAM", cat: "Hardware", run: () => $("unloadModelBtn").click() },
      { title: "Open Apps, Tools & Accounts", cat: "Integrations", run: () => openIntegrationsModal("apps") },
      { title: "Open Gemma Model Manager / Modelfile Creator", cat: "Models", run: openModelsModal },
      { title: "Download Full Backup JSON", cat: "Backup", run: () => { window.location.href = "/api/backup/export"; } },
      { title: "Sync Backup to ~/Workspace", cat: "Backup", run: async () => { const r = await api("/api/backup/sync-workspace", { method: "POST" }); toast(`Synced backup to ${r.saved_path}`, "success"); } },
    ];
    state.cloudModels.forEach((m) => items.push({
      title: `Switch Model → ${m.label || m.name}`, cat: "Cloud Gemini",
      run: () => { state.currentModel = m.name; $("modelSelect").value = m.name; localStorage.setItem("gemma_last_model", m.name); loadModelCapabilities(m.name, false); },
    }));
    state.models.forEach((m) => items.push({
      title: `Switch Model → ${m.name}`, cat: "Gemma",
      run: () => { state.currentModel = m.name; $("modelSelect").value = m.name; localStorage.setItem("gemma_last_model", m.name); loadModelCapabilities(m.name, false); },
    }));
    THEMES_LIST.forEach(([id, label]) => items.push({ title: `Theme → ${label}`, cat: "Theme", run: () => setTheme(id) }));
    state.conversations.slice(0, 15).forEach((c) => items.push({ title: c.title, cat: `Chat · ${c.tag || "General"}`, run: () => openConversation(c.id) }));
    return items;
  }

  function openCmdPalette() {
    $("cmdPaletteBackdrop").classList.remove("hidden");
    const inp = $("cmdPaletteInput"); inp.value = ""; inp.focus();
    renderCmdPalette("");
  }

  function renderCmdPalette(query) {
    const q = (query || "").trim().toLowerCase();
    const list = $("cmdPaletteList"); list.innerHTML = "";
    const filtered = buildPaletteItems().filter((it) => !q || it.title.toLowerCase().includes(q) || it.cat.toLowerCase().includes(q)).slice(0, 20);
    filtered.forEach((it) => {
      const b = document.createElement("button"); b.className = "cmd-item";
      b.innerHTML = `<span>${escapeHtml(it.title)}</span><span class="cmd-cat">${escapeHtml(it.cat)}</span>`;
      b.addEventListener("click", () => { $("cmdPaletteBackdrop").classList.add("hidden"); it.run(); });
      list.appendChild(b);
    });
  }

  // ---- Event Wiring ----
  function wireEvents() {
    $("themeSelect").addEventListener("change", (e) => setTheme(e.target.value));
    $("themeModeBtn")?.addEventListener("click", (e) => {
      const cur = document.documentElement.getAttribute("data-mode") || "dark";
      if (e.shiftKey) {
        setThemeMode(_osDetectedMode, true, "auto");
        toast(`Theme mode: Auto (matches OS: ${_osDetectedMode})`, "info");
        return;
      }
      if (_themeModePref === "auto") {
        // Flip away from current OS mode immediately on first click
        setThemeMode(cur === "dark" ? "light" : "dark", true, cur === "dark" ? "light" : "dark");
      } else if (_themeModePref !== _osDetectedMode) {
        // Second click flips to the other mode
        setThemeMode(cur === "dark" ? "light" : "dark", true, cur === "dark" ? "light" : "dark");
      } else {
        // Third click returns cleanly to Auto (OS)
        setThemeMode(_osDetectedMode, true, "auto");
        toast(`Theme mode: Auto (follows OS: ${_osDetectedMode})`, "info");
      }
    });
    $("homeTabCad")?.addEventListener("click", () => setHomeStudioTab("cad"));
    $("homeTabAdvisor")?.addEventListener("click", () => setHomeStudioTab("advisor"));
    $("themeSelect").addEventListener("keyup", (e) => setTheme(e.target.value));
    $("newChatBtn").addEventListener("click", startNewChatUI);
    $("refreshModelsBtn").addEventListener("click", () => { refreshHealth(); refreshModels(true, true); });
    const toggleSidebar = () => {
      if (window.innerWidth <= 820) $("sidebar").classList.toggle("open");
      else $("appShell").classList.toggle("sidebar-collapsed");
    };
    $("sidebarToggleBtn").addEventListener("click", toggleSidebar);
    $("sidebarCollapseBtn")?.addEventListener("click", toggleSidebar);

    // Chat tag filter chips
    $("tagFilterBar").querySelectorAll(".tag-chip").forEach((chip) => chip.addEventListener("click", () => {
      $("tagFilterBar").querySelectorAll(".tag-chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.activeTag = chip.dataset.tag;
      refreshConversations($("historySearch").value);
    }));

    // Command Palette (Ctrl+K)
    $("openCmdPaletteBtn").addEventListener("click", openCmdPalette);
    $("cmdPaletteBackdrop").addEventListener("click", (e) => { if (e.target === $("cmdPaletteBackdrop")) $("cmdPaletteBackdrop").classList.add("hidden"); });
    $("cmdPaletteInput").addEventListener("input", (e) => renderCmdPalette(e.target.value));
    $("cmdPaletteInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") { const first = $("cmdPaletteList").querySelector(".cmd-item"); if (first) first.click(); }
    });

    // Backup & Restore
    $("backupExportBtn").addEventListener("click", () => { window.location.href = "/api/backup/export"; });
    $("backupSyncWsBtn").addEventListener("click", async () => {
      try { const r = await api("/api/backup/sync-workspace", { method: "POST" }); toast(`Backup synced to ${r.saved_path}`, "success"); }
      catch (err) { toast(`Sync failed: ${err.message}`, "error"); }
    });
    $("backupImportBtn").addEventListener("click", () => $("backupImportInput").click());
    $("dbOptimizeBtn")?.addEventListener("click", async () => {
      try { const r = await api("/api/db/optimize", { method: "POST" }); toast(r.ok ? `SQLite optimized (${formatBytes(r.size_bytes)})` : "Optimize failed", "success"); }
      catch (err) { toast(`Optimize failed: ${err.message}`, "error"); }
    });
    $("exitZenBtn")?.addEventListener("click", () => toggleZenMode(false));
    $("openPinsBtn")?.addEventListener("click", openPinsModal);
    $("closePinsBtn")?.addEventListener("click", () => $("pinsBackdrop").classList.add("hidden"));
    $("pinsBackdrop")?.addEventListener("click", (e) => { if (e.target === $("pinsBackdrop")) $("pinsBackdrop").classList.add("hidden"); });
    $("openCompareBtn")?.addEventListener("click", openCompareModal);
    $("closeCompareBtn")?.addEventListener("click", () => $("compareBackdrop").classList.add("hidden"));
    $("compareBackdrop")?.addEventListener("click", (e) => { if (e.target === $("compareBackdrop")) $("compareBackdrop").classList.add("hidden"); });
    $("runCompareBtn")?.addEventListener("click", runSplitCompare);
    $("keepLeftBtn")?.addEventListener("click", () => keepCompareReply("left"));
    $("keepRightBtn")?.addEventListener("click", () => keepCompareReply("right"));
    $("backupImportInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0]; if (!file) return;
      const form = new FormData(); form.append("file", file);
      try {
        const res = await api("/api/backup/import", { method: "POST", body: form });
        toast(`Restored ${res.restored.conversations} chats & ${res.restored.model_settings} model configs!`, "success");
        await refreshConversations();
      } catch (err) { toast(`Restore failed: ${err.message}`, "error"); }
      e.target.value = "";
    });

    // Custom Modelfile Creator
    $("cmCreateBtn").addEventListener("click", async () => {
      const name = $("cmName").value.trim(), from_model = $("cmBase").value;
      if (!name || !from_model) { toast("Enter a name and base Gemma model.", "error"); return; }
      toast(`Creating custom Gemma model ${name}…`);
      try {
        await api("/api/models/create", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name, from_model,
            system_prompt: $("cmSystem").value,
            num_ctx: parseOptInt($("cmCtx").value),
            num_thread: parseOptInt($("cmThreads").value),
            temperature: parseOptFloat($("cmTemp").value),
          }),
        });
        toast(`Created ${name}!`, "success");
        $("cmName").value = "";
        await refreshModels(true, true);
        renderInstalledModelsList();
      } catch (err) { toast(`Create failed: ${err.message}`, "error"); }
    });

    $("modelSelect").addEventListener("change", (e) => { updatePromptPlaceholder(e.target.value);
      state.currentModel = e.target.value; localStorage.setItem("gemma_last_model", state.currentModel);
      loadModelCapabilities(state.currentModel, false);
      if (state.currentModel && !state.currentModel.startsWith("gemini:")) {
        fetch(`/api/models/${encodeURIComponent(state.currentModel)}/warmup`, { method: "POST" }).catch(() => {});
      }
    });

    // Quick topbar toggles
    $("quickThinkingSelect").addEventListener("change", async (e) => {
      if (!state.modelSettings) return;
      state.modelSettings.thinking_mode = e.target.value; await persistCurrentModelSettings();
    });

    $("modelSettingsBtn").addEventListener("click", openSettingsDrawer);

    // Live Tune Bar + Presets + Auto-Calibrate HW
    const toggleTuneBar = () => {
      const bar = $("liveTuneBar");
      const open = bar.classList.toggle("hidden");
      $("quickTuneBtn").classList.toggle("active", !open);
      if (!open) syncTuneBar();
    };
    $("quickTuneBtn").addEventListener("click", toggleTuneBar);
    $("closeTuneBarBtn").addEventListener("click", () => { $("liveTuneBar").classList.add("hidden");
          $("cmdPaletteBackdrop").classList.add("hidden");
          $("slashPopover").classList.add("hidden"); $("quickTuneBtn").classList.remove("active"); });
    $("quickBoostBtn")?.addEventListener("click", (e) => {
      e.stopPropagation();
      $("boostPopover")?.classList.toggle("hidden");
    });
    document.addEventListener("click", (e) => {
      const pop = $("boostPopover");
      if (pop && !pop.classList.contains("hidden") && !e.target.closest(".boost-popover-wrap")) {
        pop.classList.add("hidden");
      }
    });
    ["boostPopSlider", "boostLevelSlider"].forEach((id) => {
      $(id)?.addEventListener("input", (e) => {
        const lvl = parseInt(e.target.value, 10) || 0;
        const meta = BOOST_LEVEL_INFO[lvl] || BOOST_LEVEL_INFO[0];
        ["boostPopSlider", "boostLevelSlider"].forEach((other) => { if ($(other)) $(other).value = String(lvl); });
        ["boostPopBadge", "boostLevelBadge"].forEach((b) => { if ($(b)) $(b).textContent = `L${lvl} · ${meta.name}`; });
        document.querySelectorAll(".boost-lvl-row").forEach((row) => {
          row.classList.toggle("active", Number(row.dataset.boostLvl) === lvl);
        });
      });
      $(id)?.addEventListener("change", (e) => setSystemBoostLevel(e.target.value, true));
    });
    document.querySelectorAll(".boost-lvl-row").forEach((row) => {
      row.addEventListener("click", () => setSystemBoostLevel(row.dataset.boostLvl, true));
    });
    $("boostAutoToggle")?.addEventListener("change", saveBoostPrefs);
    $("zramToggle")?.addEventListener("change", async (e) => {
      const enable = e.target.checked;
      toast(enable ? "Expanding temporary ZRAM safety net to 8 GB…" : "Restoring original ZRAM size…");
      try {
        const r = await api("/api/system/zram", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enable, size_gb: 8 }) });
        if (!r.ok) { e.target.checked = !enable; toast(r.error || "ZRAM resize canceled.", "error"); }
        else toast(enable ? `ZRAM safety net ON (${r.size_gb} GB)` : `Restored ZRAM (${r.size_gb} GB)`, "success");
        refreshZramAndTailscale();
      } catch (err) { e.target.checked = !enable; toast(`ZRAM failed: ${err.message}`, "error"); }
    });
    $("tailscaleToggle")?.addEventListener("change", async (e) => {
      const enable = e.target.checked;
      try {
        const r = await api("/api/system/tailscale", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enable }) });
        toast(r.message || (enable ? "Tailscale Remote Access enabled!" : "Switched to Local-Only."), "success");
        refreshZramAndTailscale();
      } catch (err) { e.target.checked = !enable; toast(`Tailscale update failed: ${err.message}`, "error"); }
    });
    $("copyTailscaleUrlBtn")?.addEventListener("click", () => {
      const u = $("tailscaleUrlCode")?.textContent || "";
      if (u) { navigator.clipboard.writeText(u); toast(`Copied ${u}`, "success"); }
    });
    let pendingOnlineUpdate = null;
    $("saveUpdateFeedBtn")?.addEventListener("click", async () => {
      const feed_url = ($("updateFeedUrlInput")?.value || "").trim();
      try {
        await api("/api/system/updates/config", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ feed_url, auto_check: true }) });
        toast(feed_url ? "Update feed URL saved." : "Update feed cleared.", "success");
      } catch (err) { toast(`Save failed: ${err.message}`, "error"); }
    });
    $("checkUpdatesBtn")?.addEventListener("click", async () => {
      const feed_url = ($("updateFeedUrlInput")?.value || "").trim();
      if ($("updateStatusText")) $("updateStatusText").textContent = "Checking online update feed…";
      try {
        if (feed_url) {
          await api("/api/system/updates/config", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ feed_url, auto_check: true }) });
        }
        const r = await api(`/api/system/updates/check${feed_url ? `?feed_url=${encodeURIComponent(feed_url)}` : ""}`);
        if (!r.ok) {
          pendingOnlineUpdate = null;
          $("applyUpdateBtn")?.classList.add("hidden");
          if ($("updateStatusText")) $("updateStatusText").textContent = r.error || "Update check failed.";
          toast(r.error || "Update check failed.", "error");
          return;
        }
        if (r.update_available && r.download_url) {
          pendingOnlineUpdate = r;
          $("applyUpdateBtn")?.classList.remove("hidden");
          if ($("updateStatusPill")) { $("updateStatusPill").textContent = `v${res.latest_version} Ready`; $("updateStatusPill").style.color = "#22c55e"; }
          if ($("updateNotesBox") && res.notes) { $("updateNotesBox").textContent = res.notes.slice(0, 500); $("updateNotesBox").classList.remove("hidden"); }
          if ($("updateReleaseLink") && res.html_url) { $("updateReleaseLink").href = res.html_url; $("updateReleaseLink").classList.remove("hidden"); }
          if ($("updateStatusText")) $("updateStatusText").textContent = `Update v${r.latest_version} available! ${r.notes ? r.notes.slice(0, 140) : ""}`;
          toast(`Gemma Studio v${r.latest_version} is available!`, "success");
        } else {
          pendingOnlineUpdate = null;
          $("applyUpdateBtn")?.classList.add("hidden");
          if ($("updateStatusPill")) { $("updateStatusPill").textContent = "Up to Date"; $("updateStatusPill").style.color = ""; }
          if ($("updateNotesBox")) $("updateNotesBox").classList.add("hidden");
          if ($("updateStatusText")) $("updateStatusText").textContent = r.message || `Up to date (v${r.current_version}).`;
        }
      } catch (err) {
        if ($("updateStatusText")) $("updateStatusText").textContent = `Check failed: ${err.message}`;
        toast(`Check failed: ${err.message}`, "error");
      }
    });
    $("applyUpdateBtn")?.addEventListener("click", async () => {
      if (!pendingOnlineUpdate?.download_url) return;
      const btn = $("applyUpdateBtn");
      btn.disabled = true;
      toast("Downloading & installing update in place…");
      if ($("updateStatusText")) $("updateStatusText").textContent = "Downloading & applying update (preserving chats & settings)…";
      try {
        const r = await api("/api/system/updates/apply", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ download_url: pendingOnlineUpdate.download_url, sha256: pendingOnlineUpdate.sha256 || "" }),
        });
        if (!r.ok) {
          toast(r.error || "Update failed.", "error");
          if ($("updateStatusText")) $("updateStatusText").textContent = r.error || "Update failed.";
        } else {
          toast(`Updated to v${r.new_version || ""}! Restart Gemma Studio to load the new build.`, "success");
          if ($("updateStatusText")) $("updateStatusText").textContent = `✓ Updated to v${r.new_version || ""}! Close and reopen Gemma Studio.`;
          btn.classList.add("hidden");
        }
      } catch (err) {
        toast(`Update error: ${err.message}`, "error");
      } finally {
        btn.disabled = false;
      }
    });
    $("tuneComputeMode")?.addEventListener("change", scheduleTuneBarSave);

    // Help & Feature Guide Modal
    $("openHelpBtn")?.addEventListener("click", () => openHelpModal("start"));
    $("closeHelpBtn")?.addEventListener("click", () => $("helpBackdrop").classList.add("hidden"));
    $("helpBackdrop")?.addEventListener("click", (e) => { if (e.target === $("helpBackdrop")) $("helpBackdrop").classList.add("hidden"); });
    $("helpTabs")?.querySelectorAll(".tab-btn").forEach((btn) => btn.addEventListener("click", () => {
      $("helpTabs").querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      ["start", "tools", "boost", "api"].forEach((k) => $(`htab-${k}`)?.classList.toggle("hidden", k !== btn.dataset.htab));
    }));
    $("helpToolSearch")?.addEventListener("input", (e) => renderHelpTools(e.target.value));
    $("tuneCalibrateBtn").addEventListener("click", () => calibrateHardware(false));
    $("drawerCalibrateOneBtn").addEventListener("click", () => calibrateHardware(false));
    $("drawerCalibrateAllBtn").addEventListener("click", () => calibrateHardware(true));

    $("tunePresets").querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyTunePreset(btn.dataset.preset));
    });

    $("tuneCtxSelect").addEventListener("change", (e) => {
      $("tuneCtxCustomWrap").classList.toggle("hidden", e.target.value !== "custom");
      if (e.target.value !== "custom") scheduleTuneBarSave();
    });
    $("tuneTemp").addEventListener("input", (e) => { $("tuneTempVal").textContent = Number(e.target.value).toFixed(2); scheduleTuneBarSave(); });
    ["tuneCtxCustom", "tuneThreads", "tuneBatch", "tuneTopP", "tuneTopK", "tuneRepeat", "tuneMaxTok", "tuneKeepAlive", "tuneSeed"].forEach((id) => {
      $(id).addEventListener("change", scheduleTuneBarSave);
    });

    // Feature flips
    $("compactModeToggle").addEventListener("change", (e) => { localStorage.setItem("gemma_compact", String(e.target.checked)); applyWorkspacePrefs(); });
    $("telemetryToggle").addEventListener("change", (e) => { localStorage.setItem("gemma_telemetry", String(e.target.checked)); applyWorkspacePrefs(); });
    $("ttsAutoRead").addEventListener("change", (e) => { localStorage.setItem("gemma_tts_auto", String(e.target.checked)); if (!e.target.checked) window.speechSynthesis?.cancel(); });

    // Settings Drawer live impact preview
    $("closeSettingsBtn").addEventListener("click", () => $("settingsBackdrop").classList.add("hidden"));
    $("settingsBackdrop").addEventListener("click", (e) => { if (e.target === $("settingsBackdrop")) $("settingsBackdrop").classList.add("hidden"); });
    $("modelToolsToggle").addEventListener("change", (e) => {
      const on = e.target.checked;
      ["modelWebToggle", "modelGoogleSuiteToggle", "modelCadToggle", "modelDesktopAppsToggle"].forEach((id) => ($(id).disabled = !on));
      $("toolsChecklist").querySelectorAll('input[type="checkbox"]').forEach((cb) => (cb.disabled = !on));
    });
    $("settingsTempRange").addEventListener("input", (e) => {
      e.target.dataset.isDefault = "false";
      $("tempValueLabel").textContent = Number(e.target.value).toFixed(2);
      updateImpactBadges({ ...getEffectiveParams(), temperature: parseFloat(e.target.value) });
    });
    $("settingsNumCtx").addEventListener("input", (e) => updateImpactBadges({ ...getEffectiveParams(), num_ctx: parseOptInt(e.target.value) || 8192 }));
    $("settingsNumThread").addEventListener("input", (e) => updateImpactBadges({ ...getEffectiveParams(), num_thread: parseOptInt(e.target.value) || 3 }));
    $("settingsNumBatch").addEventListener("input", (e) => updateImpactBadges({ ...getEffectiveParams(), num_batch: parseOptInt(e.target.value) || 256 }));
    $("settingsThinkingSelect").addEventListener("change", (e) => {
      if (state.modelSettings) state.modelSettings.thinking_mode = e.target.value;
      updateImpactBadges();
    });
    $("resetTempBtn").addEventListener("click", () => {
      const r = $("settingsTempRange"); r.dataset.isDefault = "true"; r.value = 0.7; $("tempValueLabel").textContent = "Default";
      ["settingsTopP", "settingsTopK", "settingsRepeat", "settingsNumPredict"].forEach((id) => ($(id).value = ""));
      updateImpactBadges({ ...getEffectiveParams(), temperature: 0.7 });
    });
    $("saveSettingsBtn").addEventListener("click", saveModelSettingsFromDrawer);

    // Integrations Modal
    $("openIntegrationsBtn").addEventListener("click", () => openIntegrationsModal("apps"));
    $("mailProviderSelect")?.addEventListener("change", (e) => {
      const p = _mailPresets[e.target.value];
      if (!p) return;
      if ($("mailImapHost")) $("mailImapHost").value = p.imap_host || "";
      if ($("mailImapPort")) $("mailImapPort").value = p.imap_port || 993;
      if ($("mailSmtpHost")) $("mailSmtpHost").value = p.smtp_host || "";
      if ($("mailSmtpPort")) $("mailSmtpPort").value = p.smtp_port || 587;
    });
    $("saveMailAccountBtn")?.addEventListener("click", async () => {
      const email = ($("mailEmailInput")?.value || "").trim();
      const password = ($("mailPasswordInput")?.value || "").trim();
      if (!email || !password) { toast("Enter your email address and App Password.", "error"); return; }
      const btn = $("saveMailAccountBtn");
      btn.disabled = true; btn.textContent = "Testing & Linking…";
      try {
        const res = await api("/api/mail/accounts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider: $("mailProviderSelect")?.value || "hotmail",
            label: ($("mailLabelInput")?.value || "").trim() || email,
            email,
            password,
            imap_host: ($("mailImapHost")?.value || "").trim(),
            imap_port: parseInt($("mailImapPort")?.value || "993", 10),
            smtp_host: ($("mailSmtpHost")?.value || "").trim(),
            smtp_port: parseInt($("mailSmtpPort")?.value || "587", 10),
            test_after_save: true,
          }),
        });
        $("mailPasswordInput").value = "";
        if (res.test?.ok) toast(res.test.message, "success");
        else toast(`Saved, but connection check returned: ${res.test?.error || "check App Password"}`, "error");
        refreshMailAccounts();
      } catch (err) { toast(`Save failed: ${err.message}`, "error"); }
      finally { btn.disabled = false; btn.textContent = "Test & Link Email Account"; }
    });
    $("scanAllMailSubsBtn")?.addEventListener("click", () => {
      closeIntegrationsModal();
      sendMessage("Scan ALL of my linked email accounts for unnecessary subscriptions, newsletters, and promotional clutter. Group them by account and sender with counts and unsubscribe links, then ask which ones I want cleaned up.");
    });
    initThemedSelectPopovers();
    $("openCadLabQuickBtn")?.addEventListener("click", openCadLabDirect);
    $("cadQuickGoBtn")?.addEventListener("click", startGuided3dDesign);
    const resizeCadInput = () => {
      const el = $("cadQuickInput");
      if (!el) return;
      el.style.height = "auto";
      el.style.height = `${Math.min(el.scrollHeight, 130)}px`;
    };
    $("cadQuickInput")?.addEventListener("input", resizeCadInput);
    $("cadQuickInput")?.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); startGuided3dDesign(); }
    });
    $("rescanAppsBtn")?.addEventListener("click", async () => { toast("Rescanning Fedora apps…"); await refreshIntegrationsStatus(true); toast("App catalog refreshed!", "success"); });
    $("desktopAppSearch")?.addEventListener("input", (e) => renderAllDesktopApps(e.target.value));
    $("geminiCloudKeySaveBtn")?.addEventListener("click", async () => {
      try {
        const r = await api("/api/advisor/key", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ api_key: $("geminiCloudKeyInput").value.trim() }),
        });
        $("geminiCloudKeyInput").value = "";
        toast(r.has_gemini_key ? "Gemini API key saved! Cloud Gemini & Gemma ↔ Gemini bridge are ready." : "Gemini API key cleared.", "success");
        await refreshModels(true, false);
        if (state.currentModel) await loadModelCapabilities(state.currentModel, false);
      } catch (err) { toast(`Could not save key: ${err.message}`, "error"); }
    });
    $("geminiSyncInboxBtn")?.addEventListener("click", async () => {
      try {
        const r = await api("/api/gemini-link/sync-inbox", { method: "POST" });
        const n = (r.newly_imported || []).length;
        toast(n ? `Imported ${n} new file(s) from Gemini_Inbox!` : "Gemini_Inbox is up to date.", "success");
        await refreshGeminiVault($("geminiVaultSearch")?.value || "");
      } catch (err) { toast(`Sync failed: ${err.message}`, "error"); }
    });
    $("geminiImportUrlBtn")?.addEventListener("click", async () => {
      const url = $("geminiShareUrlInput").value.trim();
      if (!url) { toast("Paste a Gemini share link first.", "error"); return; }
      try {
        await api("/api/gemini-link/import-url", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url }) });
        $("geminiShareUrlInput").value = "";
        toast("Imported Gemini share link into Vault!", "success");
        await refreshGeminiVault();
      } catch (err) { toast(err.message, "error"); }
    });
    $("geminiImportTextBtn")?.addEventListener("click", async () => {
      const content = $("geminiPasteContent").value.trim();
      if (!content) { toast("Paste Gemini chat text first.", "error"); return; }
      try {
        await api("/api/gemini-link/import-text", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: $("geminiPasteTitle").value.trim(), content }),
        });
        $("geminiPasteTitle").value = ""; $("geminiPasteContent").value = "";
        toast("Saved to Gemini Vault!", "success");
        await refreshGeminiVault();
      } catch (err) { toast(err.message, "error"); }
    });
    $("geminiImportFileBtn")?.addEventListener("click", () => $("geminiFileInput").click());
    $("geminiFileInput")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0]; if (!file) return;
      const form = new FormData(); form.append("file", file);
      try {
        await api("/api/gemini-link/import-file", { method: "POST", body: form });
        toast(`Imported ${file.name} into Gemini Vault!`, "success");
        await refreshGeminiVault();
      } catch (err) { toast(`Import failed: ${err.message}`, "error"); }
      e.target.value = "";
    });
    $("geminiLoadDocsBtn")?.addEventListener("click", async () => {
      const box = $("geminiDriveDocsList");
      box.classList.remove("hidden");
      box.innerHTML = '<div class="muted" style="padding:8px;">Loading Google Docs from Drive…</div>';
      try {
        const res = await api("/api/gemini-link/drive-docs");
        const docs = res.docs || [];
        box.innerHTML = "";
        if (!docs.length) {
          box.innerHTML = '<div class="muted" style="padding:8px;">No Google Docs found (connect Google Workspace tab first, then use Gemini\x27s "Export to Docs").</div>';
          return;
        }
        docs.forEach((d) => {
          const row = document.createElement("div"); row.className = "all-app-row";
          row.innerHTML = `<span><strong>${escapeHtml(d.name)}</strong> <span class="muted">${escapeHtml((d.modifiedTime || "").slice(0, 10))}</span></span><button class="tiny-btn">Import</button>`;
          row.querySelector("button").addEventListener("click", async () => {
            try {
              await api("/api/gemini-link/import-doc", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ doc_id: d.id, title: d.name }) });
              toast(`Imported "${d.name}" into Gemini Vault!`, "success");
              await refreshGeminiVault();
            } catch (err) { toast(`Doc import failed: ${err.message}`, "error"); }
          });
          box.appendChild(row);
        });
      } catch (err) { box.innerHTML = `<div class="muted" style="padding:8px;">${escapeHtml(err.message)}</div>`; }
    });
    $("geminiVaultSearch")?.addEventListener("input", (e) => refreshGeminiVault(e.target.value));
    $("closeIntegrationsBtn").addEventListener("click", closeIntegrationsModal);
    $("integrationsBackdrop").addEventListener("click", (e) => { if (e.target === $("integrationsBackdrop")) closeIntegrationsModal(); });
    $("integrationsTabs").querySelectorAll(".tab-btn").forEach((btn) => btn.addEventListener("click", () => {
      switchIntegrationsTab(btn.dataset.itab);
    }));
    $("appsFilterInput")?.addEventListener("input", () => renderCuratedApps());
    $("appsCatPills")?.querySelectorAll("button[data-appcat]").forEach((btn) => btn.addEventListener("click", () => {
      _activeAppCategory = btn.dataset.appcat || "All";
      $("appsCatPills").querySelectorAll("button[data-appcat]").forEach((b) => b.classList.toggle("active", b === btn));
      renderCuratedApps();
    }));
    $("uploadGoogleCredsBtn").addEventListener("click", () => $("googleCredsInput").click());
    $("googleCredsInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0]; if (!file) return;
      const form = new FormData(); form.append("file", file);
      try { await api("/api/integrations/google/credentials", { method: "POST", body: form }); toast("Saved credentials.json!", "success"); await refreshIntegrationsStatus(); }
      catch (err) { toast(`Upload failed: ${err.message}`, "error"); }
      e.target.value = "";
    });
    $("connectGoogleBtn").addEventListener("click", async () => {
      toast("Opening Google OAuth sign-in…");
      try { await api("/api/integrations/google/connect", { method: "POST" }); toast("Google Workspace connected!", "success"); await refreshIntegrationsStatus(); }
      catch (err) { toast(`OAuth failed: ${err.message}`, "error"); }
    });
    $("disconnectGoogleBtn").addEventListener("click", async () => { await api("/api/integrations/google/disconnect", { method: "POST" }); toast("Disconnected Google Workspace."); await refreshIntegrationsStatus(); });
    $("refreshAllKeysBtn")?.addEventListener("click", async () => {
      const btn = $("refreshAllKeysBtn");
      if (btn) { btn.disabled = true; btn.textContent = "Checking…"; }
      try {
        const data = await api("/api/keys/vault");
        const keys = data.keys || [];
        for (const k of keys) {
          await api(`/api/keys/vault/${encodeURIComponent(k.source)}/${encodeURIComponent(k.id)}/refresh`, { method: "POST" }).catch(() => {});
        }
        await refreshSavedKeysVault();
        toast(keys.length ? `Verified & refreshed ${keys.length} saved key(s)!` : "No saved keys to refresh yet.", "success");
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = "🔄 Refresh All"; }
      }
    });
    $("gamingProviderSelect")?.addEventListener("change", syncGamingProviderForm);
    $("gamingGetKeyBtn")?.addEventListener("click", () => {
      const pid = $("gamingProviderSelect")?.value;
      const p = _gamingProvidersCache.find((x) => x.id === pid);
      if (p?.key_url) window.open(p.key_url, "_blank", "noopener,noreferrer");
    });
    $("gamingPasteKeyBtn")?.addEventListener("click", async () => {
      try {
        const txt = (await navigator.clipboard.readText() || "").trim();
        if (txt && $("gamingKeyInput")) { $("gamingKeyInput").value = txt; toast("Pasted key from clipboard!", "success"); }
        else toast("Clipboard is empty.");
      } catch (_) { toast("Press Ctrl+V inside the API Key box to paste."); }
    });
    $("saveGamingServiceBtn")?.addEventListener("click", async () => {
      const provider_id = $("gamingProviderSelect")?.value || "steam";
      const api_key = $("gamingKeyInput")?.value || "";
      const secondary = $("gamingSecInput")?.value || "";
      try {
        const r = await api("/api/gaming/services", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ provider_id, api_key, secondary }),
        });
        toast(r.message || "Service linked!", "success");
        if ($("gamingKeyInput")) $("gamingKeyInput").value = "";
        await Promise.all([refreshGamingStatus(), refreshSavedKeysVault()]);
      } catch (err) { toast(`Could not link service: ${err.message}`, "error"); }
    });
    $("customApiPresetSelect")?.addEventListener("change", applyCustomApiPreset);
    $("customApiAuthSelect")?.addEventListener("change", syncCustomApiAuthVisibility);
    $("customApiGetKeyBtn")?.addEventListener("click", () => {
      const u = $("customApiPortalInput")?.value;
      if (u) window.open(u, "_blank", "noopener,noreferrer");
    });
    $("customApiPasteKeyBtn")?.addEventListener("click", async () => {
      try {
        const txt = (await navigator.clipboard.readText() || "").trim();
        if (txt && $("customApiKeyInput")) { $("customApiKeyInput").value = txt; toast("Pasted API key!", "success"); }
        else toast("Clipboard is empty.");
      } catch (_) { toast("Press Ctrl+V inside the API Key box to paste."); }
    });
    $("saveCustomApiBtn")?.addEventListener("click", async () => {
      const name = $("customApiNameInput")?.value || "";
      const base_url = $("customApiBaseInput")?.value || "";
      const api_key = $("customApiKeyInput")?.value || "";
      const auth_type = $("customApiAuthSelect")?.value || "bearer";
      const header_name = $("customApiHeaderInput")?.value || "X-API-Key";
      const key_url = $("customApiPortalInput")?.value || "";
      try {
        const r = await api("/api/gaming/custom-apis", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, base_url, api_key, auth_type, header_name, key_url }),
        });
        toast(`Saved custom API: ${r.name}`, "success");
        ["customApiNameInput", "customApiBaseInput", "customApiKeyInput", "customApiPortalInput"].forEach((id) => { if ($(id)) $(id).value = ""; });
        await Promise.all([refreshGamingStatus(), refreshSavedKeysVault()]);
      } catch (err) { toast(`Save failed: ${err.message}`, "error"); }
    });
    $("startCadJobBtn").addEventListener("click", async () => {
      if (!state.currentModel) { toast("Select a Gemma model first.", "error"); return; }
      const brief = $("cadJobBrief").value.trim(); if (!brief) { toast("Enter a 3D design brief first.", "error"); return; }
      try {
        await api("/api/cad/jobs", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ project_name: $("cadJobName").value.trim() || "gemma_3d_design", brief, model: state.currentModel, software: $("cadJobSoftware").value, max_iterations: parseInt($("cadJobIters").value, 10) || 10 }),
        });
        toast("Autonomous 3D design run started!", "success"); $("cadJobBrief").value = ""; await refreshCadJobs();
      } catch (err) { toast(`Could not start design run: ${err.message}`, "error"); }
    });

    // Unload & Models Modal
    $("unloadModelBtn").addEventListener("click", async () => {
      if (!state.currentModel) return;
      try { await api(`/api/models/${encodeURIComponent(state.currentModel)}/unload`, { method: "POST" }); toast(`Unloaded ${state.currentModel} from RAM`, "success"); refreshModels(true, false); }
      catch (err) { toast(`Unload failed: ${err.message}`, "error"); }
    });
    $("openModelsBtn").addEventListener("click", openModelsModal);
    $("closeModelsBtn").addEventListener("click", () => $("modelsBackdrop").classList.add("hidden"));
    $("modelsBackdrop").addEventListener("click", (e) => { if (e.target === $("modelsBackdrop")) $("modelsBackdrop").classList.add("hidden"); });
    $("modelsBackdrop").querySelectorAll(".tab-btn").forEach((btn) => btn.addEventListener("click", () => {
      $("modelsBackdrop").querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      ["catalog", "installed", "create"].forEach((t) => $(`${t}Tab`).classList.toggle("hidden", btn.dataset.tab !== t));
    }));
    $("customPullBtn").addEventListener("click", () => pullGemmaModel($("customGemmaTag").value));

    // Model Advisor events
    $("advisorGoBtn").addEventListener("click", runModelAdvisor);
    $("advisorInput").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); runModelAdvisor(); } });
    $("advisorVoiceBtn").addEventListener("click", () => {
      if (state.isRecording) stopGoogleVoice();
      else startGoogleVoice("advisorInput", runModelAdvisor);
    });
    $("advisorKeyToggleBtn").addEventListener("click", () => $("advisorKeyRow").classList.toggle("hidden"));
    $("advisorKeySaveBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/advisor/key", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ api_key: $("advisorKeyInput").value }),
        });
        $("advisorKeyRow").classList.add("hidden");
        $("advisorKeyInput").value = "";
        toast(res.has_gemini_key ? `Gemini Advisor enabled (${res.gemini_model})` : "Cleared Gemini key (using Local Smart Advisor)", "success");
      } catch (err) { toast(`Could not save key: ${err.message}`, "error"); }
    });

    // Composer & Global Shortcuts
    let searchTimer = null;
    $("historySearch").addEventListener("input", (e) => { clearTimeout(searchTimer); searchTimer = setTimeout(() => refreshConversations(e.target.value), 180); });
    renderHomeShortcuts();

    const ta = $("promptInput");
    ta.addEventListener("input", () => { autoResizeTextarea(); updateSlashPopover(); });
    ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); } });
    ta.addEventListener("paste", (e) => {
      const imgs = Array.from(e.clipboardData?.items || []).filter((it) => it.type.startsWith("image/")).map((it) => it.getAsFile());
      if (imgs.length) handleAttachFiles(imgs);
    });
    $("sendBtn").addEventListener("click", () => sendMessage());
    $("stopBtn")?.addEventListener("click", () => stopActiveGeneration());
    $("attachImageBtn").addEventListener("click", () => $("attachFileInput").click());
    $("attachFileInput").addEventListener("change", (e) => { handleAttachFiles(e.target.files); e.target.value = ""; });
    $("composerBox").addEventListener("dragover", (e) => e.preventDefault());
    $("composerBox").addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer?.files?.length) handleAttachFiles(e.dataTransfer.files); });
    $("voiceBtn").addEventListener("click", () => (state.isRecording ? stopGoogleVoice() : startGoogleVoice()));
    $("composerAgentToggle")?.querySelectorAll(".agent-seg").forEach((btn) => btn.addEventListener("click", () => setAgentMode(btn.dataset.mode)));
    $("stopVoiceBtn").addEventListener("click", stopGoogleVoice);

    document.addEventListener("keydown", (e) => {
      if (e.altKey && e.key.toLowerCase() === "v") { e.preventDefault(); state.isRecording ? stopGoogleVoice() : startGoogleVoice(); }
      else if (e.altKey && e.key.toLowerCase() === "t") { e.preventDefault(); toggleTuneBar(); }
      else if (e.altKey && e.key.toLowerCase() === "z") { e.preventDefault(); toggleZenMode(); }
      else if (e.ctrlKey && e.key.toLowerCase() === "k") { e.preventDefault(); openCmdPalette(); }
      else if (e.ctrlKey && e.key.toLowerCase() === "n") { e.preventDefault(); startNewChatUI(); }
      else if (e.key === "F1") { e.preventDefault(); openHelpModal("start"); }
      else if (e.key === "Escape") {
        if (state.isRecording) stopGoogleVoice();
        else if (state.isStreaming) stopActiveGeneration();
        else {
          $("settingsBackdrop").classList.add("hidden");
          $("modelsBackdrop").classList.add("hidden");
          $("helpBackdrop")?.classList.add("hidden");
          $("compareBackdrop")?.classList.add("hidden");
          $("pinsBackdrop")?.classList.add("hidden");
          $("boostPopover")?.classList.add("hidden");
          closeIntegrationsModal();
          $("liveTuneBar").classList.add("hidden");
          $("quickTuneBtn").classList.remove("active");
        }
      }
    });

    $("messagesContainer").addEventListener("click", async (e) => {
      const copyBtn = e.target.closest(".copy-code-btn");
      if (copyBtn) {
        navigator.clipboard.writeText(decodeURIComponent(copyBtn.dataset.code || ""));
        copyBtn.textContent = "Copied!"; setTimeout(() => (copyBtn.textContent = "Copy"), 1400);
        return;
      }
      const saveBtn = e.target.closest(".save-code-btn");
      if (saveBtn) {
        const ext = ({ python: "py", py: "py", bash: "sh", sh: "sh", javascript: "js", js: "js", html: "html", css: "css", json: "json", openscad: "scad", scad: "scad" })[(saveBtn.dataset.lang || "").toLowerCase()] || "txt";
        const fname = prompt("Save snippet to ~/Workspace/Gemma_Snippets/ as:", `gemma_${Date.now().toString().slice(-4)}.${ext}`);
        if (!fname) return;
        try {
          const r = await api("/api/workspace/save-code", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ filename: fname, code: decodeURIComponent(saveBtn.dataset.code || "") }) });
          toast(`Saved to ${r.saved_path}`, "success");
        } catch (err) { toast(`Save failed: ${err.message}`, "error"); }
        return;
      }
      const cadBtn = e.target.closest(".run-cad-btn");
      if (cadBtn) {
        toast("Running macro headlessly in FreeCAD…");
        try {
          const r = await api("/api/workspace/save-code", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ filename: `freecad_${Date.now().toString().slice(-4)}.py`, code: decodeURIComponent(cadBtn.dataset.code || ""), run_in_freecad: true }) });
          toast(`FreeCAD finished! Saved to ${r.saved_path}`, "success");
        } catch (err) { toast(`FreeCAD run failed: ${err.message}`, "error"); }
      }
    });
  }

  async function init() {
    setTheme(localStorage.getItem("gemma_theme") || "obsidian");
    initOsThemeAutoDetect();
    applyWorkspacePrefs();
    wireEvents();
    const [, toolsRes] = await Promise.all([refreshHealth(), api("/api/tools").catch(() => ({ tools: [] })), refreshConversations()]);
    state.tools = toolsRes.tools || [];
    // v8.8.3: Immediately sync version badges from backend & auto-refresh cloud Gemini model list
    try {
      const _vCfg = await api("/api/system/updates/config").catch(() => null);
      if (_vCfg && _vCfg.current_version) {
        if ($("updateCurrentVer")) $("updateCurrentVer").textContent = `v${_vCfg.current_version}`;
        if ($("appHeaderVersion")) $("appHeaderVersion").textContent = `v${_vCfg.current_version}`;
        document.title = `Gemma Studio v${_vCfg.current_version}`;
      }
    } catch (_) {}
    await refreshModels(true, false);
    // Non-blocking auto-refresh of live Cloud Gemini models on launch (manual button still works)
    api("/api/gemini/models/refresh", { method: "POST" })
      .then((res) => { if (res && res.ok) refreshModels(true, false); })
      .catch(() => {});
    // Zero background polling while running models; all refreshes run once at startup or on explicit user action.
  }

  init();

  // ---- v5.8.0 Smart Auto-Escalate & Long-Term Memory ----
  state.smartPrefs = { auto_escalate_mode: "light", auto_escalate_model: "gemini:gemini-3.5-flash-lite", memory_enabled: true, memory_auto_capture: true, has_gemini_key: false, memory_count: 0 };

  function renderSmartPrefsUI() {
    const sp = state.smartPrefs || {};
    const rawMode = sp.auto_escalate_mode || "light";
    const mode = ({ strict: "light", relaxed: "high" }[rawMode]) || rawMode;
    const modesArr = ["off", "light", "balanced", "high"];
    const lvlIdx = Math.max(0, modesArr.indexOf(mode));
    const labels = { off: "✦ Auto · Off", light: "✦ Auto · Light", balanced: "✦ Auto · Balanced", high: "✦ Auto · High" };
    const badges = { off: "L0 · Off", light: "L1 · Light", balanced: "L2 · Balanced", high: "L3 · High" };
    if ($("autoEscalateLabel")) $("autoEscalateLabel").textContent = labels[mode] || "✦ Auto · Light";
    if ($("autoEscalateBadge")) $("autoEscalateBadge").textContent = badges[mode] || "L1 · Light";
    if ($("autoEscalateSlider")) $("autoEscalateSlider").value = String(lvlIdx);
    if ($("autoEscalateDot")) {
      $("autoEscalateDot").style.background = mode === "off" ? "var(--muted)" : (sp.has_gemini_key ? "var(--accent)" : "var(--amber, #f59e0b)");
    }
    if ($("autoEscalateTargetSelect") && sp.auto_escalate_model) {
      $("autoEscalateTargetSelect").value = sp.auto_escalate_model;
    }
    document.querySelectorAll("[data-esc-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-esc-mode") === mode);
    });
    if ($("autoEscalateKeyHint")) {
      $("autoEscalateKeyHint").textContent = sp.has_gemini_key
        ? 'Gemini API key ready · Say "stay local" in any prompt to override.'
        : "Add a Gemini API key in Accounts & Cloud to activate Auto-Escalate.";
    }
    if ($("sidebarMemCount")) $("sidebarMemCount").textContent = String(sp.memory_count ?? 0);
    if ($("memEnabledToggle")) $("memEnabledToggle").checked = Boolean(sp.memory_enabled ?? true);
    if ($("memAutoCaptureToggle")) $("memAutoCaptureToggle").checked = Boolean(sp.memory_auto_capture ?? true);
  }

  async function refreshSmartPrefs() {
    try {
      const d = await api("/api/prefs/smart");
      state.smartPrefs = d;
      renderSmartPrefsUI();
    } catch (_) {}
  }

  async function updateSmartPrefs(patch) {
    try {
      const d = await api("/api/prefs/smart", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      state.smartPrefs = d;
      renderSmartPrefsUI();
      return true;
    } catch (e) {
      toast(`Could not save setting: ${e.message}`, "error");
      return false;
    }
  }

  async function loadMemoriesUI(search = "") {
    const list = $("memoryList");
    if (!list) return;
    try {
      const d = await api(`/api/memories?q=${encodeURIComponent(search)}`);
      const items = d.memories || [];
      if ($("memModalCount")) $("memModalCount").textContent = `${items.length} memor${items.length === 1 ? "y" : "ies"}`;
      if ($("sidebarMemCount") && !search) $("sidebarMemCount").textContent = String(items.length);
      if (!items.length) {
        list.innerHTML = `<div class="muted" style="text-align:center;padding:24px 10px;font-size:13px;">No saved memories yet. Add one above or tell a capable model <em>"Remember that…"</em> in chat.</div>`;
        return;
      }
      list.innerHTML = items.map((m) => `
        <div class="memory-row ${m.pinned ? "pinned" : ""}" data-mem-id="${escapeHtml(m.id)}">
          <div style="flex:1;min-width:0;">
            <div><span class="memory-cat-badge">${escapeHtml(m.category)}</span>${m.pinned ? '<span style="font-size:11px;color:var(--accent);font-weight:600;">★ Pinned</span>' : ''}</div>
            <div style="margin-top:4px;font-size:13px;line-height:1.45;">${escapeHtml(m.content)}</div>
          </div>
          <div class="memory-row-actions">
            <button type="button" class="icon-btn small mem-pin-btn" title="${m.pinned ? "Unpin" : "Pin always-on"}">${m.pinned ? "★" : "☆"}</button>
            <button type="button" class="icon-btn small mem-del-btn" title="Delete memory">&times;</button>
          </div>
        </div>
      `).join("");
      list.querySelectorAll(".memory-row").forEach((row) => {
        const id = row.getAttribute("data-mem-id");
        const isPinned = row.classList.contains("pinned");
        row.querySelector(".mem-pin-btn")?.addEventListener("click", async () => {
          await api(`/api/memories/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify({ pinned: !isPinned }) });
          loadMemoriesUI($("memSearchInput")?.value || "");
        });
        row.querySelector(".mem-del-btn")?.addEventListener("click", async () => {
          await api(`/api/memories/${encodeURIComponent(id)}`, { method: "DELETE" });
          loadMemoriesUI($("memSearchInput")?.value || "");
          refreshSmartPrefs();
        });
      });
    } catch (e) {
      list.innerHTML = `<div class="muted" style="color:var(--red);">Failed to load memories: ${escapeHtml(e.message)}</div>`;
    }
  }

  // Wire Auto-Escalate Popover
  $("autoEscalateBtn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    $("boostPopover")?.classList.add("hidden");
    $("autoEscalatePopover")?.classList.toggle("hidden");
  });
  document.addEventListener("click", (e) => {
    const pop = $("autoEscalatePopover");
    if (pop && !pop.classList.contains("hidden") && !pop.contains(e.target) && e.target !== $("autoEscalateBtn")) {
      pop.classList.add("hidden");
    }
  });
  document.querySelectorAll("[data-esc-mode]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const m = btn.getAttribute("data-esc-mode");
      if (await updateSmartPrefs({ auto_escalate_mode: m })) {
        toast(m === "off" ? "Auto-Escalate turned Off (100% local)" : `Auto-Escalate set to ${m}`, "success");
      }
    });
  });
  const _escModes = ["off", "light", "balanced", "high"];
  const _escBadges = { off: "L0 · Off", light: "L1 · Light", balanced: "L2 · Balanced", high: "L3 · High" };
  const _escNames = { off: "Off (100% local)", light: "Light (Minimal Offload)", balanced: "Balanced (Smart Auto)", high: "High (Proactive Offload)" };
  $("autoEscalateSlider")?.addEventListener("input", (e) => {
    const m = _escModes[Number(e.target.value)] || "light";
    if ($("autoEscalateBadge")) $("autoEscalateBadge").textContent = _escBadges[m] || "L1 · Light";
    document.querySelectorAll("[data-esc-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-esc-mode") === m);
    });
  });
  $("autoEscalateSlider")?.addEventListener("change", async (e) => {
    const m = _escModes[Number(e.target.value)] || "light";
    if (await updateSmartPrefs({ auto_escalate_mode: m })) {
      toast(`Auto-Escalate set to ${_escNames[m] || m}`, "success");
    }
  });
  $("autoEscalateTargetSelect")?.addEventListener("change", async (e) => {
    if (await updateSmartPrefs({ auto_escalate_model: e.target.value })) {
      toast("Auto-Escalate target model saved", "success");
    }
  });

  // Wire Long-Term Memory Modal
  $("openMemoryBtn")?.addEventListener("click", () => {
    $("memoryBackdrop")?.classList.remove("hidden");
    refreshSmartPrefs();
    loadMemoriesUI($("memSearchInput")?.value || "");
  });
  $("closeMemoryBtn")?.addEventListener("click", () => $("memoryBackdrop")?.classList.add("hidden"));
  $("memoryBackdrop")?.addEventListener("click", (e) => {
    if (e.target === $("memoryBackdrop")) $("memoryBackdrop").classList.add("hidden");
  });
  $("memEnabledToggle")?.addEventListener("change", (e) => updateSmartPrefs({ memory_enabled: e.target.checked }));
  $("memAutoCaptureToggle")?.addEventListener("change", (e) => updateSmartPrefs({ memory_auto_capture: e.target.checked }));
  $("memAddBtn")?.addEventListener("click", async () => {
    const content = ($("memNewContent")?.value || "").trim();
    if (!content) return;
    await api("/api/memories", {
      method: "POST",
      body: JSON.stringify({
        content,
        category: $("memCategorySelect")?.value || "fact",
        pinned: Boolean($("memNewPinned")?.checked),
      }),
    });
    if ($("memNewContent")) $("memNewContent").value = "";
    if ($("memNewPinned")) $("memNewPinned").checked = false;
    toast("Saved to Long-Term Memory");
    loadMemoriesUI($("memSearchInput")?.value || "");
    refreshSmartPrefs();
  });
  $("memNewContent")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); $("memAddBtn")?.click(); }
  });
  $("memSearchInput")?.addEventListener("input", (e) => loadMemoriesUI(e.target.value));

  refreshSmartPrefs();


  // ---- v6.0.0 Status Chip, On-Demand Folder RAG & Backup Vault ----
  function syncStatusChipSummary() {
    const sum = $("statusChipSummary");
    if (!sum) return;
    const temp = ($("thermalPill")?.textContent || "").trim();
    const ram = ($("liveRamPill")?.textContent || "").trim();
    const parts = [];
    if (temp && !$("thermalPill")?.classList.contains("hidden")) parts.push(temp);
    else if (ram && !$("liveRamPill")?.classList.contains("hidden")) parts.push(ram.replace(/^•\s*/, ""));
    parts.push(String(state.currentModel || "").startsWith("gemini:") ? "Cloud" : "Local");
    sum.textContent = parts.join(" · ") || "Status";
    updatePromptPlaceholder(state.currentModel);
  }

  $("statusChipBtn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    $("boostPopover")?.classList.add("hidden");
    $("autoEscalatePopover")?.classList.add("hidden");
    $("statusChipPopover")?.classList.toggle("hidden");
    syncStatusChipSummary();
  updatePromptPlaceholder(state.currentModel);
  });
  document.addEventListener("click", (e) => {
    const pop = $("statusChipPopover");
    if (pop && !pop.classList.contains("hidden") && !pop.contains(e.target) && e.target !== $("statusChipBtn")) {
      pop.classList.add("hidden");
    }
  });
  syncStatusChipSummary();
  updatePromptPlaceholder(state.currentModel);

  async function loadFoldersUI() {
    const list = $("foldersList");
    try {
      const d = await api("/api/folders");
      const items = d.folders || [];
      if ($("sidebarFolderCount")) $("sidebarFolderCount").textContent = String(items.filter((f) => f.active).length);
      if (!list) return;
      if (!items.length) {
        list.innerHTML = `<div class="muted" style="text-align:center;padding:20px;font-size:13px;">No folders indexed yet. Enter a folder path above and click <strong>Index Folder</strong>.</div>`;
        return;
      }
      list.innerHTML = items.map((f) => `
        <div class="memory-row ${f.active ? "pinned" : ""}" data-fid="${escapeHtml(f.id)}">
          <div style="flex:1;min-width:0;">
            <div><span class="memory-cat-badge">${f.active ? "ACTIVE" : "PAUSED"}</span><strong>${escapeHtml(f.name)}</strong> <span class="muted" style="font-size:11px;">(${f.files_count} files · ${f.chunks_count} chunks)</span></div>
            <div class="muted" style="font-size:11.5px;margin-top:3px;word-break:break-all;">${escapeHtml(f.path)} · indexed ${escapeHtml(f.indexed_at || "")}</div>
          </div>
          <div class="memory-row-actions">
            <button type="button" class="tiny-btn fld-toggle-btn">${f.active ? "Pause" : "Enable"}</button>
            <button type="button" class="tiny-btn fld-reindex-btn" title="Re-index folder">↻</button>
            <button type="button" class="icon-btn small fld-del-btn" title="Remove">&times;</button>
          </div>
        </div>
      `).join("");
      list.querySelectorAll(".memory-row").forEach((row) => {
        const fid = row.getAttribute("data-fid");
        const item = items.find((x) => x.id === fid);
        row.querySelector(".fld-toggle-btn")?.addEventListener("click", async () => {
          await api(`/api/folders/${encodeURIComponent(fid)}`, { method: "PATCH", body: JSON.stringify({ active: !item.active }) });
          loadFoldersUI();
        });
        row.querySelector(".fld-reindex-btn")?.addEventListener("click", async () => {
          toast(`Re-indexing ${item.name}…`);
          await api("/api/folders/index", { method: "POST", body: JSON.stringify({ path: item.path }) });
          toast(`Re-indexed ${item.name}`);
          loadFoldersUI();
        });
        row.querySelector(".fld-del-btn")?.addEventListener("click", async () => {
          await api(`/api/folders/${encodeURIComponent(fid)}`, { method: "DELETE" });
          loadFoldersUI();
        });
      });
    } catch (_) {}
  }

  $("openFoldersBtn")?.addEventListener("click", () => {
    $("foldersBackdrop")?.classList.remove("hidden");
    loadFoldersUI();
  });
  $("closeFoldersBtn")?.addEventListener("click", () => $("foldersBackdrop")?.classList.add("hidden"));
  $("foldersBackdrop")?.addEventListener("click", (e) => { if (e.target === $("foldersBackdrop")) $("foldersBackdrop").classList.add("hidden"); });
  $("folderIndexBtn")?.addEventListener("click", async () => {
    const p = ($("folderPathInput")?.value || "").trim();
    if (!p) return;
    const btn = $("folderIndexBtn");
    btn.disabled = true; btn.textContent = "Indexing…";
    try {
      const r = await api("/api/folders/index", { method: "POST", body: JSON.stringify({ path: p }) });
      if ($("folderPathInput")) $("folderPathInput").value = "";
      toast(`Indexed ${r.folder.files_count} files in ${r.folder.name}`);
      loadFoldersUI();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      btn.disabled = false; btn.textContent = "Index Folder";
    }
  });

  // Backup & Restore UI
  $("openBackupBtn")?.addEventListener("click", () => $("backupBackdrop")?.classList.remove("hidden"));
  $("closeBackupBtn")?.addEventListener("click", () => $("backupBackdrop")?.classList.add("hidden"));
  $("backupBackdrop")?.addEventListener("click", (e) => { if (e.target === $("backupBackdrop")) $("backupBackdrop").classList.add("hidden"); });
  $("backupDownloadBtn")?.addEventListener("click", () => {
    window.location.href = "/api/backup/download";
    if ($("backupStatusText")) $("backupStatusText").textContent = "Downloading backup ZIP…";
  });
  $("backupSyncthingBtn")?.addEventListener("click", async () => {
    try {
      const r = await api("/api/backup/syncthing", { method: "POST" });
      if ($("backupStatusText")) $("backupStatusText").textContent = `Saved ${r.filename} (${r.size_kb} KB) to ${r.path}`;
      toast("Backup saved to SyncThing folder");
    } catch (e) { toast(e.message, "error"); }
  });
  $("backupDriveBtn")?.addEventListener("click", async () => {
    try {
      if ($("backupStatusText")) $("backupStatusText").textContent = "Uploading snapshot to Google Drive…";
      const r = await api("/api/backup/drive", { method: "POST" });
      if ($("backupStatusText")) $("backupStatusText").textContent = `Uploaded ${r.filename} (${r.size_kb} KB) to Google Drive → Gemma_Studio_Backups`;
      toast("Backup uploaded to Google Drive");
    } catch (e) {
      if ($("backupStatusText")) $("backupStatusText").textContent = e.message;
      toast(e.message, "error");
    }
  });
  $("backupRestoreBtn")?.addEventListener("click", async () => {
    const file = $("backupRestoreFile")?.files?.[0];
    if (!file) { toast("Choose a Gemma Studio backup .zip first", "error"); return; }
    const fd = new FormData();
    fd.append("file", file);
    try {
      const resp = await fetch("/api/backup/restore", { method: "POST", body: fd });
      const d = await resp.json();
      if (!resp.ok) throw new Error(d.detail || "Restore failed");
      toast(`Restored ${d.restored.length} item(s) — reloading…`);
      setTimeout(() => location.reload(), 900);
    } catch (e) { toast(e.message, "error"); }
  });

  loadFoldersUI();


  // ---- v6.2.1 Tips & Shortcuts Quick-Access Modal ----
  $("openTipsBtn")?.addEventListener("click", () => $("tipsBackdrop")?.classList.remove("hidden"));
  $("closeTipsBtn")?.addEventListener("click", () => $("tipsBackdrop")?.classList.add("hidden"));
  $("tipsBackdrop")?.addEventListener("click", (e) => { if (e.target === $("tipsBackdrop")) $("tipsBackdrop").classList.add("hidden"); });

})();


// ── Compute Mesh v7.0 UI Controller ─────────────────────────────────────────
(function initComputeMeshUI() {
  const btn = document.getElementById('meshBtn');
  const pop = document.getElementById('meshPopover');
  const dot = document.getElementById('meshDot');
  const btnLabel = document.getElementById('meshBtnLabel');
  const badge = document.getElementById('meshStatusBadge');
  const nodeList = document.getElementById('meshNodeList');
  const scanBtn = document.getElementById('meshScanBtn');
  const addToggle = document.getElementById('meshAddToggleBtn');
  const addForm = document.getElementById('meshAddForm');
  const addSave = document.getElementById('meshAddSaveBtn');
  const poolBox = document.getElementById('meshPoolControls');
  const poolPath = document.getElementById('meshPoolPath');
  const poolBtn = document.getElementById('meshPoolToggleBtn');
  const maxTemp = document.getElementById('meshMaxTemp');
  const minBatt = document.getElementById('meshMinBatt');
  if (!btn || !pop) return;

  let meshState = null;

  function renderMesh(data) {
    meshState = data;
    const cfg = data.config || {};
    const sum = data.summary || {};
    const mode = cfg.mode || 'off';
    const online = sum.healthy_enabled || 0;

    pop.querySelectorAll('.mesh-mode-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.meshMode === mode);
    });
    if (poolBox) poolBox.classList.toggle('hidden', mode !== 'pool' && mode !== 'auto');
    if (poolPath && cfg.pool_model_path != null) poolPath.value = cfg.pool_model_path;
    if (poolBtn) poolBtn.textContent = sum.rpc_pool_running ? 'Stop Pool' : 'Start Pool';
    if (maxTemp && cfg.max_temp_c) maxTemp.value = cfg.max_temp_c;
    if (minBatt && cfg.min_battery_pct) minBatt.value = cfg.min_battery_pct;

    const hintEl = document.getElementById('meshModeHint');
    if (mode === 'off') {
      btnLabel.textContent = 'Mesh · Off';
      badge.textContent = 'Local Only';
      dot.classList.remove('active');
      if (hintEl) hintEl.textContent = 'Local Only — runs strictly on this computer with zero network scanning.';
    } else if (mode === 'auto') {
      btnLabel.textContent = `Mesh · Auto (${online})`;
      badge.textContent = online ? `Smart · ${sum.pooled_free_gb || 0} GB` : 'Auto (Standby)';
      dot.classList.toggle('active', online > 0);
      if (hintEl) hintEl.textContent = 'Smart Auto — uses Fast Offload when one node fits the model, or auto-starts Big Brain Pool (RPC) for 27B+ models.';
    } else if (mode === 'offload') {
      btnLabel.textContent = `Mesh · Offload (${online})`;
      badge.textContent = online ? `${online} Ready` : 'No Nodes';
      dot.classList.toggle('active', online > 0);
      if (hintEl) hintEl.textContent = 'Fast Offload — routes full model to your fastest or pinned USB/LAN node.';
    } else {
      btnLabel.textContent = `Mesh · Pool (${sum.pooled_free_gb || 0} GB)`;
      badge.textContent = sum.rpc_pool_running ? 'RPC Active' : 'RPC Standby';
      dot.classList.toggle('active', !!sum.rpc_pool_running);
      if (hintEl) hintEl.textContent = 'Big Brain Pool — splits layers across all enabled nodes via llama.cpp RPC.';
    }

    const nodes = data.nodes || [];
    if (!nodes.length) {
      nodeList.innerHTML = '<div class="muted" style="font-size:11px;">No nodes found yet. Plug in an Android/Linux device via USB-C or run Launch-Node on another PC.</div>';
      return;
    }
    nodeList.innerHTML = nodes.map(n => {
      const ramTxt = n.ram_total_gb ? `${n.ram_free_gb}/${n.ram_total_gb} GB free` : 'RAM --';
      const tempTxt = n.temp_c != null ? `${n.temp_c}°C` : '';
      const battTxt = n.battery_pct != null ? `${n.battery_pct}%${n.charging ? '⚡' : ''}` : '';
      const statusColor = n.online && n.healthy ? '#22c55e' : (n.online ? '#f59e0b' : '#94a3b8');
      return `<div class="mesh-node-card">
        <div class="mesh-node-head">
          <label style="display:flex;align-items:center;gap:6px;cursor:pointer;">
            <input type="checkbox" class="mesh-node-chk" data-id="${n.id}" ${n.enabled ? 'checked' : ''} />
            <strong>${n.name}</strong>
          </label>
          <div style="display:flex;gap:4px;align-items:center;">
            <span style="font-size:10px;padding:1px 6px;border-radius:99px;border:1px solid ${statusColor};color:${statusColor};">${n.link_type}</span>
            ${n.role === 'bench' ? `<span style="font-size:10px;padding:1px 6px;border-radius:99px;background:rgba(15,118,110,0.18);color:#14b8a6;font-weight:700;">BENCH NODE</span>` : ''}
            <button type="button" class="compact-btn mesh-pin-btn" data-id="${n.id}" title="Pin as Primary">${n.pinned ? '★' : '☆'}</button>
            ${n.source === 'saved' ? `<button type="button" class="compact-btn mesh-del-btn" data-id="${n.id}" title="Remove">×</button>` : ''}
          </div>
        </div>
        <div class="mesh-node-meta">
          <span>${n.online ? n.health_reason : 'Offline'}</span>
          <span>${ramTxt}</span>
          ${n.measured_tok_s ? `<span style="color:#22c55e;font-weight:700;">${n.measured_tok_s} tok/s</span>` : (n.measured_ttft_ms ? `<span>${n.measured_ttft_ms}ms ping</span>` : '')}
          ${tempTxt ? `<span>${tempTxt}</span>` : ''}
          ${battTxt ? `<span>${battTxt}</span>` : ''}
          ${n.gpu ? `<span>${n.gpu}</span>` : ''}
        </div>
        ${n.online ? `<div style="display:flex;gap:5px;margin-top:6px;flex-wrap:wrap;">
          ${n.role === 'bench' ? `<button type="button" class="compact-btn mesh-live-btn" data-id="${n.id}" title="Pull live hardware telemetry from Bench v4 PC">📡 Live Telemetry</button>` : ''}
          <button type="button" class="compact-btn mesh-bench-btn" data-id="${n.id}" title="Run 30-token speed test">⚡ Test Speed</button>
          <button type="button" class="compact-btn mesh-push-btn" data-id="${n.id}" title="Stream a local .gguf model to this node over USB/LAN">📤 Push .gguf</button>
        </div>` : ''}
      </div>`;
    }).join('');

    nodeList.querySelectorAll('.mesh-node-chk').forEach(chk => {
      chk.addEventListener('change', async () => {
        await fetch(`/api/mesh/nodes/${encodeURIComponent(chk.dataset.id)}/toggle`, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ enabled: chk.checked }),
        });
        loadMesh(false);
      });
    });
    nodeList.querySelectorAll('.mesh-pin-btn').forEach(pb => {
      pb.addEventListener('click', async () => {
        const cur = meshState?.config?.pinned_node_id;
        const nextPin = cur === pb.dataset.id ? '' : pb.dataset.id;
        await fetch('/api/mesh/config', {
          method: 'PUT', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pinned_node_id: nextPin }),
        });
        loadMesh(false);
      });
    });
    nodeList.querySelectorAll('.mesh-del-btn').forEach(db => {
      db.addEventListener('click', async () => {
        await fetch(`/api/mesh/nodes/${encodeURIComponent(db.dataset.id)}`, { method: 'DELETE' });
        loadMesh(true);
      });
    });
    nodeList.querySelectorAll('.mesh-live-btn').forEach(lb => {
      lb.addEventListener('click', async () => {
        lb.disabled = true;
        lb.textContent = 'Reading...';
        try {
          const r = await fetch(`/api/mesh/nodes/${encodeURIComponent(lb.dataset.id)}/bench-live`);
          const res = await r.json();
          if (res.ok && typeof showToast === 'function') {
            const nm = (res.node && res.node.node_name) || lb.dataset.id;
            const st = (res.node && res.node.overall_status) || 'ONLINE';
            showToast(`Bench Live [${nm}]: ${st}`, 'success');
          } else if (typeof showToast === 'function') {
            showToast(res.error || 'Could not pull Bench live telemetry', 'error');
          }
        } catch (e) {}
        lb.disabled = false;
        lb.textContent = '📡 Live Telemetry';
      });
    });
    nodeList.querySelectorAll('.mesh-bench-btn').forEach(bb => {
      bb.addEventListener('click', async () => {
        bb.disabled = true;
        bb.textContent = 'Testing...';
        try {
          const r = await fetch(`/api/mesh/nodes/${encodeURIComponent(bb.dataset.id)}/benchmark`, { method: 'POST' });
          const res = await r.json();
          const _notify = typeof showToast === 'function' ? showToast : (typeof toast === 'function' ? toast : null);
          if (res.ok && _notify) {
            const msg = res.tok_s ? `⚡ ${res.tok_s} tok/s (${res.ttft_ms}ms TTFT)` : `⚡ Link OK (${res.ttft_ms}ms RTT — load a Gemma model on peer for tok/s)`;
            _notify(msg, 'success');
          } else if (_notify) {
            _notify(res.error || 'Speed test failed — check peer connection', 'error');
          }
        } finally {
          loadMesh(false);
        }
      });
    });
    nodeList.querySelectorAll('.mesh-push-btn').forEach(pb => {
      pb.addEventListener('click', async () => {
        const localPath = prompt('Enter full path to a local .gguf model on this PC to stream to this node:', '~/models/gemma-3-4b-it-Q4_K_M.gguf');
        if (!localPath) return;
        pb.disabled = true;
        pb.textContent = 'Pushing...';
        try {
          const r = await fetch(`/api/mesh/nodes/${encodeURIComponent(pb.dataset.id)}/push-model`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ local_path: localPath }),
          });
          const res = await r.json();
          if (typeof showToast === 'function') {
            showToast(res.ok ? `📤 Pushed ${res.filename} (${res.mb_per_sec} MB/s)` : (res.error || 'Push failed'), res.ok ? 'success' : 'error');
          }
        } finally {
          loadMesh(true);
        }
      });
    });
  }

  async function loadMesh(force = false) {
    try {
      const r = await fetch(`/api/mesh/status?force=${force ? 'true' : 'false'}`);
      if (r.ok) renderMesh(await r.json());
    } catch (e) {}
  }

  btn.addEventListener('click', (e) => {
    e.stopPropagation();
    const opening = pop.classList.contains('hidden');
    document.querySelectorAll('.boost-popover').forEach(p => p.classList.add('hidden'));
    if (opening) {
      pop.classList.remove('hidden');
      loadMesh(false);
    }
  });
  pop.addEventListener('click', (e) => e.stopPropagation());

  pop.querySelectorAll('.mesh-mode-btn').forEach(b => {
    b.addEventListener('click', async () => {
      await fetch('/api/mesh/config', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode: b.dataset.meshMode }),
      });
      await loadMesh(b.dataset.meshMode !== 'off');
    });
  });

  if (scanBtn) scanBtn.addEventListener('click', () => loadMesh(true));
  if (addToggle) addToggle.addEventListener('click', () => addForm.classList.toggle('hidden'));
  if (addSave) addSave.addEventListener('click', async () => {
    const name = (document.getElementById('meshAddName')?.value || '').trim();
    const host = (document.getElementById('meshAddHost')?.value || '').trim();
    if (!host) return;
    await fetch('/api/mesh/nodes', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: name || host, host, port: Number(window.__gemmaLastDetectedPort || 8420) }),
    });
    addForm.classList.add('hidden');
    loadMesh(true);
  });

  async function saveGuards() {
    await fetch('/api/mesh/config', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        max_temp_c: parseInt(maxTemp.value, 10) || 82,
        min_battery_pct: parseInt(minBatt.value, 10) || 20,
      }),
    });
    loadMesh(false);
  }
  if (maxTemp) maxTemp.addEventListener('change', saveGuards);
  if (minBatt) minBatt.addEventListener('change', saveGuards);

  if (poolBtn) poolBtn.addEventListener('click', async () => {
    const running = !!meshState?.summary?.rpc_pool_running;
    if (running) {
      await fetch('/api/mesh/pool/stop', { method: 'POST' });
    } else {
      const mp = (poolPath?.value || '').trim();
      await fetch('/api/mesh/config', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pool_model_path: mp }),
      });
      const r = await fetch('/api/mesh/pool/start', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model_path: mp }),
      });
      const res = await r.json();
      if (!res.ok && typeof showToast === 'function') showToast(res.error || 'Could not start pool', 'error');
    }
    loadMesh(false);
  });

  const benchImportBtn = document.getElementById('benchImportBtn');
  if (benchImportBtn) {
    benchImportBtn.addEventListener('click', async () => {
      try {
        const r = await fetch('/api/bench/reports');
        const data = await r.json();
        const reports = data.reports || [];
        let chosenPath = '';
        if (reports.length) {
          const listing = reports.slice(0, 8).map((rp, i) => `${i + 1}. ${rp.name} (${rp.source}, ${rp.size_kb} KB)`).join('\n');
          const pick = prompt(`Gemma Bench reports found on Ventoy USB / Home:\n${listing}\n\nEnter number (1-${Math.min(8, reports.length)}) or paste a full .md path:`, '1');
          if (!pick) return;
          const idx = parseInt(pick, 10);
          chosenPath = (!isNaN(idx) && idx >= 1 && idx <= reports.length) ? reports[idx - 1].path : pick.trim();
        } else {
          const manual = prompt('No Bench_Reports/ folder auto-detected yet. Plug in your Ventoy USB or enter a .md report path:', '~/Bench_Reports/report.md');
          if (!manual) return;
          chosenPath = manual.trim();
        }
        const modelSel = document.getElementById('modelSelect')?.value || '';
        const ir = await fetch('/api/bench/import', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ report_path: chosenPath, model: modelSel }),
        });
        const ires = await ir.json();
        if (ires.ok) {
          if (typeof showToast === 'function') showToast(`📥 Imported ${ires.title}`, 'success');
          if (typeof loadConversations === 'function') await loadConversations();
          if (typeof selectConversation === 'function') await selectConversation(ires.conversation_id);
          pop.classList.add('hidden');
        } else if (typeof showToast === 'function') {
          showToast(ires.detail || 'Could not import bench report', 'error');
        }
      } catch (e) {}
    });
  }


  // === Gemma Studio v8.2 Symbiosis Handlers (Ventoy Sync, Before/After Diff, Customer Handoff) ===
  const ventoySyncBtn = document.getElementById('ventoySyncBtn');
  if (ventoySyncBtn) {
    ventoySyncBtn.addEventListener('click', async () => {
      try {
        const theme = document.documentElement.getAttribute('data-theme') || 'obsidian';
        const cs = getComputedStyle(document.documentElement);
        const tokens = {};
        ['--bg', '--bg-elev', '--text', '--muted', '--accent', '--border'].forEach((k) => {
          const v = cs.getPropertyValue(k).trim();
          if (v) tokens[k] = v;
        });
        const r = await fetch('/api/ventoy/sync', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ theme, theme_tokens: tokens }),
        });
        const res = await r.json();
        if (res.ok && typeof showToast === 'function') {
          showToast(`Synced theme (${res.theme}) & mesh profile to Ventoy USB`, 'success');
        } else if (typeof showToast === 'function') {
          showToast(res.error || 'No Ventoy USB detected', 'error');
        }
      } catch (e) {}
    });
  }


  const ventoyPushModelBtn = document.getElementById('ventoyPushModelBtn');
  if (ventoyPushModelBtn) {
    ventoyPushModelBtn.addEventListener('click', async () => {
      try {
        const mp = prompt('Enter full path to a local .gguf model to copy into Ventoy Gemma_Models/:', '~/Models/gemma-3-4b-q4.gguf');
        if (!mp || !mp.trim()) return;
        const r = await fetch('/api/ventoy/push-model', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ model_path: mp.trim() }),
        });
        const res = await r.json();
        if (res.ok && typeof showToast === 'function') {
          showToast(`Pushed ${res.filename} to Ventoy Gemma_Models/ (${res.mb_per_s} MB/s)`, 'success');
        } else if (typeof showToast === 'function') {
          showToast(res.error || 'Could not push model to Ventoy USB', 'error');
        }
      } catch (e) {}
    });
  }

  const benchDiffBtn = document.getElementById('benchDiffBtn');
  if (benchDiffBtn) {
    benchDiffBtn.addEventListener('click', async () => {
      try {
        const r = await fetch('/api/bench/reports/structured');
        const data = await r.json();
        const reps = data.reports || [];
        if (reps.length < 2) {
          if (typeof showToast === 'function') showToast('Need at least 2 Bench reports to run a Before/After Diff.', 'error');
          return;
        }
        const listing = reps.slice(0, 8).map((rp, i) => `${i + 1}. ${rp.name} [${rp.overall_status}]`).join('\\n');
        const pick = prompt(`Select BEFORE and AFTER report numbers separated by comma (e.g. 2,1):\\n${listing}`, '2,1');
        if (!pick) return;
        const parts = pick.split(',').map((x) => parseInt(x.trim(), 10) - 1);
        if (parts.length !== 2 || parts.some((i) => isNaN(i) || i < 0 || i >= reps.length)) return;
        const modelSel = document.getElementById('modelSelect')?.value || '';
        const dr = await fetch('/api/bench/diff', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ before_path: reps[parts[0]].path, after_path: reps[parts[1]].path, model: modelSel, create_chat: true }),
        });
        const dres = await dr.json();
        if (dres.ok) {
          if (typeof showToast === 'function') showToast(`Created Before/After Diff: ${dres.title}`, 'success');
          if (typeof loadConversations === 'function') await loadConversations();
          if (typeof selectConversation === 'function') await selectConversation(dres.conversation_id);
        }
      } catch (e) {}
    });
  }

  const benchCustomerBtn = document.getElementById('benchCustomerBtn');
  if (benchCustomerBtn) {
    benchCustomerBtn.addEventListener('click', async () => {
      try {
        const r = await fetch('/api/bench/reports/structured');
        const data = await r.json();
        const reps = data.reports || [];
        if (!reps.length) {
          if (typeof showToast === 'function') showToast('No Bench reports found on Ventoy USB or ~/Bench_Reports.', 'error');
          return;
        }
        const listing = reps.slice(0, 8).map((rp, i) => `${i + 1}. ${rp.name} [${rp.overall_status}]`).join('\\n');
        const pick = prompt(`Pick report for Customer Health Summary (1-${Math.min(8, reps.length)}):\\n${listing}`, '1');
        if (!pick) return;
        const idx = parseInt(pick, 10) - 1;
        if (isNaN(idx) || idx < 0 || idx >= reps.length) return;
        const cr = await fetch('/api/bench/customer-summary', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ report_path: reps[idx].path, create_chat: true }),
        });
        const cres = await cr.json();
        if (cres.ok) {
          if (typeof showToast === 'function') showToast(`Generated Customer Health Summary (${cres.overall_status})`, 'success');
          if (typeof loadConversations === 'function') await loadConversations();
          if (typeof selectConversation === 'function') await selectConversation(cres.conversation_id);
        }
      } catch (e) {}
    });
  }

  loadMesh(false);
})();


// v8.6.0: Ensure backdrop click & Escape cleanly close Memories, Folders, Backup & Tips modals
document.addEventListener("click", (e) => {
  if (e.target && e.target.classList && e.target.classList.contains("modal-backdrop")) {
    e.target.classList.add("hidden");
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    ["memoryBackdrop", "foldersBackdrop", "backupBackdrop", "tipsBackdrop"].forEach((id) => {
      document.getElementById(id)?.classList.add("hidden");
    });
  }
});


// ---- v10.6.0: Builder Sub-Tabs & Action Mode Helpers ----
(function initBuilderSubtabsV106() {
  const bind = () => {
    const toggle = document.getElementById("composerAgentToggle");
    const subs = document.getElementById("builderSubtabs");
    if (!toggle || !subs) return;
    const syncVis = () => {
      const activeMode = toggle.querySelector(".agent-seg.active")?.dataset?.mode || "quick";
      subs.classList.toggle("hidden", activeMode !== "builder");
    };
    toggle.addEventListener("click", (e) => {
      const btn = e.target.closest(".agent-seg");
      if (!btn) return;
      toggle.querySelectorAll(".agent-seg").forEach((b) => b.classList.toggle("active", b === btn));
      if (window.state?.modelSettings) window.state.modelSettings.agent_mode = btn.dataset.mode;
      syncVis();
    });
    subs.addEventListener("click", (e) => {
      const btn = e.target.closest(".builder-sub");
      if (!btn) return;
      subs.querySelectorAll(".builder-sub").forEach((b) => b.classList.toggle("active", b === btn));
      if (window.state?.modelSettings) window.state.modelSettings.builder_submode = btn.dataset.submode;
      try { localStorage.setItem("gemma_builder_submode", btn.dataset.submode); } catch (_) {}
    });
    syncVis();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bind);
  else bind();
})();


/* === cluster_widget.js === */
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


/* === setup_wizard.js === */
/* Gemma Studio v10.5.2 — Guided First-Run Setup Wizard (Steps 1–7)
 * Covers: 1-1..1-6 (centered scrollable modal, auto-launch on fresh install/?setup=1,
 * Help -> Re-run Setup Wizard, separated from Advanced Tuning, live status dots + Skip,
 * initial_setup.json persistence) and 2-1..2-9 (Hardware Check, Ollama install/start/remote,
 * Starter Model download, Cloud Gemini key sync, LAN Mesh & RPC binaries, Power/Desktop polish,
 * Summary & Finish).
 */
(() => {
  if (window.__GemmaSetupWizardLoaded) return;
  window.__GemmaSetupWizardLoaded = true;

  const STEP_META = [
    { id: "hardware", label: "Hardware", optional: false },
    { id: "ollama", label: "Ollama Engine", optional: false },
    { id: "model", label: "Starter Model", optional: true },
    { id: "gemini", label: "Cloud Gemini", optional: true },
    { id: "mesh", label: "LAN Mesh & RPC", optional: true },
    { id: "polish", label: "Power & Polish", optional: true },
    { id: "pwa", label: "Thin Client & PWA", optional: true },
    { id: "summary", label: "Finish", optional: false },
  ];

  const state = {
    stepIdx: 0,
    diag: null,
    skipped: new Set(),
    selectedModel: "gemma3:4b",
    ollamaBusy: false,
    modelBusy: false,
    ollamaLog: "",
    modelLog: "",
    geminiMsg: "",
    meshMsg: "",
    sleepChecked: false,
    systemdBusy: false,
    systemdMsg: "",
    retestBusy: false,
    retestMsg: "",
    pwaInfo: null,
    pwaLoading: false,
    pwaCopied: "",
  };

  function el(tag, attrs = {}, html = "") {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => {
      if (k === "style" && typeof v === "object") Object.assign(node.style, v);
      else if (k === "class") node.className = v;
      else node.setAttribute(k, String(v));
    });
    if (html) node.innerHTML = html;
    return node;
  }

  function injectStyles() {
    if (document.getElementById("gsWizardStyles")) return;
    const style = document.createElement("style");
    style.id = "gsWizardStyles";
    style.textContent = `
      #gsWizardBackdrop {
        position: fixed; inset: 0; z-index: 9500;
        background: rgba(6, 12, 24, 0.78); backdrop-filter: blur(6px);
        display: flex; align-items: center; justify-content: center; padding: 14px;
      }
      #gsWizardBackdrop.hidden { display: none !important; }
      #gsWizardModal {
        width: min(760px, 96vw); max-height: min(90vh, 720px);
        background: #0f1b2e; color: #eef3fb;
        border: 1px solid rgba(120, 170, 255, 0.25); border-radius: 16px;
        box-shadow: 0 24px 64px rgba(0,0,0,0.55);
        display: flex; flex-direction: column; overflow: hidden; font-family: inherit;
      }
      .gsw-head {
        display: flex; align-items: center; justify-content: space-between;
        padding: 14px 18px; border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.02);
      }
      .gsw-steps {
        display: flex; gap: 6px; padding: 10px 16px; overflow-x: auto;
        border-bottom: 1px solid rgba(255,255,255,0.07); background: rgba(0,0,0,0.16);
      }
      .gsw-step-pill {
        display: flex; align-items: center; gap: 6px; padding: 5px 10px;
        border-radius: 999px; font-size: 11.5px; white-space: nowrap; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.12); background: rgba(255,255,255,0.03); color: #b7c6dd;
      }
      .gsw-step-pill.active {
        border-color: #4f8cff; background: rgba(79,140,255,0.18); color: #fff; font-weight: 600;
      }
      .gsw-dot { width: 8px; height: 8px; border-radius: 50%; background: #64748b; display: inline-block; }
      .gsw-dot.ready { background: #22c55e; }
      .gsw-dot.warn { background: #f59e0b; }
      .gsw-dot.skip { background: #64748b; }
      .gsw-body { padding: 18px 20px; overflow-y: auto; flex: 1; font-size: 13px; line-height: 1.48; }
      .gsw-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 10px; padding: 12px 14px; margin-top: 10px;
      }
      .gsw-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 10px; }
      .gsw-foot {
        display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap;
        padding: 12px 18px; border-top: 1px solid rgba(255,255,255,0.08); background: rgba(0,0,0,0.16);
      }
      .gsw-btn {
        padding: 7px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.18);
        background: rgba(255,255,255,0.06); color: #eef3fb; font-size: 12.5px; cursor: pointer; font-weight: 500;
      }
      .gsw-btn:hover { background: rgba(255,255,255,0.12); }
      .gsw-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gsw-btn.primary:hover { background: #1d4ed8; }
      .gsw-btn:disabled { opacity: 0.55; cursor: not-allowed; }
      .gsw-input {
        width: 100%; box-sizing: border-box; padding: 8px 10px; border-radius: 8px;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(0,0,0,0.28); color: #eef3fb; font-size: 12.5px;
      }
      .gsw-code {
        background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.1);
        border-radius: 8px; padding: 8px 10px; font-family: monospace; font-size: 12px;
        display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 8px;
      }
      .gsw-muted { color: #9db0cb; font-size: 12px; }
      .gsw-badge { display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 10.5px; background: rgba(79,140,255,0.18); color: #bfdbfe; margin-right: 4px; }
    `;
    document.head.appendChild(style);
  }

  function stepStatus(id) {
    const d = state.diag;
    if (state.skipped.has(id)) return "skip";
    if (!d) return "warn";
    if (id === "hardware") return "ready";
    if (id === "ollama") return d.ollama?.running ? "ready" : "warn";
    if (id === "model") return (d.ollama?.model_count || 0) > 0 ? "ready" : "warn";
    if (id === "gemini") return d.has_gemini_key ? "ready" : "skip";
    if (id === "mesh") return (d.rpc_binaries?.rpc_server?.found && d.rpc_binaries?.llama_server?.found) ? "ready" : "skip";
    if (id === "polish") return "ready";
    return d.ollama?.running ? "ready" : "warn";
  }

  async function fetchDiag() {
    const r = await fetch("/api/setup/diagnostics");
    state.diag = await r.json();
    const rec = (state.diag.recommended_models || []).find((m) => m.recommended);
    if (rec && !state.selectedModel) state.selectedModel = rec.name;
    else if (rec && state.stepIdx === 0) state.selectedModel = rec.name;
    const savedSkipped = state.diag.setup_state?.skipped_steps || [];
    savedSkipped.forEach((s) => state.skipped.add(s));
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsWizardBackdrop");
    if (bd) return bd;
    bd = el("div", { id: "gsWizardBackdrop", class: "hidden" }, `
      <div id="gsWizardModal" role="dialog" aria-modal="true" aria-label="Gemma Studio Setup Wizard">
        <div class="gsw-head">
          <div>
            <strong style="font-size:15px;">Gemma Studio Setup Wizard</strong>
            <div class="gsw-muted" id="gswSubtitle">Step-by-step initial configuration</div>
          </div>
          <button type="button" class="gsw-btn" id="gswCloseBtn">Close</button>
        </div>
        <div class="gsw-steps" id="gswStepsBar"></div>
        <div class="gsw-body" id="gswBody"></div>
        <div class="gsw-foot">
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsw-btn" id="gswBackBtn">← Back</button>
            <button type="button" class="gsw-btn" id="gswSkipBtn">Skip for now</button>
          </div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsw-btn" id="gswRecheckBtn">↻ Re-check</button>
            <button type="button" class="gsw-btn primary" id="gswNextBtn">Next →</button>
          </div>
        </div>
      </div>
    `);
    document.body.appendChild(bd);

    bd.querySelector("#gswCloseBtn").addEventListener("click", () => { bd.classList.add("hidden"); updateOfflineStatusChip(!!state.diag?.ollama?.running); });
    bd.querySelector("#gswBackBtn").addEventListener("click", () => {
      if (state.stepIdx > 0) { state.stepIdx--; render(); }
    });
    bd.querySelector("#gswSkipBtn").addEventListener("click", () => {
      const meta = STEP_META[state.stepIdx];
      if (meta.optional) state.skipped.add(meta.id);
      if (state.stepIdx < STEP_META.length - 1) { state.stepIdx++; render(); }
    });
    bd.querySelector("#gswRecheckBtn").addEventListener("click", async () => {
      await fetchDiag();
      render();
    });
    bd.querySelector("#gswNextBtn").addEventListener("click", async () => {
      if (state.stepIdx < STEP_META.length - 1) {
        state.stepIdx++;
        render();
      } else {
        await completeWizard();
      }
    });
    return bd;
  }

  async function completeWizard() {
    try {
      await fetch("/api/setup/complete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          wizard_completed: true,
          skipped_steps: Array.from(state.skipped),
          selected_model: state.selectedModel,
        }),
      });
    } catch (_) {}
    const bd = document.getElementById("gsWizardBackdrop");
    if (bd) bd.classList.add("hidden");
    const banner = document.getElementById("firstRunBanner");
    if (banner) banner.classList.add("hidden");
    try { sessionStorage.setItem("gs_onboard_dismissed", "1"); } catch (_) {}
    updateOfflineStatusChip(!!state.diag?.ollama?.running);
  }

  function renderStepsBar(bd) {
    const bar = bd.querySelector("#gswStepsBar");
    bar.innerHTML = STEP_META.map((s, i) => {
      const st = stepStatus(s.id);
      return `<button type="button" class="gsw-step-pill ${i === state.stepIdx ? "active" : ""}" data-idx="${i}">
        <span class="gsw-dot ${st}"></span>${i + 1}. ${s.label}
      </button>`;
    }).join("");
    bar.querySelectorAll(".gsw-step-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.stepIdx = Number(btn.getAttribute("data-idx"));
        render();
      });
    });
  }

  function render() {
    const bd = ensureModal();
    renderStepsBar(bd);
    const meta = STEP_META[state.stepIdx];
    const body = bd.querySelector("#gswBody");
    const d = state.diag || {};
    const hw = d.hardware || {};
    const ol = d.ollama || {};
    const pwr = hw.power || {};

    bd.querySelector("#gswSubtitle").textContent = `Step ${state.stepIdx + 1} of ${STEP_META.length}: ${meta.label}${meta.optional ? " (Optional)" : " (Recommended)"} · v${d.version || "10.5.2"}`;
    bd.querySelector("#gswBackBtn").disabled = state.stepIdx === 0;
    bd.querySelector("#gswSkipBtn").style.display = meta.optional ? "inline-block" : "none";
    bd.querySelector("#gswNextBtn").textContent = state.stepIdx === STEP_META.length - 1 ? "Launch Gemma Studio" : "Next →";

    if (meta.id === "hardware") {
      const rec = (d.recommended_models || []).find((m) => m.recommended) || { label: "Gemma 3 4B", name: "gemma3:4b" };
      const pwrTxt = pwr.has_battery ? (pwr.on_ac ? `AC Connected (${pwr.percent ?? "?"}%)` : `On Battery (${pwr.percent ?? "?"}%)`) : "Desktop / AC Power";
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Welcome to Gemma Studio</h3>
        <p class="gsw-muted" style="margin:0;">We scanned your machine so you don't have to dig through Advanced Tuning or ZRAM settings to get started.</p>
        <div class="gsw-grid">
          <div class="gsw-card"><div class="gsw-muted">System / OS</div><strong>${hw.os || "Detecting…"}</strong></div>
          <div class="gsw-card"><div class="gsw-muted">CPU Cores / Arch</div><strong>${hw.cpu?.cores || "?"} cores (${hw.cpu?.arch || "?"})</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Memory (RAM)</div><strong>${hw.ram_gb || "?"} GB</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Free Disk</div><strong>${hw.free_disk_gb || "?"} GB</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Power State</div><strong>${pwrTxt}</strong></div>
          <div class="gsw-card"><div class="gsw-muted">Recommended Model</div><strong>${rec.label}</strong></div>
        </div>
        <div class="gsw-card" style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;border-color:rgba(79,140,255,0.4);background:rgba(79,140,255,0.08);">
          <div><strong>Already set up on another computer?</strong><div class="gsw-muted">Sign in to your encrypted vault or enter a 6-digit code to autofill API keys, OAuth certs &amp; mesh info.</div></div>
          <button type="button" class="gsw-btn primary" id="gswOpenAccountSyncBtn">Sign In / Clone Settings →</button>
        </div>
      `;
      body.querySelector("#gswOpenAccountSyncBtn")?.addEventListener("click", () => {
        if (typeof window.openGemmaAccountSync === "function") window.openGemmaAccountSync("clone");
      });
    } else if (meta.id === "ollama") {
      const statusBadge = ol.running
        ? `<span class="gsw-dot ready"></span> <strong>Ollama is running</strong> at <code>${ol.url}</code> (${ol.model_count || 0} model(s) ready)`
        : ol.installed
          ? `<span class="gsw-dot warn"></span> <strong>Ollama is installed</strong> (${ol.binary_path}) but currently stopped.`
          : `<span class="gsw-dot warn"></span> <strong>Ollama is not installed yet.</strong>`;
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Local Engine — Ollama</h3>
        <div class="gsw-card">${statusBadge}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
          ${!ol.installed ? `<button type="button" class="gsw-btn primary" id="gswInstallOllamaBtn" ${state.ollamaBusy ? "disabled" : ""}>${state.ollamaBusy ? "Installing…" : "Install Ollama"}</button>` : ""}
          ${ol.installed && !ol.running ? `<button type="button" class="gsw-btn primary" id="gswStartOllamaBtn" ${state.ollamaBusy ? "disabled" : ""}>${state.ollamaBusy ? "Starting…" : "Start Ollama"}</button>` : ""}
        </div>
        ${!ol.installed ? `<div class="gsw-code"><span>${ol.install_command || "curl -fsSL https://ollama.com/install.sh | sh"}</span><button type="button" class="gsw-btn" id="gswCopyCmdBtn">Copy</button></div>` : ""}
        ${state.ollamaLog ? `<div class="gsw-card gsw-muted" style="white-space:pre-wrap;">${state.ollamaLog}</div>` : ""}
        <div class="gsw-card" style="margin-top:14px;">
          <div class="gsw-muted" style="margin-bottom:6px;">Optional: Use a remote Ollama server on your LAN instead of installing locally</div>
          <div style="display:flex;gap:8px;">
            <input class="gsw-input" id="gswOllamaUrlInput" value="${ol.url || "http://127.0.0.1:11434"}" placeholder="http://192.168.1.50:11434" />
            <button type="button" class="gsw-btn" id="gswSaveOllamaUrlBtn">Save & Test</button>
          </div>
        </div>
      `;
      body.querySelector("#gswCopyCmdBtn")?.addEventListener("click", () => {
        navigator.clipboard?.writeText(ol.install_command || "curl -fsSL https://ollama.com/install.sh | sh").catch(() => {});
        state.ollamaLog = "Copied command to clipboard. Run it in a terminal, then click Re-check.";
        render();
      });
      body.querySelector("#gswInstallOllamaBtn")?.addEventListener("click", async () => {
        state.ollamaBusy = true;
        state.ollamaLog = "Installing Ollama… (may prompt for terminal if sudo is required)";
        render();
        try {
          const res = await fetch("/api/setup/ollama/install", { method: "POST" }).then((r) => r.json());
          state.ollamaLog = res.ok ? "Ollama installed and running!" : (res.error || "Run the command manually in a terminal, then click Re-check.");
        } catch (err) {
          state.ollamaLog = String(err);
        } finally {
          state.ollamaBusy = false;
          await fetchDiag();
          render();
        }
      });
      body.querySelector("#gswStartOllamaBtn")?.addEventListener("click", async () => {
        state.ollamaBusy = true;
        state.ollamaLog = "Starting Ollama…";
        render();
        try {
          const res = await fetch("/api/setup/ollama/start", { method: "POST" }).then((r) => r.json());
          state.ollamaLog = res.ok ? "Ollama started and responding!" : (res.error || "Could not start Ollama.");
        } catch (err) {
          state.ollamaLog = String(err);
        } finally {
          state.ollamaBusy = false;
          await fetchDiag();
          render();
        }
      });
      body.querySelector("#gswSaveOllamaUrlBtn")?.addEventListener("click", async () => {
        const url = body.querySelector("#gswSaveOllamaUrlBtn") ? body.querySelector("#gswOllamaUrlInput").value.trim() : "";
        const res = await fetch("/api/setup/ollama/url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ollama_url: url }),
        }).then((r) => r.json());
        state.ollamaLog = res.ollama?.running ? `Connected to ${url}` : `Saved ${url} (not reachable yet — check server).`;
        await fetchDiag();
        render();
      });
    } else if (meta.id === "model") {
      const recs = d.recommended_models || [];
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Starter Local Gemma Model</h3>
        <p class="gsw-muted" style="margin:0;">Picked automatically for your ${hw.ram_gb || "?"} GB RAM system. You can download more models anytime later.</p>
        ${!ol.running ? `<div class="gsw-card" style="border-color:rgba(245,158,11,.45);">Ollama isn't running yet. Go back to <strong>Step 2 (Ollama Engine)</strong> to install or start it, or click <strong>Skip for now</strong>.</div>` : ""}
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:10px;">
          ${recs.map((m) => `
            <label class="gsw-card" style="margin:0;display:flex;align-items:flex-start;gap:10px;cursor:pointer;${state.selectedModel === m.name ? "border-color:#4f8cff;" : ""}">
              <input type="radio" name="gswModelPick" value="${m.name}" ${state.selectedModel === m.name ? "checked" : ""} style="margin-top:3px;" />
              <div style="flex:1;">
                <div><strong>${m.label}</strong> ${m.recommended ? '<span class="gsw-badge">Recommended</span>' : ""} <span class="gsw-muted">~${m.size_gb} GB</span></div>
                <div class="gsw-muted">${m.note}</div>
                <div style="margin-top:4px;">${(m.tags || []).map((t) => `<span class="gsw-badge">${t}</span>`).join("")}</div>
              </div>
            </label>
          `).join("")}
        </div>
        <div style="margin-top:12px;display:flex;gap:8px;align-items:center;">
          <button type="button" class="gsw-btn primary" id="gswPullModelBtn" ${(!ol.running || state.modelBusy) ? "disabled" : ""}>${state.modelBusy ? "Downloading…" : `Download ${state.selectedModel}`}</button>
          <span class="gsw-muted">${(ol.model_count || 0) > 0 ? `Already installed: ${(ol.models || []).join(", ")}` : ""}</span>
        </div>
        ${state.modelLog ? `<div class="gsw-card gsw-muted">${state.modelLog}</div>` : ""}
      `;
      body.querySelectorAll('input[name="gswModelPick"]').forEach((r) => {
        r.addEventListener("change", () => { state.selectedModel = r.value; render(); });
      });
      body.querySelector("#gswPullModelBtn")?.addEventListener("click", async () => {
        state.modelBusy = true;
        state.modelLog = `Pulling ${state.selectedModel} via Ollama…`;
        render();
        try {
          const r = await fetch("/api/models/pull", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model: state.selectedModel }),
          });
          const res = await r.json().catch(() => ({}));
          state.modelLog = r.ok ? `Download started/completed for ${state.selectedModel}. Click Re-check in a moment to confirm.` : (res.error || res.detail || "Pull request returned an error.");
        } catch (err) {
          state.modelLog = String(err);
        } finally {
          state.modelBusy = false;
          await fetchDiag();
          render();
        }
      });
    } else if (meta.id === "gemini") {
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Cloud Gemini API Key (Optional)</h3>
        <p class="gsw-muted" style="margin:0;">Add a Google AI Studio key for Smart Verify, Vision fallback, and Cloud Gemini models. Skip this to stay 100% local.</p>
        <div class="gsw-card">
          <div style="margin-bottom:8px;"><span class="gsw-dot ${d.has_gemini_key ? "ready" : "skip"}"></span> ${d.has_gemini_key ? "<strong>Gemini API key is configured.</strong>" : "No Gemini key configured yet."}</div>
          <div style="display:flex;gap:8px;">
            <input type="password" class="gsw-input" id="gswGeminiKeyInput" placeholder="AIza..." />
            <button type="button" class="gsw-btn primary" id="gswSaveGeminiBtn">Test & Sync</button>
          </div>
          ${state.geminiMsg ? `<div class="gsw-muted" style="margin-top:8px;">${state.geminiMsg}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswSaveGeminiBtn")?.addEventListener("click", async () => {
        const key = body.querySelector("#gswGeminiKeyInput").value.trim();
        if (!key) { state.geminiMsg = "Paste a key first, or click Skip for now."; render(); return; }
        state.geminiMsg = "Saving & syncing live Gemini models…";
        render();
        try {
          await fetch("/api/advisor/config", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ gemini_api_key: key }),
          });
          const sync = await fetch("/api/gemini/models/refresh", { method: "POST" }).then((r) => r.json());
          state.geminiMsg = sync.ok ? `Key saved! Synced ${sync.count} live Gemini model(s).` : (sync.error || "Key saved, but model sync failed.");
        } catch (err) {
          state.geminiMsg = String(err);
        }
        await fetchDiag();
        render();
      });
    } else if (meta.id === "mesh") {
      const rpc = d.rpc_binaries || {};
      const ok = !!(rpc.rpc_server?.found && rpc.llama_server?.found);
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">LAN Mesh & RPC Pool Binaries (Optional)</h3>
        <p class="gsw-muted" style="margin:0;">Skip this on a single device. Enable it to pair with Linux, macOS, Windows, or Android/ARM64 devices nodes over your LAN.</p>
        <div class="gsw-card">
          <div><span class="gsw-dot ${ok ? "ready" : "skip"}"></span> <strong>${ok ? `Installed${rpc.installed_tag ? ` (${rpc.installed_tag})` : ""}` : "Not installed yet"}</strong> <span class="gsw-muted">(${rpc.platform || "detecting…"})</span></div>
          <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
            <button type="button" class="gsw-btn primary" id="gswInstallRpcBtn">${ok ? "Check / Update Binaries" : "Install RPC Binaries"}</button>
            <button type="button" class="gsw-btn" id="gswEnableMeshBtn">Enable LAN Node (:8790)</button>
            <button type="button" class="gsw-btn" id="gswOpenHubFromWizBtn">Open Devices &amp; Bench Hub →</button>
          </div>
          ${state.meshMsg ? `<div class="gsw-muted" style="margin-top:8px;">${state.meshMsg}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswInstallRpcBtn")?.addEventListener("click", async () => {
        state.meshMsg = "Checking/installing compatible llama.cpp binaries…";
        render();
        const res = await fetch("/api/mesh/binaries/install", { method: "POST" }).then((r) => r.json()).catch((e) => ({ ok: false, error: String(e) }));
        state.meshMsg = res.ok ? `Installed from ${res.tag} (${res.asset || ""}).` : (res.error || "Install failed.");
        await fetchDiag();
        render();
      });
      body.querySelector("#gswOpenHubFromWizBtn")?.addEventListener("click", () => { if (typeof window.openGemmaDevicesHub === "function") window.openGemmaDevicesHub(); });
      body.querySelector("#gswEnableMeshBtn")?.addEventListener("click", async () => {
        await fetch("/api/mesh/local-node", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled: true }),
        });
        state.meshMsg = "LAN Node enabled on port :8790.";
        render();
      });
    } else if (meta.id === "polish") {
      const warnBat = pwr.has_battery && !pwr.on_ac;
      body.innerHTML = `
        <h3 style="margin:0 0 6px;">Power & Desktop Polish (Optional)</h3>
        <div class="gsw-card">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
            <input type="checkbox" id="gswSleepToggle" ${state.sleepChecked ? "checked" : ""} />
            <strong>Prevent sleep during long AI / overnight runs</strong>
          </label>
          <div class="gsw-muted" style="margin-top:6px;">${warnBat ? "Heads-up: you're on battery power — plug in before overnight runs." : (d.overnight?.headline || "System power state looks good.")}</div>
        </div>
        <div class="gsw-card">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
            <input type="checkbox" id="gswSystemdToggle" ${d.systemd_service?.enabled ? "checked" : ""} ${(!d.systemd_service?.supported || state.systemdBusy) ? "disabled" : ""} />
            <strong>Auto-start background service (Linux <code>systemd --user</code>)</strong>
          </label>
          <div class="gsw-muted" style="margin-top:6px;">
            ${d.systemd_service?.supported
              ? (d.systemd_service?.enabled
                ? `Enabled: <code>${d.systemd_service.unit_name}</code>${d.systemd_service.active ? " (active)" : " (ready on next login)"}.`
                : "Generates <code>~/.config/systemd/user/gemma-studio.service</code> so background restarts stay effortless.")
              : "Available on Linux systems with systemd --user."}
          </div>
          ${state.systemdMsg ? `<div class="gsw-muted" style="margin-top:6px;">${state.systemdMsg}</div>` : ""}
        </div>
        <div class="gsw-card">
          <strong>Desktop Launchers</strong>
          <div class="gsw-muted" style="margin-top:4px;">Optional desktop shortcuts can be installed on Linux for one-click launch and local updates.</div>
        </div>
      `;
      body.querySelector("#gswSleepToggle")?.addEventListener("change", (e) => {
        state.sleepChecked = !!e.target.checked;
      });
      body.querySelector("#gswSystemdToggle")?.addEventListener("change", async (e) => {
        const enable = !!e.target.checked;
        state.systemdBusy = true;
        state.systemdMsg = enable ? "Generating & enabling gemma-studio.service…" : "Disabling gemma-studio.service…";
        render();
        try {
          const res = await fetch("/api/setup/systemd-service", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ enable }),
          }).then((r) => r.json());
          state.systemdMsg = res.ok ? (res.message || "Updated systemd service.") : (res.error || "Could not update systemd service.");
        } catch (err) {
          state.systemdMsg = String(err);
        } finally {
          state.systemdBusy = false;
          await fetchDiag().catch(() => {});
          render();
        }
      });
    } else {
      const checkedAt = d.retested_at ? new Date(d.retested_at).toLocaleTimeString() : "";
      body.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
          <h3 style="margin:0;">You're Ready to Launch</h3>
          <button type="button" class="gsw-btn" id="gswRetestAllBtn" ${state.retestBusy ? "disabled" : ""}>${state.retestBusy ? "Testing…" : "↻ Re-test All"}</button>
        </div>
        <p class="gsw-muted" style="margin:6px 0 0;">Re-check Ollama, models, Gemini key, RPC binaries, and systemd service in one click. You can re-open this wizard anytime from <strong>Help → Setup Wizard</strong>.</p>
        ${state.retestMsg ? `<div class="gsw-card gsw-muted">${state.retestMsg}</div>` : ""}
        <div class="gsw-card">
          ${STEP_META.slice(0, 7).map((s) => {
            const st = stepStatus(s.id);
            const label = st === "ready" ? "Ready" : st === "skip" ? "Skipped" : "Needs attention";
            return `<div style="display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06);">
              <span><span class="gsw-dot ${st}"></span> ${s.label}</span>
              <span class="gsw-muted">${label}</span>
            </div>`;
          }).join("")}
          <div style="display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,0.06);">
            <span><span class="gsw-dot ${d.systemd_service?.enabled ? "ready" : "skip"}"></span> Background Service (systemd --user)</span>
            <span class="gsw-muted">${d.systemd_service?.enabled ? "Enabled" : (d.systemd_service?.supported ? "Off" : "N/A")}</span>
          </div>
          ${checkedAt ? `<div class="gsw-muted" style="margin-top:8px;font-size:11px;">Last verified at ${checkedAt}</div>` : ""}
        </div>
      `;
      body.querySelector("#gswRetestAllBtn")?.addEventListener("click", async () => {
        state.retestBusy = true;
        state.retestMsg = "Re-testing Ollama, models, Gemini key, RPC binaries, and systemd status…";
        render();
        try {
          await fetchDiag();
          const nd = state.diag || {};
          const olOk = !!nd.ollama?.running;
          const mCount = nd.ollama?.model_count || 0;
          const rpcOk = !!(nd.rpc_binaries?.rpc_server?.found && nd.rpc_binaries?.llama_server?.found);
          state.retestMsg = `Re-test complete: Ollama ${olOk ? "online" : "offline"} · ${mCount} model(s) · Gemini key ${nd.has_gemini_key ? "set" : "not set"} · RPC binaries ${rpcOk ? "ready" : "optional/not installed"}.`;
          updateOfflineStatusChip(olOk);
        } catch (err) {
          state.retestMsg = `Re-test failed: ${err}`;
        } finally {
          state.retestBusy = false;
          render();
        }
      });
    }
  }


  // v10.5.2 (3-2): Slim non-blocking topbar status chip when Ollama is offline after skipping/closing wizard
  function updateOfflineStatusChip(ollamaRunning) {
    let chip = document.getElementById("gsOllamaOfflineChip");
    if (ollamaRunning) {
      if (chip) chip.remove();
      return;
    }
    if (!chip) {
      const bar = document.querySelector(".topbar-right") || document.querySelector("header");
      if (!bar) return;
      chip = el("button", {
        type: "button",
        id: "gsOllamaOfflineChip",
        class: "btn tiny-btn",
        title: "Ollama is offline — click to open Setup Wizard Step 2",
        style: {
          borderColor: "rgba(245, 158, 11, 0.65)",
          background: "rgba(245, 158, 11, 0.14)",
          color: "#fde68a",
          whiteSpace: "nowrap",
          flexShrink: "0",
        },
      }, "⚠ Ollama offline · Set up");
      chip.addEventListener("click", () => window.openGemmaSetupWizard(1));
      bar.prepend(chip);
    }
  }

  window.openGemmaSetupWizard = async (startStep = 0) => {
    state.stepIdx = startStep;
    await fetchDiag().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  // Add accessible "Setup Wizard" button in header/top area
  function mountTriggerButton() {
    if (document.getElementById("openSetupWizardBtn")) return;
    const anchor = document.querySelector("#modelSettingsBtn") || document.querySelector("#helpBtn") || document.querySelector("header .top-actions");
    if (!anchor || !anchor.parentNode) return;
    const btn = el("button", {
      type: "button",
      id: "openSetupWizardBtn",
      class: "btn tiny-btn",
      title: "Re-run Guided First-Run Setup Wizard",
    }, "Setup Wizard");
    btn.addEventListener("click", () => window.openGemmaSetupWizard(0));
    anchor.parentNode.insertBefore(btn, anchor);
  }

  // Auto-open on fresh install (wizard_completed === false) or explicit ?setup=1
  async function boot() {
    mountTriggerButton();
    const forceOpen = new URLSearchParams(window.location.search).get("setup") === "1";
    try {
      await fetchDiag();
      const done = !!state.diag?.setup_state?.wizard_completed;
      updateOfflineStatusChip(!!state.diag?.ollama?.running);
      if (forceOpen || !done) {
        state.stepIdx = 0;
        const bd = ensureModal();
        bd.classList.remove("hidden");
        render();
      }
    } catch (_) {}
  }

  setTimeout(boot, 800);
})();


/* === account_sync.js === */
/* Gemma Studio v10.5.2 — Redesigned Account, Cloud Backup & LAN Copy Modal.
 * Plain-English 3-tab flow with built-in Google Auth Platform OAuth guide,
 * live LAN readiness check + one-click Enable LAN Sharing, peer auto-discovery,
 * non-destructive 6-digit codes with live countdown, and context-aware Tab 3.
 */
(() => {
  const GOOGLE_SCOPES = "openid email profile https://www.googleapis.com/auth/drive.appdata";

  const state = {
    tab: "vault",
    status: null,
    google: null,
    lan: null,
    peers: null,
    scanningPeers: false,
    busy: false,
    msg: "",
    msgType: "info",
    authUrl: "",
    showClientSetup: false,
    selected: new Set(["api_keys", "oauth_certs", "mesh_config", "ui_prefs", "setup_state"]),
    pairInfo: null,
    pairExpiresAt: 0,
    countdownTimer: null,
    pollTimer: null,
    conflict: null,
    pendingPassphrase: "",
  };

  function injectStyles() {
    if (document.getElementById("gsa-styles")) return;
    const s = document.createElement("style");
    s.id = "gsa-styles";
    s.textContent = `
      .gsa-backdrop { position:fixed; inset:0; background:rgba(3,9,18,.74); backdrop-filter:blur(6px); z-index:9990; display:flex; align-items:center; justify-content:center; padding:16px; }
      .gsa-backdrop.hidden { display:none !important; }
      .gsa-modal { width:min(700px,100%); max-height:92vh; overflow-y:auto; background:linear-gradient(160deg,#0f1d2e,#09121e); border:1px solid rgba(96,210,255,.35); border-radius:16px; color:#e9f4ff; box-shadow:0 24px 64px rgba(0,0,0,.6); font-family:inherit; }
      .gsa-head { display:flex; align-items:center; justify-content:space-between; padding:14px 18px; border-bottom:1px solid rgba(255,255,255,.08); }
      .gsa-head h3 { margin:0; font-size:16px; font-weight:700; }
      .gsa-close { background:transparent; border:1px solid rgba(255,255,255,.2); color:#e9f4ff; border-radius:8px; width:30px; height:30px; cursor:pointer; font-size:16px; }
      .gsa-tabs { display:flex; gap:6px; padding:12px 18px 0; flex-wrap:wrap; }
      .gsa-tab { background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); color:#b9d3ee; padding:7px 13px; border-radius:999px; font-size:12.5px; cursor:pointer; font-weight:600; }
      .gsa-tab.active { background:rgba(46,196,255,.2); border-color:#2ec4ff; color:#fff; }
      .gsa-body { padding:14px 18px 18px; }
      .gsa-card { background:rgba(255,255,255,.04); border:1px solid rgba(255,255,255,.09); border-radius:12px; padding:13px 14px; margin-top:11px; }
      .gsa-banner { display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; border-radius:10px; padding:10px 12px; font-size:12.5px; margin-bottom:10px; }
      .gsa-banner.ok { background:rgba(24,201,100,.14); border:1px solid rgba(24,201,100,.4); color:#b6f8d2; }
      .gsa-banner.warn { background:rgba(255,193,7,.14); border:1px solid rgba(255,193,7,.45); color:#ffe49a; }
      .gsa-row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
      @media (max-width:600px) { .gsa-row { grid-template-columns:1fr; } }
      .gsa-input { width:100%; box-sizing:border-box; background:#07101b; border:1px solid rgba(255,255,255,.18); color:#eef7ff; border-radius:8px; padding:8px 10px; font-size:13px; margin-top:4px; }
      .gsa-textarea { width:100%; box-sizing:border-box; min-height:76px; background:#07101b; border:1px solid rgba(255,255,255,.18); color:#eef7ff; border-radius:8px; padding:8px 10px; font-size:11.5px; font-family:monospace; margin-top:6px; }
      .gsa-btn { background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.22); color:#eef7ff; border-radius:8px; padding:8px 13px; font-size:12.5px; font-weight:600; cursor:pointer; }
      .gsa-btn:hover { background:rgba(255,255,255,.17); }
      .gsa-btn.primary { background:linear-gradient(135deg,#2ec4ff,#1f8fe5); border-color:#53d1ff; color:#041522; }
      .gsa-btn.google { background:#fff; border-color:#dadce0; color:#1f1f1f; font-weight:700; display:inline-flex; align-items:center; gap:8px; padding:9px 16px; }
      .gsa-btn.google:hover { background:#f1f5f9; }
      .gsa-btn.danger { background:rgba(240,68,56,.18); border-color:rgba(240,68,56,.5); color:#ffb4ae; }
      .gsa-btn.sm { padding:5px 10px; font-size:11.5px; }
      .gsa-btn:disabled { opacity:.55; cursor:not-allowed; }
      .gsa-muted { font-size:12px; color:#9db8d4; line-height:1.45; }
      .gsa-steps { margin:8px 0 0; padding-left:18px; font-size:12px; color:#d2e6f9; line-height:1.58; }
      .gsa-steps li { margin-bottom:4px; }
      .gsa-steps code { background:rgba(255,255,255,.1); padding:1px 5px; border-radius:4px; font-size:11.5px; }
      .gsa-msg { margin-top:11px; padding:9px 12px; border-radius:8px; font-size:12.5px; }
      .gsa-msg.ok { background:rgba(24,201,100,.15); border:1px solid rgba(24,201,100,.4); color:#b2f7cf; }
      .gsa-msg.err { background:rgba(240,68,56,.16); border:1px solid rgba(240,68,56,.48); color:#ffbcb6; }
      .gsa-msg.warn { background:rgba(255,193,7,.14); border:1px solid rgba(255,193,7,.45); color:#ffe49a; }
      .gsa-msg.info { background:rgba(46,196,255,.12); border:1px solid rgba(46,196,255,.35); color:#b8e9ff; }
      .gsa-code-box { font-size:30px; letter-spacing:8px; font-weight:800; text-align:center; padding:12px; border-radius:10px; background:#07101b; border:1px dashed #2ec4ff; margin-top:10px; color:#fff; }
      .gsa-cats { display:grid; grid-template-columns:1fr 1fr; gap:6px; margin-top:8px; }
      @media (max-width:520px) { .gsa-cats { grid-template-columns:1fr; } }
      .gsa-cat { display:flex; align-items:center; gap:7px; font-size:12.5px; color:#d7ebff; cursor:pointer; }
      .gsa-pill { display:inline-block; padding:2px 9px; border-radius:999px; font-size:11.5px; font-weight:600; }
      .gsa-pill.ok { background:rgba(24,201,100,.2); color:#a8f7c9; border:1px solid rgba(24,201,100,.4); }
      .gsa-pill.off { background:rgba(255,255,255,.1); color:#b8cce0; border:1px solid rgba(255,255,255,.16); }
      .gsa-peer-chip { display:inline-flex; align-items:center; gap:6px; background:rgba(46,196,255,.14); border:1px solid rgba(46,196,255,.4); color:#d8f2ff; border-radius:999px; padding:5px 11px; font-size:12px; cursor:pointer; margin:4px 6px 0 0; }
      .gsa-peer-chip:hover { background:rgba(46,196,255,.26); }
      .gsa-kv { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:7px 0; border-bottom:1px solid rgba(255,255,255,.06); font-size:13px; }
      .gsa-kv:last-child { border-bottom:none; }
      details.gsa-adv summary { cursor:pointer; font-size:12.5px; font-weight:600; color:#9db8d4; }
    `;
    document.head.appendChild(s);
  }

  function notifyToast(msg, kind = "info") {
    if (typeof window.GemmaToast === "function") {
      window.GemmaToast(msg, kind === "ok" ? "ok" : kind === "err" ? "err" : kind === "warn" ? "warn" : "info");
    }
  }
  function setMsg(text, type = "info") {
    state.msg = text;
    state.msgType = type;
  }

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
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
    let count = 0;
    try {
      for (const [k, v] of Object.entries(ls)) {
        if (!k || typeof v !== "string") continue;
        localStorage.setItem(k, v);
        count++;
      }
    } catch {}
    return count;
  }

  function formatParitySummary(sum) {
    if (!sum || typeof sum !== "object") return "";
    const parts = [];
    if (sum.has_gemini_key) parts.push(`Gemini key ✓ (${sum.api_keys_count} key field(s))`);
    else if (sum.api_keys_count > 0) parts.push(`${sum.api_keys_count} API setting(s) ✓`);
    if (Array.isArray(sum.oauth_files) && sum.oauth_files.length) parts.push(`OAuth files (${sum.oauth_files.length}) ✓`);
    if (sum.mesh_nodes_count > 0) parts.push(`Mesh nodes (${sum.mesh_nodes_count} total) ✓`);
    if (sum.ui_prefs_count > 0 || sum.local_storage_keys > 0) parts.push(`UI prefs (${sum.local_storage_keys || sum.ui_prefs_count}) ✓`);
    if (sum.setup_synced) parts.push("Setup state ✓");
    return parts.join(" · ");
  }

  async function fetchStatus() {
    const [accRes, gRes, lanRes] = await Promise.all([
      fetch("/api/account/status").then((r) => r.json()).catch(() => ({})),
      fetch("/api/account/google/status").then((r) => r.json()).catch(() => ({})),
      fetch("/api/account/lan/status").then((r) => r.json()).catch(() => null),
    ]);
    state.status = accRes || {};
    state.google = gRes || {};
    state.lan = lanRes;
  }

  function stopCountdown() {
    if (state.countdownTimer) {
      clearInterval(state.countdownTimer);
      state.countdownTimer = null;
    }
  }

  function startCountdown() {
    stopCountdown();
    state.countdownTimer = setInterval(() => {
      const el = document.getElementById("gsaPairCountdown");
      if (!el || !state.pairExpiresAt) { stopCountdown(); return; }
      const left = Math.max(0, Math.floor((state.pairExpiresAt - Date.now()) / 1000));
      if (left <= 0) {
        el.textContent = "Expired — generate a new code";
        stopCountdown();
      } else {
        const m = Math.floor(left / 60);
        const s = String(left % 60).padStart(2, "0");
        el.textContent = `Expires in ${m}:${s}`;
      }
    }, 1000);
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsaBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsaBackdrop";
    bd.className = "gsa-backdrop hidden";
    bd.innerHTML = `
      <div class="gsa-modal" role="dialog" aria-modal="true" aria-label="Account & Device Sync">
        <div class="gsa-head">
          <h3>Account &amp; Device Sync</h3>
          <button type="button" class="gsa-close" id="gsaCloseBtn" aria-label="Close">×</button>
        </div>
        <div class="gsa-tabs">
          <button type="button" class="gsa-tab" data-tab="vault">1. Google Cloud Backup</button>
          <button type="button" class="gsa-tab" data-tab="clone">2. Copy Setup to Device</button>
          <button type="button" class="gsa-tab" data-tab="security">3. Status &amp; Reset</button>
        </div>
        <div class="gsa-body" id="gsaBody"></div>
      </div>
    `;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#gsaCloseBtn").addEventListener("click", closeModal);
    bd.querySelectorAll(".gsa-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.tab = btn.dataset.tab;
        state.msg = "";
        state.conflict = null;
        render();
      });
    });
    return bd;
  }

  function closeModal() {
    const bd = document.getElementById("gsaBackdrop");
    if (bd) bd.classList.add("hidden");
    stopCountdown();
    if (state.pollTimer) { clearInterval(state.pollTimer); state.pollTimer = null; }
  }

  function render() {
    const bd = ensureModal();
    bd.querySelectorAll(".gsa-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === state.tab));
    const body = bd.querySelector("#gsaBody");
    const st = state.status || {};
    const g = state.google || {};
    const lan = state.lan;
    const msgHtml = state.msg ? `<div class="gsa-msg ${state.msgType}">${esc(state.msg)}</div>` : "";
    const catLabels = [
      ["api_keys", "API Keys (Gemini, etc.)"],
      ["oauth_certs", "Saved OAuth Config"],
      ["mesh_config", "LAN Mesh Nodes"],
      ["ui_prefs", "Theme & Layout"],
      ["setup_state", "Setup Wizard Progress"],
    ];

    if (state.tab === "vault") {
      const needsCred = !g.has_client_config;
      const showSetup = state.showClientSetup || (needsCred && !g.signed_in);
      const catsHtml = catLabels.map(([k, lbl]) => `
        <label class="gsa-cat">
          <input type="checkbox" class="gsa-cat-cb" value="${k}" ${state.selected.has(k) ? "checked" : ""} />
          <span>${esc(lbl)}</span>
        </label>
      `).join("");

      body.innerHTML = `
        <div class="gsa-card" style="margin-top:0;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
            <div>
              <strong style="font-size:14.5px;">Optional Cloud Backup (Google Drive)</strong>
              <div class="gsa-muted" style="margin-top:2px;">Saves an encrypted copy of your settings inside your own private Google Drive app folder.</div>
            </div>
            <span class="gsa-pill ${g.signed_in ? "ok" : "off"}">${g.signed_in ? esc(g.email || "Connected") : "Not connected"}</span>
          </div>

          ${g.signed_in ? `
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
              <button type="button" class="gsa-btn primary" id="gsaGoogleSyncBtn" ${state.busy ? "disabled" : ""}>Back Up Now</button>
              <button type="button" class="gsa-btn" id="gsaGooglePullBtn" ${state.busy ? "disabled" : ""}>Restore from Drive</button>
              <button type="button" class="gsa-btn danger" id="gsaGoogleOutBtn" ${state.busy ? "disabled" : ""}>Sign Out</button>
            </div>
          ` : `
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:12px;">
              <button type="button" class="gsa-btn google" id="gsaGoogleStartBtn" ${state.busy ? "disabled" : ""}>
                <svg width="16" height="16" viewBox="0 0 24 24"><path fill="#4285F4" d="M23.5 12.27c0-.85-.08-1.68-.22-2.48H12v4.69h6.45a5.51 5.51 0 0 1-2.39 3.62v3h3.87c2.26-2.08 3.57-5.15 3.57-8.83z"/><path fill="#34A853" d="M12 24c3.24 0 5.95-1.07 7.93-2.9l-3.87-3c-1.07.72-2.44 1.15-4.06 1.15-3.13 0-5.78-2.11-6.73-4.95H1.28v3.11A12 12 0 0 0 12 24z"/><path fill="#FBBC05" d="M5.27 14.3a7.2 7.2 0 0 1 0-4.6V6.59H1.28a12 12 0 0 0 0 10.82l3.99-3.11z"/><path fill="#EA4335" d="M12 4.75c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.28 6.59l3.99 3.11c.95-2.84 3.6-4.95 6.73-4.95z"/></svg>
                Sign in with Google
              </button>
              <button type="button" class="gsa-btn sm" id="gsaToggleCredBtn">${showSetup ? "Hide Setup Guide" : (g.has_client_config ? "Replace credentials.json" : "How to get credentials.json")}</button>
            </div>
            ${state.authUrl ? `<div style="margin-top:8px;"><a class="gsa-btn primary sm" href="${esc(state.authUrl)}" target="_blank" rel="noopener" style="text-decoration:none;">Open Google Sign-In →</a></div>` : ""}
          `}
          <div class="gsa-stepper" aria-label="Google Sign-In Progress">
            <div class="gsa-step-pill ${g.has_client_config ? "done" : "active"}">${g.has_client_config ? "✓" : "1"} credentials.json</div>
            <div class="gsa-step-pill ${g.signed_in ? "done" : (g.has_client_config ? "active" : "")}">${g.signed_in ? "✓" : "2"} Sign In</div>
            <div class="gsa-step-pill ${g.signed_in ? "done" : ""}">${g.signed_in ? "✓" : "3"} Sync Ready</div>
          </div>
        </div>

        ${showSetup ? `
          <div class="gsa-card" style="border-color:rgba(46,196,255,.35);">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
              <strong>One-Time Setup: Get your Google <code>credentials.json</code></strong>
              <a class="gsa-btn sm" href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener" style="text-decoration:none;">Open Google Cloud →</a>
            </div>
            <ol class="gsa-steps">
              <li>Search <strong>Google Drive API</strong> in the top bar and click <strong>Enable</strong>.</li>
              <li>Under <strong>Google Auth Platform → Branding</strong>, enter an app name (e.g. <code>Gemma Studio</code>) and your Gmail, then save.</li>
              <li>Open <strong>Audience</strong> → pick <strong>External</strong> → under <strong>Test users</strong>, click <strong>+ Add users</strong> and add your Gmail.</li>
              <li>Open <strong>Data Access → Add or remove scopes</strong> and add these 4 scopes:
                <div style="margin-top:4px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                  <code>${GOOGLE_SCOPES}</code>
                  <button type="button" class="gsa-btn sm" id="gsaCopyScopesBtn">Copy Scopes</button>
                </div>
              </li>
              <li>Open <strong>Clients → + Create client</strong> → pick <strong>Desktop app</strong> (<em>not Web application</em>) → click <strong>Create</strong> → <strong>Download JSON</strong>.</li>
            </ol>
            <div class="gsa-dropzone" id="gsaCredDropZone">
              <div style="font-size:12.5px;font-weight:600;color:#e2e8f0;">Drag &amp; drop <code>credentials.json</code> here</div>
              <div style="font-size:11.5px;color:var(--muted,#94a3b8);margin-top:3px;">or choose a file, or paste the JSON directly below (works on Wayland/Bazzite without a file dialog)</div>
              <div style="margin-top:9px;display:flex;justify-content:center;align-items:center;gap:8px;flex-wrap:wrap;">
                <input type="file" id="gsaCredFile" accept=".json,application/json" style="font-size:12px;" />
              </div>
              <div id="gsaCredLiveStatus"></div>
            </div>
            <textarea class="gsa-textarea" id="gsaCredJson" placeholder='Paste downloaded credentials.json here (starts with {"installed":{...}}) — validates instantly'></textarea>
            <div style="margin-top:8px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <button type="button" class="gsa-btn primary sm" id="gsaSaveCredBtn">Save credentials.json</button>
              <span id="gsaCredReadyHint" style="font-size:11.5px;color:var(--muted,#94a3b8);"></span>
            </div>
          </div>
        ` : ""}

        <div class="gsa-card">
          <strong style="font-size:13px;">What gets backed up or copied</strong>
          <div class="gsa-cats">${catsHtml}</div>
        </div>

        ${msgHtml}

        <details class="gsa-card gsa-adv">
          <summary>Advanced: Offline Encrypted File Backup (no Google account needed)</summary>
          <div class="gsa-muted" style="margin-top:6px;">Encrypts your selected settings into a local file you can keep on a USB stick or synced folder.</div>
          <div class="gsa-row" style="margin-top:8px;">
            <label><span class="gsa-muted">Profile Label</span><input type="text" class="gsa-input" id="gsaLabelInput" value="${esc(st.account_label || "")}" placeholder="Home Setup" /></label>
            <label><span class="gsa-muted">Backup Passphrase (6+ chars)</span><input type="password" class="gsa-input" id="gsaPassInput" placeholder="At least 6 characters" /></label>
          </div>
          <label style="display:block;margin-top:8px;"><span class="gsa-muted">Optional Sync Folder</span><input type="text" class="gsa-input" id="gsaSyncDirInput" value="${esc(st.sync_folder || "")}" placeholder="~/Syncthing/gemma-vault" /></label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <button type="button" class="gsa-btn primary sm" id="gsaSaveVaultBtn" ${state.busy ? "disabled" : ""}>Save Encrypted Backup</button>
            <button type="button" class="gsa-btn sm" id="gsaPullVaultBtn" ${state.busy ? "disabled" : ""}>Restore Offline Backup</button>
            ${st.vault_exists ? `<a class="gsa-btn sm" href="/api/account/vault/download" download="profile_vault.gsvault" style="text-decoration:none;">Download .gsvault</a>` : ""}
          </div>
        </details>
      `;

      body.querySelectorAll(".gsa-cat-cb").forEach((cb) => {
        cb.addEventListener("change", () => {
          if (cb.checked) state.selected.add(cb.value);
          else state.selected.delete(cb.value);
        });
      });
      body.querySelector("#gsaToggleCredBtn")?.addEventListener("click", () => {
        state.showClientSetup = !showSetup;
        render();
      });
      body.querySelector("#gsaCopyScopesBtn")?.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(GOOGLE_SCOPES);
          setMsg("Copied all 4 Google scopes to clipboard!", "ok");
        } catch {
          setMsg("Select and copy the scopes line above.", "warn");
        }
        render();
      });
      const inspectCredText = (text, labelName = "pasted JSON", sizeBytes = 0) => {
        const dz = body.querySelector("#gsaCredDropZone");
        const stEl = body.querySelector("#gsaCredLiveStatus");
        const saveBtn = body.querySelector("#gsaSaveCredBtn");
        const hint = body.querySelector("#gsaCredReadyHint");
        const trimmed = (text || "").trim();
        if (!trimmed) {
          if (dz) dz.classList.remove("loaded-ok", "loaded-err");
          if (stEl) stEl.innerHTML = "";
          if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
          if (hint) hint.textContent = "";
          return false;
        }
        try {
          const parsed = JSON.parse(trimmed);
          if (parsed.web && !parsed.installed) {
            if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
            if (stEl) stEl.innerHTML = `<div class="gsa-file-status warn"><span>!</span><span><strong>Wrong client type:</strong> This is a <em>Web application</em> JSON. Create a <strong>Desktop app</strong> client instead.</span></div>`;
            if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
            if (hint) hint.textContent = "";
            notifyToast("Wrong JSON type — download a 'Desktop app' OAuth client.", "warn");
            return false;
          }
          if (!parsed.installed || !parsed.installed.client_id) {
            if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
            if (stEl) stEl.innerHTML = `<div class="gsa-file-status err"><span>✕</span><span>Missing <code>installed.client_id</code>. Make sure this is the full Google OAuth JSON.</span></div>`;
            if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
            return false;
          }
          const cid = String(parsed.installed.client_id);
          const masked = cid.length > 26 ? `${cid.slice(0, 12)}…${cid.slice(-22)}` : cid;
          const szTxt = sizeBytes ? ` · ${(sizeBytes / 1024).toFixed(1)} KB` : "";
          if (dz) { dz.classList.remove("loaded-err"); dz.classList.add("loaded-ok"); }
          if (stEl) stEl.innerHTML = `<div class="gsa-file-status ok"><span>✓</span><span><strong>${esc(labelName)} loaded${szTxt}</strong> · Desktop app · <code>${esc(masked)}</code></span></div>`;
          if (saveBtn) { saveBtn.classList.add("ready-pulse"); saveBtn.textContent = "Ready to Save →"; }
          if (hint) hint.textContent = "Validated locally — click Save to continue.";
          notifyToast(`Loaded ${labelName} (Desktop app OAuth)`, "ok");
          return true;
        } catch {
          if (dz) { dz.classList.remove("loaded-ok"); dz.classList.add("loaded-err"); }
          if (stEl) stEl.innerHTML = `<div class="gsa-file-status err"><span>✕</span><span>Not valid JSON yet — paste the entire contents of <code>credentials.json</code>.</span></div>`;
          if (saveBtn) { saveBtn.classList.remove("ready-pulse"); saveBtn.textContent = "Save credentials.json"; }
          return false;
        }
      };

      const handleCredFile = async (f) => {
        if (!f) return;
        const text = await f.text();
        const ta = body.querySelector("#gsaCredJson");
        if (ta) ta.value = text;
        inspectCredText(text, f.name || "credentials.json", f.size || text.length);
      };

      const dzEl = body.querySelector("#gsaCredDropZone");
      if (dzEl) {
        ["dragenter", "dragover"].forEach((evName) => {
          dzEl.addEventListener(evName, (ev) => {
            ev.preventDefault(); ev.stopPropagation();
            dzEl.classList.add("dragover");
          });
        });
        ["dragleave", "drop"].forEach((evName) => {
          dzEl.addEventListener(evName, (ev) => {
            ev.preventDefault(); ev.stopPropagation();
            dzEl.classList.remove("dragover");
          });
        });
        dzEl.addEventListener("drop", (ev) => {
          const f = ev.dataTransfer?.files?.[0];
          if (f) handleCredFile(f);
        });
      }
      body.querySelector("#gsaCredFile")?.addEventListener("change", (ev) => {
        handleCredFile(ev.target.files?.[0]);
      });
      body.querySelector("#gsaCredJson")?.addEventListener("input", (ev) => {
        inspectCredText(ev.target.value, "pasted JSON", ev.target.value.length);
      });
      body.querySelector("#gsaSaveCredBtn")?.addEventListener("click", async () => {
        const txt = body.querySelector("#gsaCredJson")?.value.trim() || "";
        if (!txt) { setMsg("Paste or choose your downloaded credentials.json first.", "err"); render(); return; }
        try {
          const parsed = JSON.parse(txt);
          if (parsed.web && !parsed.installed) {
            setMsg("That file is a 'Web application' OAuth client. In Google Cloud → Clients → + Create client, pick 'Desktop app' and download that JSON instead.", "err");
            render();
            return;
          }
        } catch {
          setMsg("That text isn't valid JSON. Copy the entire downloaded credentials.json file.", "err");
          render();
          return;
        }
        const saveBtnEl = body.querySelector("#gsaSaveCredBtn");
        if (saveBtnEl) { saveBtnEl.disabled = true; saveBtnEl.classList.remove("ready-pulse"); saveBtnEl.textContent = "Saving…"; }
        const r = await fetch("/api/account/google/client-config", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ credentials_json: txt }),
        });
        const res = await safeJson(r);
        if (r.ok && res.ok) {
          state.showClientSetup = false;
          setMsg("Saved Desktop OAuth credentials! Click Sign in with Google now.", "ok");
          await fetchStatus();
        } else {
          setMsg(res.error || "Could not save credentials.json.", "err");
        }
        render();
      });
      body.querySelector("#gsaGoogleStartBtn")?.addEventListener("click", async () => {
        state.busy = true; state.authUrl = ""; setMsg("Starting Google sign-in…"); render();
        try {
          const r = await fetch("/api/account/google/start", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ open_browser: true }),
          });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.authUrl = res.auth_url || "";
            if (state.authUrl) { try { window.open(state.authUrl, "_blank", "noopener"); } catch {} }
            setMsg("Finish signing in in your browser — or click Open Google Sign-In above if no tab opened.", "ok");
            if (state.pollTimer) clearInterval(state.pollTimer);
            state.pollTimer = setInterval(async () => {
              await fetchStatus();
              if (state.google?.signed_in || !state.google?.in_progress) {
                clearInterval(state.pollTimer); state.pollTimer = null; state.authUrl = "";
                if (state.google?.signed_in) setMsg(`Connected as ${state.google.email}!`, "ok");
                render();
              }
            }, 2000);
          } else {
            if (res.needs_client_config) state.showClientSetup = true;
            setMsg(res.error || `Could not start Google sign-in (HTTP ${r.status}).`, "err");
          }
        } catch (err) {
          setMsg(`Sign-in could not start: ${err.message || err}`, "err");
        } finally {
          state.busy = false;
          await fetchStatus().catch(() => {});
          render();
        }
      });
      body.querySelector("#gsaGoogleSyncBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Backing up to Google Drive…"); render();
        const r = await fetch("/api/account/google/sync", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected) }) });
        const res = await safeJson(r);
        state.busy = false;
        setMsg(r.ok && res.ok ? `Backed up to Google Drive (${res.cipher}).` : (res.error || "Drive backup failed."), r.ok && res.ok ? "ok" : "err");
        if (r.ok && res.ok) await fetchStatus();
        render();
      });
      body.querySelector("#gsaGooglePullBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Restoring from Google Drive…"); render();
        const r = await fetch("/api/account/google/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected) }) });
        const res = await safeJson(r);
        state.busy = false;
        if (r.ok && res.ok && res.local_storage) applyLocalStorage(res.local_storage);
        const _ps = r.ok && res.ok ? formatParitySummary(res.parity_summary) : "";
        setMsg(r.ok && res.ok ? (res.empty ? res.message : `Restored! ${_ps || `${res.applied_count} category(ies)`}`) : (res.error || "Drive restore failed."), r.ok && res.ok ? "ok" : "err");
        if (r.ok && res.ok) await fetchStatus();
        render();
      });
      body.querySelector("#gsaGoogleOutBtn")?.addEventListener("click", async () => {
        await fetch("/api/account/google/signout", { method: "POST" });
        await fetchStatus();
        setMsg("Signed out of Google on this device.", "ok");
        render();
      });
      body.querySelector("#gsaSaveVaultBtn")?.addEventListener("click", async () => {
        const account_label = body.querySelector("#gsaLabelInput").value.trim();
        const passphrase = body.querySelector("#gsaPassInput").value;
        const sync_folder = body.querySelector("#gsaSyncDirInput").value.trim();
        if (passphrase.length < 6) { setMsg("Enter a passphrase with at least 6 characters.", "err"); render(); return; }
        state.busy = true; setMsg("Saving encrypted local backup…"); render();
        try {
          const r = await fetch("/api/account/vault/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ account_label, passphrase, sync_folder, categories: Array.from(state.selected) }) });
          const res = await safeJson(r);
          setMsg(r.ok && res.ok ? `Saved local encrypted backup (${res.cipher}).` : (res.error || "Could not save backup."), r.ok && res.ok ? "ok" : "err");
          if (r.ok && res.ok) await fetchStatus();
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
      body.querySelector("#gsaPullVaultBtn")?.addEventListener("click", async () => {
        const passphrase = body.querySelector("#gsaPassInput")?.value || "";
        if (!passphrase) { setMsg("Enter your backup passphrase first.", "err"); render(); return; }
        state.busy = true; setMsg("Restoring local backup…"); render();
        try {
          const r = await fetch("/api/account/vault/pull", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ passphrase, categories: Array.from(state.selected), force: true }) });
          const res = await safeJson(r);
          setMsg(r.ok && res.ok ? `Restored ${res.applied_count} category(ies).` : (res.error || "Could not unlock backup."), r.ok && res.ok ? "ok" : "err");
          if (r.ok && res.ok) await fetchStatus();
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
    } else if (state.tab === "clone") {
      const lanReady = !lan || lan.lan_ready !== false;
      const lanBanner = lanReady
        ? `<div class="gsa-banner ok"><span><strong>Ready for LAN connections</strong> · listening on <code>${esc(lan?.runtime_host || "0.0.0.0")}:${esc(lan?.port || 8420)}</code></span></div>`
        : `<div class="gsa-banner warn"><span><strong>Local-only mode:</strong> ${esc(lan.reason || "Other devices cannot connect yet.")}</span><button type="button" class="gsa-btn primary sm" id="gsaEnableLanBtn" ${state.busy ? "disabled" : ""}>Enable LAN Sharing</button></div>`;

      const peersHtml = state.peers === null
        ? ""
        : (state.peers.length === 0
          ? `<div class="gsa-muted" style="margin-top:6px;">No other Gemma Studio devices answered on your LAN yet. You can still type the address manually below.</div>`
          : `<div style="margin-top:6px;">${state.peers.map((p) => `<button type="button" class="gsa-peer-chip" data-url="${esc(p.host_url)}">${esc(p.name)} · <code>${esc(p.ip)}</code>${p.version ? ` (v${esc(p.version)})` : ""}</button>`).join("")}</div>`);

      body.innerHTML = `
        ${lanBanner}
        <div class="gsa-card" style="margin-top:0;">
          <strong>Share setup from any existing device (A, B, C, D… N)</strong>
          <div class="gsa-muted" style="margin-top:3px;">Generates a temporary 6-digit code. Each new device joins the same mesh additively—never overwriting existing peers—so you can pair as many computers as you have.</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
            <button type="button" class="gsa-btn primary" id="gsaGenQuickBtn" ${state.busy ? "disabled" : ""}>Generate 6-Digit Code</button>
            ${state.pairInfo ? `<button type="button" class="gsa-btn" id="gsaCopyUrlBtn">Copy Address</button>` : ""}
          </div>
          ${state.pairInfo ? `
            <div class="gsa-code-box">${esc(state.pairInfo.code)}</div>
            <div class="gsa-muted" style="text-align:center;margin-top:5px;">
              Address: <code>${esc(state.pairInfo.host_url)}</code> · <strong id="gsaPairCountdown">Expires in 10:00</strong>
            </div>
          ` : ""}
        </div>

        <div class="gsa-card">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <strong>Join a new device onto your cluster</strong>
            <button type="button" class="gsa-btn sm" id="gsaScanPeersBtn" ${state.scanningPeers ? "disabled" : ""}>${state.scanningPeers ? "Scanning LAN…" : "Find Nearby Devices"}</button>
          </div>
          ${peersHtml}
          <div class="gsa-row" style="margin-top:8px;">
            <label>
              <span class="gsa-muted">Other Device Address</span>
              <input type="text" class="gsa-input" id="gsaPeerUrl" placeholder="http://192.168.1.50:8420" />
            </label>
            <label>
              <span class="gsa-muted">6-Digit Code</span>
              <input type="text" class="gsa-input" id="gsaPeerCode" maxlength="6" placeholder="123456" />
            </label>
          </div>
          <button type="button" class="gsa-btn primary" id="gsaCloneBtn" style="margin-top:10px;" ${state.busy ? "disabled" : ""}>Copy Setup Here</button>
        </div>
        ${msgHtml}
      `;

      body.querySelector("#gsaEnableLanBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Updating service to allow LAN connections (0.0.0.0:8420)…"); render();
        try {
          const r = await fetch("/api/account/lan/enable", { method: "POST" });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.lan = res.readiness;
            setMsg("LAN sharing enabled! Service restarted on 0.0.0.0:8420.", "ok");
          } else {
            setMsg(res.detail || "Could not update service automatically.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; await fetchStatus().catch(() => {}); render(); }
      });

      body.querySelector("#gsaGenQuickBtn")?.addEventListener("click", async () => {
        state.busy = true; setMsg("Generating 6-digit code…"); render();
        try {
          const r = await fetch("/api/account/pair/create-quick", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ categories: Array.from(state.selected), local_storage: snapshotLocalStorage() }) });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            state.pairInfo = res;
            state.pairExpiresAt = Date.now() + (Number(res.expires_in_seconds || 600) * 1000);
            setMsg("Code ready! Enter the address & 6-digit code on the new device (works for B, C, D… N).", "ok");
          } else {
            setMsg(res.error || "Could not create pairing code.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); if (state.pairInfo) startCountdown(); }
      });

      body.querySelector("#gsaCopyUrlBtn")?.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(state.pairInfo.host_url);
          setMsg(`Copied ${state.pairInfo.host_url}`, "ok");
        } catch { setMsg("Copy the address shown below the code.", "warn"); }
        render();
      });

      body.querySelector("#gsaScanPeersBtn")?.addEventListener("click", async () => {
        state.scanningPeers = true; state.peers = null; render();
        try {
          const r = await fetch("/api/account/pair/discover");
          const res = await safeJson(r);
          state.peers = Array.isArray(res.peers) ? res.peers : [];
        } catch { state.peers = []; }
        finally { state.scanningPeers = false; render(); }
      });

      body.querySelectorAll(".gsa-peer-chip").forEach((chip) => {
        chip.addEventListener("click", () => {
          const inp = body.querySelector("#gsaPeerUrl");
          if (inp) inp.value = chip.dataset.url || "";
        });
      });

      body.querySelector("#gsaCloneBtn")?.addEventListener("click", async () => {
        const peer_url = body.querySelector("#gsaPeerUrl").value.trim();
        const code = body.querySelector("#gsaPeerCode").value.trim();
        if (!peer_url || !code) { setMsg("Enter both the other device's address and the 6-digit code.", "err"); render(); return; }
        state.busy = true; setMsg("Checking connection & copying setup over LAN…"); render();
        try {
          const r = await fetch("/api/account/pair/clone-from-peer", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ peer_url, code, passphrase: code, categories: Array.from(state.selected) }),
          });
          const res = await safeJson(r);
          if (r.ok && res.ok) {
            applyLocalStorage(res.local_storage);
            const summary = formatParitySummary(res.parity_summary);
            setMsg(`Full parity synced & mutually paired with ${res.source_device || peer_url}! ${summary ? "— " + summary : ""}`, "ok");
            await fetchStatus();
          } else {
            setMsg(res.error || "Could not copy setup from that device.", "err");
          }
        } catch (err) { setMsg(String(err), "err"); }
        finally { state.busy = false; render(); }
      });
    } else {
      const storageLabel = g.signed_in
        ? "Google Drive (hidden app folder)"
        : (st.vault_exists ? "Encrypted backup file on this computer" : "None yet (no backup saved)");
      const acctLabel = g.signed_in ? esc(g.email) : (st.account_label ? esc(st.account_label) : "Not connected");
      const lastBackup = st.last_synced_at ? new Date(st.last_synced_at).toLocaleString() : "Never";

      body.innerHTML = `
        <div class="gsa-card" style="margin-top:0;">
          <div class="gsa-kv"><span class="gsa-muted">Cloud Account</span><strong>${acctLabel}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Where Backups Are Stored</span><strong>${storageLabel}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Local Backup Lock</span><strong>${st.unlocked ? "Unlocked (RAM only)" : "Locked"}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Encryption</span><strong>${esc(st.cipher_backend || "aes-256-gcm")}</strong></div>
          <div class="gsa-kv"><span class="gsa-muted">Last Backup</span><strong>${lastBackup}</strong></div>
        </div>

        <div class="gsa-card">
          <div class="gsa-muted">This does <strong>not</strong> delete your Google Drive backups or your chats. It only resets what is stored on this computer.</div>
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;margin-top:10px;font-size:12.5px;">
            <input type="checkbox" id="gsaWipeCb" />
            <span>Also delete saved local API keys &amp; OAuth files from this computer</span>
          </label>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
            ${st.unlocked ? `<button type="button" class="gsa-btn" id="gsaLockBtn">Lock Backup Key</button>` : ""}
            ${g.signed_in ? `<button type="button" class="gsa-btn" id="gsaGoogleOutBtn3">Sign Out of Google</button>` : ""}
            <button type="button" class="gsa-btn danger" id="gsaUnlinkBtn">Reset Local Saved Credentials</button>
          </div>
        </div>
        ${msgHtml}
      `;
      body.querySelector("#gsaLockBtn")?.addEventListener("click", async () => {
        await fetch("/api/account/lock", { method: "POST" });
        await fetchStatus();
        setMsg("Backup key locked and cleared from memory.", "ok");
        render();
      });
      body.querySelector("#gsaGoogleOutBtn3")?.addEventListener("click", async () => {
        await fetch("/api/account/google/signout", { method: "POST" });
        await fetchStatus();
        setMsg("Signed out of Google on this computer.", "ok");
        render();
      });
      body.querySelector("#gsaUnlinkBtn")?.addEventListener("click", async () => {
        const wipe = !!body.querySelector("#gsaWipeCb")?.checked;
        await fetch("/api/account/google/signout", { method: "POST" }).catch(() => {});
        const r = await fetch("/api/account/unlink", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ wipe_local_secrets: wipe }),
        });
        const res = await safeJson(r);
        await fetchStatus();
        setMsg(wipe ? `Reset & removed ${(res.wiped_files || []).length} local credential file(s).` : "Local sync status reset. Your encrypted backups remain intact.", "ok");
        render();
      });
    }
  }

  window.openGemmaAccountSync = async (tab = "vault") => {
    state.tab = tab;
    state.msg = "";
    state.conflict = null;
    await fetchStatus().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  function mountTriggerButton() {
    if (document.getElementById("openAccountSyncBtn")) return;
    const anchor = document.querySelector("#openSetupWizardBtn") || document.querySelector("#modelSettingsBtn") || document.querySelector("#helpBtn");
    if (!anchor || !anchor.parentNode) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "openAccountSyncBtn";
    btn.className = "btn tiny-btn";
    btn.title = "Google Cloud Backup & Copy Setup Between Devices";
    btn.textContent = "Account & Sync";
    btn.addEventListener("click", () => window.openGemmaAccountSync("vault"));
    anchor.parentNode.insertBefore(btn, anchor);
  }

  setTimeout(mountTriggerButton, 900);
})();


/* === devices_enhancer.js === */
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


/* === devices_hub.js === */
/* Gemma Studio v10.5.2 — Section 3: Dedicated Top-Level Devices & Bench Hub (3-1..3-3)
 * Brings all Mesh, Ventoy USB, Gemma Bench, Account Sync & Cross-OS Connection
 * Doctor checks out of hidden sub-panels into one clean, un-hidden, responsive Hub.
 */
(() => {
  if (window.__GemmaDevicesHubLoaded) return;
  window.__GemmaDevicesHubLoaded = true;

  const state = {
    doctor: null,
    busy: false,
    msg: "",
  };

  function injectStyles() {
    if (document.getElementById("gsDevicesHubStyles")) return;
    const style = document.createElement("style");
    style.id = "gsDevicesHubStyles";
    style.textContent = `
      #gsHubBackdrop {
        position: fixed; inset: 0; z-index: 9550;
        background: rgba(6, 12, 24, 0.80); backdrop-filter: blur(7px);
        display: flex; align-items: center; justify-content: center; padding: 14px;
      }
      #gsHubBackdrop.hidden { display: none !important; }
      #gsHubModal {
        width: min(980px, 97vw); max-height: min(92vh, 800px);
        background: #0f1b2e; color: #eef3fb;
        border: 1px solid rgba(120, 170, 255, 0.28); border-radius: 16px;
        box-shadow: 0 26px 70px rgba(0,0,0,0.6);
        display: flex; flex-direction: column; overflow: hidden; font-family: inherit;
      }
      .gsh-head {
        display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
        padding: 14px 18px; border-bottom: 1px solid rgba(255,255,255,0.08);
        background: rgba(255,255,255,0.02);
      }
      .gsh-body { padding: 16px 18px; overflow-y: auto; flex: 1; }
      .gsh-grid {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 275px), 1fr)); gap: 12px;
      }
      .gsh-card {
        background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.09);
        border-radius: 12px; padding: 14px; display: flex; flex-direction: column; gap: 8px;
      }
      .gsh-card h4 { margin: 0; font-size: 13.5px; color: #eef3fb; }
      .gsh-muted { color: #9db0cb; font-size: 12px; line-height: 1.42; }
      .gsh-hint {
        padding: 7px 9px; border-radius: 8px; font-size: 11.5px;
        border: 1px solid rgba(245,158,11,0.42); background: rgba(245,158,11,0.10); color: #fde68a;
      }
      .gsh-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }
      .gsh-btn {
        padding: 7px 12px; border-radius: 8px; font-size: 12px; font-weight: 500; cursor: pointer;
        border: 1px solid rgba(255,255,255,0.18); background: rgba(255,255,255,0.07); color: #eef3fb;
      }
      .gsh-btn:hover { background: rgba(255,255,255,0.14); }
      .gsh-btn.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
      .gsh-btn.primary:hover { background: #1d4ed8; }
      .gsh-check-row {
        display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
        padding: 8px 10px; border-radius: 8px; background: rgba(0,0,0,0.2);
        border: 1px solid rgba(255,255,255,0.06); margin-top: 6px; font-size: 12px;
      }
      .gsh-badge {
        display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
        white-space: nowrap;
      }
      .gsh-badge.ok { background: rgba(22,163,74,0.22); color: #86efac; }
      .gsh-badge.warn { background: rgba(245,158,11,0.22); color: #fde68a; }
      .gsh-badge.fail { background: rgba(220,38,38,0.24); color: #fca5a5; }
      .gsh-badge.info { background: rgba(79,140,255,0.18); color: #bfdbfe; }
    `;
    document.head.appendChild(style);
  }

  async function fetchDoctor() {
    const r = await fetch("/api/system/connection-doctor");
    state.doctor = await r.json();
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsHubBackdrop");
    if (bd) return bd;
    bd = document.createElement("div");
    bd.id = "gsHubBackdrop";
    bd.className = "hidden";
    bd.innerHTML = `
      <div id="gsHubModal" role="dialog" aria-modal="true" aria-label="Devices and Bench Hub">
        <div class="gsh-head">
          <div>
            <strong style="font-size:15.5px;">Devices &amp; Bench Hub</strong>
            <div class="gsh-muted" id="gshSubtitle">LAN Mesh · Ventoy USB · Gemma Bench · Cross-OS Connection Doctor</div>
          </div>
          <div style="display:flex;gap:8px;">
            <button type="button" class="gsh-btn" id="gshRefreshBtn">↻ Re-run Doctor</button>
            <button type="button" class="gsh-btn" id="gshCloseBtn">Close</button>
          </div>
        </div>
        <div class="gsh-body" id="gshBody"></div>
      </div>
    `;
    document.body.appendChild(bd);
    bd.querySelector("#gshCloseBtn").addEventListener("click", () => bd.classList.add("hidden"));
    bd.querySelector("#gshRefreshBtn").addEventListener("click", async () => {
      state.busy = true;
      render();
      await fetchDoctor().catch(() => {});
      state.busy = false;
      render();
    });
    return bd;
  }

  function clickExisting(id) {
    const bd = document.getElementById("gsHubBackdrop");
    if (bd) bd.classList.add("hidden");
    document.getElementById(id)?.click();
  }

  function render() {
    const bd = ensureModal();
    const d = state.doctor || {};
    const sum = d.summary || {};
    const mounts = d.ventoy_mounts || [];
    const checks = d.checks || [];
    bd.querySelector("#gshSubtitle").textContent = d.os
      ? `${d.os} · LAN IP: ${d.lan_ip || "detecting…"} · ${sum.ok || 0} OK · ${sum.warn || 0} Warn · ${sum.fail || 0} Fail`
      : "Scanning all local & cross-OS connections…";

    const body = bd.querySelector("#gshBody");
    body.innerHTML = `
      <div class="gsh-grid">
        <div class="gsh-card">
          <h4>1. LAN Mesh &amp; Connected Nodes</h4>
          <div class="gsh-muted">Connect Linux, macOS, Windows, and Android/ARM64 nodes over USB-C / LAN (:8790) or clone settings seamlessly.</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshScanBtn">Scan USB / LAN</button>
            <button type="button" class="gsh-btn" id="gshAddNodeBtn">+ Add Node</button>
            <button type="button" class="gsh-btn" id="gshPairKitBtn">Pair Kit (.zip)</button>
            <button type="button" class="gsh-btn" id="gshAccountBtn">Account &amp; Sync</button>
          </div>
          <div class="gsh-hint">Tip: Make sure the Gemma node agent is running and port 8790 is allowed on your other device's firewall.</div>
        </div>

        <div class="gsh-card">
          <h4>2. Ventoy USB Tools</h4>
          <div class="gsh-muted">${mounts.length ? `Detected: <code>${mounts.join(", ")}</code>` : "Works across Linux (/run/media, /media, /mnt), macOS (/Volumes), and Windows (D:–Z:)."}</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshVentoySyncBtn">Sync Ventoy USB</button>
            <button type="button" class="gsh-btn" id="gshVentoyPushBtn">Push Model to USB</button>
          </div>
          ${mounts.length ? "" : `<div class="gsh-hint">No Ventoy USB mounted — plug in a USB drive labeled Ventoy (or containing Gemma_Models/).</div>`}
        </div>

        <div class="gsh-card">
          <h4>3. Gemma Bench Reports</h4>
          <div class="gsh-muted">Import diagnostic JSON/HTML/ZIP reports, compare Before vs. After diffs, or generate printable Customer Health Summaries.</div>
          <div class="gsh-actions">
            <button type="button" class="gsh-btn primary" id="gshImportBenchBtn">Import Bench</button>
            <button type="button" class="gsh-btn" id="gshDiffBenchBtn">Diff Reports</button>
            <button type="button" class="gsh-btn" id="gshCustSumBtn">Customer Summary</button>
          </div>
          ${mounts.length ? "" : `<div class="gsh-hint">No USB needed: clicking Import Bench automatically lets you browse a local report file.</div>`}
        </div>
      </div>

      <div class="gsh-card" style="margin-top:14px;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
          <h4 style="margin:0;">Cross-OS Connection Doctor (Failure-Point Audit)</h4>
          <button type="button" class="gsh-btn" id="gshRestartOllamaBtn">Restart Ollama Now</button>
        </div>
        ${state.busy ? `<div class="gsh-muted">Running connection checks…</div>` : ""}
        ${checks.map((c) => `
          <div class="gsh-check-row">
            <div>
              <strong>${c.label}</strong>
              <div class="gsh-muted">${c.detail}</div>
              ${c.hint ? `<div style="color:#fde68a;font-size:11px;margin-top:2px;">→ ${c.hint}</div>` : ""}
            </div>
            <span class="gsh-badge ${c.status}">${c.status.toUpperCase()}</span>
          </div>
        `).join("") || `<div class="gsh-muted">Click "Re-run Doctor" to check every connection point.</div>`}
      </div>
    `;

    body.querySelector("#gshScanBtn")?.addEventListener("click", () => clickExisting("meshScanBtn"));
    body.querySelector("#gshAddNodeBtn")?.addEventListener("click", () => clickExisting("meshAddToggleBtn"));
    body.querySelector("#gshPairKitBtn")?.addEventListener("click", () => clickExisting("meshExportKitBtn"));
    body.querySelector("#gshAccountBtn")?.addEventListener("click", () => {
      bd.classList.add("hidden");
      if (typeof window.openGemmaAccountSync === "function") window.openGemmaAccountSync("vault");
    });
    body.querySelector("#gshVentoySyncBtn")?.addEventListener("click", () => clickExisting("ventoySyncBtn"));
    body.querySelector("#gshVentoyPushBtn")?.addEventListener("click", () => clickExisting("ventoyPushModelBtn"));
    body.querySelector("#gshImportBenchBtn")?.addEventListener("click", () => clickExisting("benchImportBtn"));
    body.querySelector("#gshDiffBenchBtn")?.addEventListener("click", () => clickExisting("benchDiffBtn"));
    body.querySelector("#gshCustSumBtn")?.addEventListener("click", () => clickExisting("benchCustomerBtn"));
    body.querySelector("#gshRestartOllamaBtn")?.addEventListener("click", async () => {
      await fetch("/api/ollama/watchdog/restart-now", { method: "POST" }).catch(() => {});
      await fetchDoctor().catch(() => {});
      render();
    });
  }

  window.openGemmaDevicesHub = async () => {
    await fetchDoctor().catch(() => {});
    const bd = ensureModal();
    bd.classList.remove("hidden");
    render();
  };

  function mountTriggerButton() {
    if (document.getElementById("openDevicesHubBtn")) return;
    const anchor = document.querySelector("#openAccountSyncBtn") || document.querySelector("#openSetupWizardBtn") || document.querySelector("#modelSettingsBtn");
    if (!anchor || !anchor.parentNode) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "openDevicesHubBtn";
    btn.className = "btn tiny-btn";
    btn.title = "Open Devices, Ventoy USB, Bench Reports & Connection Doctor";
    btn.textContent = "Devices & Bench";
    btn.addEventListener("click", () => window.openGemmaDevicesHub());
    anchor.parentNode.insertBefore(btn, anchor);
  }

  setTimeout(mountTriggerButton, 1000);
})();


/* === home_pair_bar.js === */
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


/* === pwa_client.js === */
/* Gemma Studio v10.5.2 PWA Client (Meta Quest 3/3S + iPhone Safari + Desktop) */
(function () {
  'use strict';

  const ua = navigator.userAgent || '';
  const isQuest = /OculusBrowser|Quest/i.test(ua);
  const isIOS = /iPhone|iPad|iPod/i.test(ua) && !window.MSStream;
  const isStandalone = (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true;

  if (isQuest) document.documentElement.classList.add('device-quest');
  if (isIOS) document.documentElement.classList.add('device-ios');
  if (isStandalone) document.documentElement.classList.add('pwa-standalone');

  // Register root-scoped service worker on secure contexts (HTTPS or localhost)
  const isSecure = window.isSecureContext || location.hostname === 'localhost' || location.hostname === '127.0.0.1';
  if ('serviceWorker' in navigator && isSecure) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {});
    });
  }

  let deferredPrompt = null;

  function showInstallPill(label, onClick, dismissKey) {
    if (localStorage.getItem(dismissKey) === '1' || document.getElementById('gemmaPwaPill')) return;
    const pill = document.createElement('div');
    pill.id = 'gemmaPwaPill';
    pill.style.cssText = 'position:fixed;bottom:66px;right:16px;z-index:10150;display:flex;align-items:center;gap:8px;background:#0f172a;color:#f1f5f9;border:1px solid #0d9488;border-radius:999px;padding:8px 12px 8px 14px;font-size:13px;font-family:inherit;box-shadow:0 8px 24px rgba(0,0,0,0.4);max-width:calc(100vw - 28px);';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = label;
    btn.style.cssText = 'background:#0d9488;color:#ffffff;border:none;border-radius:999px;padding:6px 12px;font-weight:600;font-size:12.5px;cursor:pointer;white-space:nowrap;';
    btn.addEventListener('click', onClick);
    const close = document.createElement('button');
    close.type = 'button';
    close.textContent = '×';
    close.setAttribute('aria-label', 'Dismiss');
    close.style.cssText = 'background:transparent;color:#94a3b8;border:none;font-size:18px;line-height:1;cursor:pointer;padding:0 4px;';
    close.addEventListener('click', () => {
      localStorage.setItem(dismissKey, '1');
      pill.remove();
    });
    pill.appendChild(btn);
    pill.appendChild(close);
    document.body.appendChild(pill);
  }

  const isLocalHost = location.hostname === '127.0.0.1' || location.hostname === 'localhost' || location.hostname === '[::1]';
  if (isLocalHost) {
    document.documentElement.classList.add('gemma-local-desktop');
  }

  // Chromium / Meta Quest Browser install event (NEVER show on localhost desktop where Studio is already installed)
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    if (isLocalHost || isStandalone) return;
    const txt = isQuest ? 'Install on Quest Home' : 'Install Gemma Studio';
    showInstallPill(txt, async () => {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      try { await deferredPrompt.userChoice; } catch (_) {}
      deferredPrompt = null;
      const el = document.getElementById('gemmaPwaPill');
      if (el) el.remove();
    }, 'gemma_pwa_dismiss_install');
  });

  // iPhone / iPad Safari gentle tip (only when not already added to Home Screen)
  if (isIOS && !isStandalone) {
    window.addEventListener('load', () => {
      setTimeout(() => {
        showInstallPill('Add to Home Screen Tip', () => {
          alert('In Safari on iPhone/iPad:\n\n1. Tap the Share icon (square with arrow)\n2. Scroll down and tap "Add to Home Screen"\n3. Tap "Add"\n\nGemma Studio will launch full-screen like a native app and use your mesh over LAN or Tailscale.');
        }, 'gemma_pwa_dismiss_ios');
      }, 2500);
    });
  }

  window.GemmaPWA = { isQuest, isIOS, isStandalone, isSecure };
})();


/* === closet_dashboard.js === */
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


/* === beginner_setup.js === */
/* Gemma Suite v10.5.2 — Simple/Pro Mode Toggle & Guided Beginner Setup Drawer */
(() => {
  const CSS = `
    body.gemma-simple-mode #closetDashboardPanel,
    body.gemma-simple-mode [data-pro-only="true"] { display: none !important; }
    #gsBeginnerBar {
      position: fixed; right: 14px; bottom: 14px; z-index: 9990;
      display: flex; gap: 6px; align-items: center; font-family: system-ui, sans-serif;
    }
    #gsBeginnerBar button {
      border: 1px solid rgba(148,163,184,.35); border-radius: 999px;
      padding: 6px 12px; font-size: 12px; font-weight: 600; cursor: pointer;
      background: #0f172a; color: #f8fafc; box-shadow: 0 2px 8px rgba(0,0,0,.28);
    }
    #gsBeginnerBar button.gs-active { background: #0f766e; border-color: #14b8a6; }
    #gsBeginnerDrawer {
      position: fixed; right: 14px; bottom: 54px; z-index: 9991;
      width: min(440px, calc(100vw - 28px)); max-height: 75vh; overflow-y: auto;
      background: #0f172a; color: #e2e8f0; border: 1px solid #334155;
      border-radius: 14px; padding: 14px; font-family: system-ui, sans-serif;
      font-size: 12.5px; box-shadow: 0 12px 32px rgba(0,0,0,.45); display: none;
    }
    #gsBeginnerDrawer h4 { margin: 8px 0 4px; color: #5eead4; font-size: 13px; }
    #gsBeginnerDrawer .gs-card {
      background: #1e293b; border: 1px solid #334155; border-radius: 9px;
      padding: 8px 10px; margin: 6px 0;
    }
    #gsBeginnerDrawer code {
      display: block; background: #020617; color: #cbd5e1; padding: 5px 7px;
      border-radius: 6px; font-size: 11px; margin-top: 4px; word-break: break-all;
    }
  `;
  const style = document.createElement("style");
  style.textContent = CSS;
  document.head.appendChild(style);

  function applyMode(mode) {
    window.GemmaSetUiMode = (m) => { applyMode(m); localStorage.setItem('gemma_ui_mode', m); fetch('/api/system/ui-mode', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: m }) }).catch(() => {}); };
    const isSimple = mode === "simple";
    document.body.classList.toggle("gemma-simple-mode", isSimple);
    try { localStorage.setItem("gemma_ui_mode", mode); } catch (_) {}
    const btn = document.getElementById("gsModeBtn");
    if (btn) {
      btn.textContent = isSimple ? "Mode: Simple" : "Mode: Pro";
      btn.classList.toggle("gs-active", isSimple);
    }
  }

  async function toggleMode() {
    const next = document.body.classList.contains("gemma-simple-mode") ? "pro" : "simple";
    applyMode(next);
    try {
      await fetch("/api/system/ui-mode", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: next }),
      });
    } catch (_) {}
  }

  async function loadDrawerData() {
    const body = document.getElementById("gsDrawerBody");
    if (!body) return;
    body.textContent = "Loading setup recommendations...";
    try {
      const [rec, cards, fw] = await Promise.all([
        fetch("/api/setup/recommend-model").then(r => r.json()),
        fetch("/api/setup/add-device-cards").then(r => r.json()),
        fetch("/api/setup/firewall-check").then(r => r.json()),
      ]);
      const cardHtml = (cards.cards || []).map(c =>
        `<div class="gs-card"><strong>${c.title}</strong> <span style="opacity:.75">(${c.badge})</span><div style="margin-top:3px;opacity:.9">${c.steps}</div><code>${c.command}</code></div>`
      ).join("");
      const fwCmds = (fw.fix_commands || []).map(cmd => `<code>${cmd}</code>`).join("") ||
        `<div style="color:#5eead4">Ports 8420 &amp; 8790 look clear (${fw.firewall}).</div>`;
      body.innerHTML = `
        <h4>Auto-Pick Best Model (${rec.ram_gb} GB RAM · ${rec.free_disk_gb} GB free)</h4>
        <div class="gs-card"><strong>${rec.fast_pick.label}:</strong> ${rec.fast_pick.model} (~${rec.fast_pick.approx_gb} GB)<div>${rec.fast_pick.why}</div><code>${rec.fast_pick.pull_cmd}</code></div>
        <div class="gs-card"><strong>${rec.smart_pick.label}:</strong> ${rec.smart_pick.model} (~${rec.smart_pick.approx_gb} GB)<div>${rec.smart_pick.why}</div><code>${rec.smart_pick.pull_cmd}</code></div>
        <h4>Add a Device</h4>
        ${cardHtml}
        <h4>Firewall &amp; Port Helper (${fw.os} · ${fw.firewall})</h4>
        <div class="gs-card">${fwCmds}</div>
      `;
    } catch (e) {
      body.textContent = "Could not load setup helper: " + e;
    }
  }

  function mount() {
    if (document.getElementById("gsBeginnerBar")) return;
    const bar = document.createElement("div");
    bar.id = "gsBeginnerBar";
    bar.innerHTML = `<button id="gsModeBtn" title="Switch Simple vs Pro UI">Mode: Pro</button><button id="gsQuickBtn">Quick Setup</button>`;
    document.body.appendChild(bar);

    const drawer = document.createElement("div");
    drawer.id = "gsBeginnerDrawer";
    drawer.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><strong>Gemma Suite v10.5.2 Quick Setup</strong><button id="gsCloseBtn" style="background:none;border:none;color:#94a3b8;font-size:16px;cursor:pointer">&times;</button></div><div id="gsDrawerBody"></div>`;
    document.body.appendChild(drawer);

    document.getElementById("gsModeBtn").onclick = toggleMode;
    document.getElementById("gsQuickBtn").onclick = () => {
      const open = drawer.style.display === "block";
      drawer.style.display = open ? "none" : "block";
      if (!open) loadDrawerData();
    };
    document.getElementById("gsCloseBtn").onclick = () => { drawer.style.display = "none"; };

    const saved = (() => { try { return localStorage.getItem("gemma_ui_mode"); } catch (_) { return null; } })();
    if (saved) applyMode(saved);
    fetch("/api/system/ui-mode").then(r => r.json()).then(d => { if (d && d.mode) applyMode(d.mode); }).catch(() => {});
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();


/* === egpu_panel.js === */
/* Gemma Suite v10.5.2 — eGPU Status & Safe Undock Button (Pro Mode) */
(() => {
  function mount() {
    const bar = document.getElementById("gsBeginnerBar");
    if (!bar || document.getElementById("gsUndockBtn")) return;
    const btn = document.createElement("button");
    btn.id = "gsUndockBtn";
    btn.setAttribute("data-pro-only", "true");
    btn.title = "Unload active models from eGPU/GPU VRAM before unplugging";
    btn.textContent = "Safe Undock eGPU";
    btn.onclick = async () => {
      btn.textContent = "Unloading VRAM...";
      try {
        const res = await fetch("/api/egpu/safe-undock", { method: "POST" }).then(r => r.json());
        btn.textContent = res.safe_to_disconnect ? "Safe to Unplug" : "Check VRAM";
        setTimeout(() => { btn.textContent = "Safe Undock eGPU"; }, 4000);
      } catch (_) {
        btn.textContent = "Safe Undock eGPU";
      }
    };
    bar.insertBefore(btn, bar.firstChild);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 150);
})();


/* === compute_balance.js === */
/* Gemma Suite v10.5.2 — 5-Stop Compute Balance Slider, Per-Message Quick Override & Pro Transparency */
(() => {
  const DEFAULT_STOPS = [
    { id: "local_only", index: 0, label: "Local Only", short_label: "Local", cloud_pct: 0, plain_summary: "100% private on your devices. Nothing leaves your home network.", color: "#10b981" },
    { id: "local_first", index: 1, label: "Local First", short_label: "Mostly Local", cloud_pct: 25, plain_summary: "Uses your local cluster first; only asks Gemini for very large files or hard tasks.", color: "#3b82f6" },
    { id: "smart_hybrid", index: 2, label: "Smart Hybrid", short_label: "Hybrid", cloud_pct: 50, plain_summary: "Best default: fast local answers for everyday chats, Gemini for heavy reasoning or web.", color: "#8b5cf6" },
    { id: "gemini_first", index: 3, label: "Gemini First", short_label: "Mostly Gemini", cloud_pct: 75, plain_summary: "Uses Gemini for top quality; drops back to your local cluster for quick/offline chats.", color: "#f59e0b" },
    { id: "gemini_only", index: 4, label: "Gemini Only", short_label: "Gemini", cloud_pct: 100, plain_summary: "Always routes to Gemini cloud for maximum capability.", color: "#ef4444" },
  ];

  let state = { stop: "smart_hybrid", pro_transparency: false, override: "default", stops: DEFAULT_STOPS };

  function injectStyles() {
    if (document.getElementById("gsBalanceStyles")) return;
    const style = document.createElement("style");
    style.id = "gsBalanceStyles";
    style.textContent = `
      #gsBalanceBar {
        display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px;
        padding: 8px 12px; margin: 6px 0; border-radius: 10px;
        background: rgba(139,92,246,0.08); border: 1px solid rgba(139,92,246,0.28);
        font-size: 12px; line-height: 1.3;
      }
      #gsBalanceBar .gs-bal-slider { width: 145px; accent-color: #8b5cf6; cursor: pointer; }
      #gsBalanceBar .gs-bal-pill {
        padding: 2px 8px; border-radius: 999px; font-weight: 600; color: #fff; background: #8b5cf6;
      }
      #gsBalanceBar .gs-bal-desc { opacity: 0.85; max-width: 340px; }
      #gsBalanceBar .gs-ov-btn {
        border: 1px solid rgba(148,163,184,0.35); background: transparent; color: inherit;
        border-radius: 999px; padding: 2px 8px; font-size: 11px; cursor: pointer;
      }
      #gsBalanceBar .gs-ov-btn.active { background: #6366f1; color: #fff; border-color: #6366f1; }
      #gsBalanceWhy {
        width: 100%; padding: 5px 8px; border-radius: 7px; font-size: 11px;
        background: rgba(15,23,42,0.16); border: 1px dashed rgba(139,92,246,0.4); display: none;
      }
      #gsBalanceWhy.visible { display: block; }
    `;
    document.head.appendChild(style);
  }

  function currentStop() {
    return state.stops.find(s => s.id === state.stop) || state.stops[2];
  }

  async function savePrefs(payload) {
    try {
      const res = await fetch("/api/compute-balance", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(r => r.json());
      if (res && res.ok) {
        state.stop = res.stop;
        state.pro_transparency = !!res.pro_transparency;
        if (Array.isArray(res.stops)) state.stops = res.stops;
      }
    } catch (_) {}
    render();
  }

  async function refreshWhy(samplePrompt) {
    const whyEl = document.getElementById("gsBalanceWhy");
    if (!whyEl) return;
    if (!state.pro_transparency) {
      whyEl.classList.remove("visible");
      return;
    }
    try {
      const res = await fetch("/api/compute-balance/route", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: samplePrompt || "", override: state.override }),
      }).then(r => r.json());
      if (res && res.ok) {
        whyEl.textContent = `Why ${res.target.toUpperCase()}? ${res.reason} (${res.split_hint})`;
        whyEl.classList.add("visible");
      }
    } catch (_) {}
  }

  function render() {
    const bar = document.getElementById("gsBalanceBar");
    if (!bar) return;
    const info = currentStop();
    const slider = bar.querySelector("#gsBalanceSlider");
    const pill = bar.querySelector("#gsBalancePill");
    const desc = bar.querySelector("#gsBalanceDesc");
    const whyToggle = bar.querySelector("#gsWhyToggle");
    if (slider) slider.value = String(info.index);
    if (pill) {
      pill.textContent = info.label;
      pill.style.background = info.color || "#8b5cf6";
    }
    if (desc) desc.textContent = info.plain_summary;
    if (whyToggle) whyToggle.checked = !!state.pro_transparency;
    bar.querySelectorAll(".gs-ov-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.ov === state.override);
    });
    window.__gemmaBalanceOverride = state.override;
    refreshWhy();
  }

  async function mount() {
    injectStyles();
    if (document.getElementById("gsBalanceBar")) return;
    const anchor = document.getElementById("gsBeginnerBar") || document.body;
    const bar = document.createElement("div");
    bar.id = "gsBalanceBar";
    bar.innerHTML = `
      <strong style="white-space:nowrap;">Compute Balance</strong>
      <input id="gsBalanceSlider" class="gs-bal-slider" type="range" min="0" max="4" step="1" value="2" aria-label="Compute Balance Slider" />
      <span id="gsBalancePill" class="gs-bal-pill">Smart Hybrid</span>
      <span id="gsBalanceDesc" class="gs-bal-desc"></span>
      <span style="display:inline-flex;align-items:center;gap:4px;margin-left:auto;">
        <span style="opacity:0.75;">Next msg:</span>
        <button type="button" class="gs-ov-btn active" data-ov="default">Auto</button>
        <button type="button" class="gs-ov-btn" data-ov="local">Local</button>
        <button type="button" class="gs-ov-btn" data-ov="hybrid">Hybrid</button>
        <button type="button" class="gs-ov-btn" data-ov="gemini">Gemini</button>
      </span>
      <label data-pro-only="true" style="display:inline-flex;align-items:center;gap:4px;cursor:pointer;">
        <input id="gsWhyToggle" type="checkbox" /> Why Hybrid?
      </label>
      <div id="gsBalanceWhy"></div>
    `;
    if (anchor === document.body) {
      anchor.insertBefore(bar, anchor.firstChild);
    } else if (anchor.parentNode) {
      anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    }

    bar.querySelector("#gsBalanceSlider").addEventListener("input", e => {
      const idx = parseInt(e.target.value, 10);
      const picked = state.stops[idx] || state.stops[2];
      state.stop = picked.id;
      render();
    });
    bar.querySelector("#gsBalanceSlider").addEventListener("change", e => {
      const idx = parseInt(e.target.value, 10);
      savePrefs({ index: idx });
    });
    bar.querySelectorAll(".gs-ov-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        state.override = btn.dataset.ov || "default";
        render();
      });
    });
    bar.querySelector("#gsWhyToggle").addEventListener("change", e => {
      savePrefs({ pro_transparency: !!e.target.checked });
    });

    try {
      const res = await fetch("/api/compute-balance").then(r => r.json());
      if (res && res.ok) {
        state.stop = res.stop || "smart_hybrid";
        state.pro_transparency = !!res.pro_transparency;
        if (Array.isArray(res.stops)) state.stops = res.stops;
      }
    } catch (_) {}
    render();
  }

  window.gemmaComputeBalance = {
    getOverride: () => state.override,
    resetOverride: () => { state.override = "default"; render(); },
    refreshWhy,
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 160);
})();


/* === swarm_panel.js === */
/* Gemma Suite v10.5.2 — Swarm Mesh Mode Quick Chip & Pro Node-Contribution Trace */
(() => {
  function injectSwarmStyles() {
    if (document.getElementById("gsSwarmStyles")) return;
    const style = document.createElement("style");
    style.id = "gsSwarmStyles";
    style.textContent = `
      #gsSwarmTrace {
        display: none; margin: 6px 0; padding: 8px 12px; border-radius: 10px;
        background: rgba(14,165,233,0.08); border: 1px solid rgba(14,165,233,0.3);
        font-size: 11.5px; line-height: 1.35;
      }
      #gsSwarmTrace.visible { display: block; }
      #gsSwarmTrace .gs-sw-row {
        display: flex; justify-content: space-between; gap: 10px;
        padding: 3px 0; border-bottom: 1px dashed rgba(148,163,184,0.25);
      }
      #gsSwarmTrace .gs-sw-row:last-child { border-bottom: none; }
      #gsSwarmBtn.active { background: #0284c7; color: #fff; border-color: #0284c7; }
    `;
    document.head.appendChild(style);
  }

  async function previewSwarmPlan() {
    const trace = document.getElementById("gsSwarmTrace");
    if (!trace) return;
    trace.classList.add("visible");
    trace.textContent = "Planning specialist swarm...";
    try {
      const res = await fetch("/api/swarm/plan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: "Write a FastAPI endpoint and draft user notes with edge cases", preferred_mode: "swarm" }),
      }).then(r => r.json());
      const rows = (res.subtasks || []).map(t =>
        `<div class="gs-sw-row"><span><b>${t.id}</b> [${t.specialty}] &rarr; ${t.node} (${t.model})</span><span>${t.rtt_ms || 0} ms</span></div>`
      ).join("");
      trace.innerHTML = `<strong>Swarm Mode Trace:</strong> ${res.reason || "Ready"}${rows || "<div>No online specialist peers yet — falls back cleanly to local master.</div>"}`;
    } catch (_) {
      trace.textContent = "Swarm trace unavailable (backend offline).";
    }
  }

  function mount() {
    injectSwarmStyles();
    const balBar = document.getElementById("gsBalanceBar");
    if (!balBar || document.getElementById("gsSwarmBtn")) return;
    const btn = document.createElement("button");
    btn.id = "gsSwarmBtn";
    btn.type = "button";
    btn.className = "gs-ov-btn";
    btn.textContent = "Swarm";
    btn.title = "Split multi-part prompts across specialist mesh nodes and synthesize on master";
    btn.addEventListener("click", () => {
      const active = btn.classList.toggle("active");
      window.__gemmaSwarmMode = active ? "swarm" : "auto";
      if (active) previewSwarmPlan();
      else {
        const trace = document.getElementById("gsSwarmTrace");
        if (trace) trace.classList.remove("visible");
      }
    });
    const ovGroup = balBar.querySelector(".gs-ov-btn")?.parentNode;
    if (ovGroup) ovGroup.appendChild(btn);

    if (!document.getElementById("gsSwarmTrace")) {
      const trace = document.createElement("div");
      trace.id = "gsSwarmTrace";
      trace.setAttribute("data-pro-only", "true");
      balBar.parentNode?.insertBefore(trace, balBar.nextSibling);
    }
  }

  window.gemmaSwarm = {
    previewPlan: previewSwarmPlan,
    isActive: () => window.__gemmaSwarmMode === "swarm",
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 220);
})();


/* === telemetry_panel.js === */
/* Gemma Suite v10.5.2 — Pro Mode Token & Cache Meter + Workload Dispersal Attribution */
(() => {
  function injectStyles() {
    if (document.getElementById("gsTelemetryStyles")) return;
    const style = document.createElement("style");
    style.id = "gsTelemetryStyles";
    style.textContent = `
      #gsTelemetryPanel {
        margin: 6px 0; padding: 10px 12px; border-radius: 10px;
        background: rgba(16,185,129,0.07); border: 1px solid rgba(16,185,129,0.28);
        font-size: 11.5px; line-height: 1.35;
      }
      #gsTelemetryPanel .gs-tm-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
      #gsTelemetryPanel .gs-tm-kpi { font-weight: 600; }
      #gsTelemetryPanel .gs-disp-bar {
        height: 6px; border-radius: 999px; background: rgba(148,163,184,0.25); overflow: hidden; margin-top: 3px;
      }
      #gsTelemetryPanel .gs-disp-fill { height: 100%; background: #10b981; border-radius: 999px; }
      #gsTelemetryPanel .gs-disp-item { margin-top: 5px; }
    `;
    document.head.appendChild(style);
  }

  async function refresh() {
    const el = document.getElementById("gsTelemetryPanel");
    if (!el) return;
    try {
      const [tm, dp] = await Promise.all([
        fetch("/api/tokens/metrics").then(r => r.json()),
        fetch("/api/workload/dispersal").then(r => r.json()),
      ]);
      const nodeRows = (dp.nodes || []).slice(0, 5).map(n => `
        <div class="gs-disp-item">
          <div style="display:flex;justify-content:space-between;">
            <span><b>${n.node}</b> &middot; ${(n.models || []).join(", ")} [${(n.specialties || []).join("/")}]</span>
            <span>${n.share_pct}% (${n.tasks} tasks &middot; ${n.avg_latency_ms} ms)</span>
          </div>
          <div class="gs-disp-bar"><div class="gs-disp-fill" style="width:${Math.min(100, n.share_pct)}%"></div></div>
        </div>
      `).join("");
      const recent = (dp.recent || []).slice(0, 4).map(r =>
        `<div style="opacity:0.85;">&bull; <b>${r.node}</b> (${r.model}) &rarr; ${r.task_label} <i>[${r.specialty}, ${r.latency_ms} ms]</i></div>`
      ).join("");
      el.innerHTML = `
        <div class="gs-tm-row">
          <span class="gs-tm-kpi">Token &amp; Cache Meter</span>
          <span>Saved: <b>${tm.total_saved_tokens || 0}</b> tok</span>
          <span>Cache Hit: <b>${tm.cache_hit_rate_pct || 0}%</b></span>
          <span>Cloud Avoided: <b>${tm.cloud_tokens_avoided || 0}</b></span>
          <span>Compression: <b>${tm.compression_saved_tokens || 0}</b></span>
          <button type="button" id="gsTmRefresh" style="margin-left:auto;cursor:pointer;font-size:11px;padding:2px 8px;border-radius:6px;border:1px solid rgba(148,163,184,0.4);background:transparent;color:inherit;">Refresh</button>
        </div>
        <div style="margin-top:6px;">
          <strong>Workload Dispersal (${dp.total_tasks || 0} tasks)</strong>
          ${nodeRows || "<div style='opacity:0.75;margin-top:2px;'>No node tasks recorded yet — run a Swarm or local turn to see attribution.</div>"}
          ${recent ? `<div style="margin-top:6px;"><strong>Recent Attribution:</strong>${recent}</div>` : ""}
        </div>
      `;
      const btn = document.getElementById("gsTmRefresh");
      if (btn) btn.onclick = refresh;
    } catch (_) {
      el.textContent = "Token & Workload Telemetry unavailable (backend offline).";
    }
  }

  function mount() {
    injectStyles();
    if (document.getElementById("gsTelemetryPanel")) return;
    const anchor = document.getElementById("gsSwarmTrace") || document.getElementById("gsBalanceBar") || document.body;
    const panel = document.createElement("div");
    panel.id = "gsTelemetryPanel";
    panel.setAttribute("data-pro-only", "true");
    if (anchor === document.body) anchor.insertBefore(panel, anchor.firstChild);
    else anchor.parentNode?.insertBefore(panel, anchor.nextSibling);
    refresh();
  }

  window.gemmaTelemetry = { refresh };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else setTimeout(mount, 260);
})();


/* === ui_shell_v912.js === */
/* Gemma Suite v10.5.2 — Unified Home Deck, Non-Overlapping Tools Menu & Global Toasts */
(() => {
  if (window.__GemmaUiShell912Loaded) return;
  window.__GemmaUiShell912Loaded = true;

  // --- Global Toast Feedback ---
  function ensureToastStack() {
    let s = document.getElementById("gsToastStack");
    if (!s) {
      s = document.createElement("div");
      s.id = "gsToastStack";
      s.setAttribute("aria-live", "polite");
      document.body.appendChild(s);
    }
    return s;
  }

  window.GemmaToast = function (message, type = "info", durationMs = 3600) {
    const stack = ensureToastStack();
    const icons = { ok: "✓", warn: "!", err: "✕", info: "i" };
    const t = document.createElement("div");
    t.className = `gs912-toast ${type}`;
    t.innerHTML = `<span style="font-weight:800;">${icons[type] || "i"}</span><span></span>`;
    t.lastChild.textContent = String(message || "");
    stack.appendChild(t);
    setTimeout(() => {
      t.style.opacity = "0";
      t.style.transition = "opacity 0.2s";
      setTimeout(() => t.remove(), 220);
    }, durationMs);
  };

  // --- Single Collapsible Tabbed Quick-Controls Deck ---
  const DECK_OPEN_KEY = "gemma_v912_deck_open";
  const DECK_TAB_KEY = "gemma_v912_deck_tab";

  function getDeckState() {
    const open = localStorage.getItem(DECK_OPEN_KEY) === "1"; // collapsed by default
    const tab = localStorage.getItem(DECK_TAB_KEY) || "pair";
    return { open, tab };
  }

  function setDeckState(open, tab) {
    const deck = document.getElementById("gsHomeDeck");
    if (!deck) return;
    deck.classList.toggle("open", !!open);
    localStorage.setItem(DECK_OPEN_KEY, open ? "1" : "0");
    if (tab) localStorage.setItem(DECK_TAB_KEY, tab);
    const activeTab = tab || localStorage.getItem(DECK_TAB_KEY) || "pair";
    const toggle = deck.querySelector(".gs912-deck-toggle");
    if (toggle) toggle.textContent = open ? "Quick Controls ▴" : "Quick Controls ▾";
    deck.querySelectorAll(".gs912-tab").forEach((b) => {
      b.classList.toggle("active", open && b.dataset.tab === activeTab);
    });
    deck.querySelectorAll(".gs912-pane").forEach((p) => {
      p.classList.toggle("active", p.dataset.pane === activeTab);
    });
  }

  function ensureHomeDeck() {
    let deck = document.getElementById("gsHomeDeck");
    if (deck) return deck;
    deck = document.createElement("section");
    deck.id = "gsHomeDeck";
    deck.setAttribute("aria-label", "Quick Controls");
    deck.innerHTML = `
      <div id="gsHomeDeckBar">
        <button type="button" class="gs912-deck-toggle" id="gsDeckToggleBtn">Quick Controls ▾</button>
        <div class="gs912-tabs" role="tablist">
          <button type="button" class="gs912-tab" data-tab="pair" role="tab">Pair &amp; Sync</button>
          <button type="button" class="gs912-tab" data-tab="compute" role="tab">Compute</button>
          <button type="button" class="gs912-tab" data-tab="swarm" role="tab">Swarm</button>
          <button type="button" class="gs912-tab" data-tab="telemetry" role="tab">Telemetry</button>
        </div>
        <div id="gsModeSeg" role="radiogroup" aria-label="Interface Complexity">
          <button type="button" class="gs9141-seg-btn" data-tier="beginner" title="Beginner: super simple, zero jargon, 4 Quick-Start Cards">Beginner</button>
          <button type="button" class="gs9141-seg-btn" data-tier="standard" title="Standard: clean everyday workspace">Standard</button>
          <button type="button" class="gs9141-seg-btn" data-tier="pro" title="Pro Mode: all dials, Swarm trace, telemetry &amp; eGPU controls">Pro</button>
        </div>
      </div>
      <div id="gsHomeDeckBody">
        <div class="gs912-pane" data-pane="pair" id="gsPanePair"></div>
        <div class="gs912-pane" data-pane="compute" id="gsPaneCompute"></div>
        <div class="gs912-pane" data-pane="swarm" id="gsPaneSwarm"></div>
        <div class="gs912-pane" data-pane="telemetry" id="gsPaneTelemetry"></div>
      </div>
    `;
    const topbar = document.querySelector("header.topbar") || document.querySelector(".topbar");
    if (topbar && topbar.parentNode) {
      topbar.parentNode.insertBefore(deck, topbar.nextSibling);
    } else {
      document.body.prepend(deck);
    }

    deck.querySelector("#gsDeckToggleBtn").addEventListener("click", () => {
      const st = getDeckState();
      setDeckState(!st.open, st.tab);
    });
    deck.querySelectorAll(".gs912-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        const st = getDeckState();
        const sameOpen = st.open && st.tab === btn.dataset.tab;
        setDeckState(!sameOpen, btn.dataset.tab);
      });
    });

    deck.querySelectorAll("#gsModeSeg .gs9141-seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => applyUiTier(btn.dataset.tier, true, true));
    });
    const st = getDeckState();
    setDeckState(st.open, st.tab);
    applyUiTier(getUiTier(), false, false);
    return deck;
  }

  function adoptWidgetsIntoDeck() {
    ensureHomeDeck();
    const mapping = [
      ["gsHomePairBar", "gsPanePair"],
      ["gsBalanceBar", "gsPaneCompute"],
      ["gsSwarmTrace", "gsPaneSwarm"],
      ["gsTelemetryPanel", "gsPaneTelemetry"],
    ];
    for (const [srcId, paneId] of mapping) {
      const el = document.getElementById(srcId);
      const pane = document.getElementById(paneId);
      if (el && pane && el.parentElement !== pane) {
        pane.appendChild(el);
      }
    }
    updateModeBadge();
  }


  const TIER_KEY = "gemma_ui_tier";
  const TIER_LABELS = { beginner: "Beginner", standard: "Standard", pro: "Pro" };
  const TIER_ALIASES = { kid: "beginner", basic: "standard", beginner: "beginner", standard: "standard", pro: "pro" };

  function getUiTier() {
    const saved = localStorage.getItem(TIER_KEY);
    if (saved && TIER_ALIASES[saved]) return TIER_ALIASES[saved];
    const oldMode = localStorage.getItem("gemma_ui_mode");
    return oldMode === "pro" ? "pro" : "standard";
  }

  function applyUiTier(tier, notify = false, syncBackend = false) {
    const t = TIER_ALIASES[tier] || "standard";
    localStorage.setItem(TIER_KEY, t);
    const simpleMode = t === "beginner";
    localStorage.setItem("gemma_ui_mode", simpleMode ? "simple" : "pro");
    document.body.classList.remove(
      "gemma-tier-kid", "gemma-tier-basic",
      "gemma-tier-beginner", "gemma-tier-standard", "gemma-tier-pro"
    );
    document.body.classList.add(`gemma-tier-${t}`);
    document.body.classList.toggle("gemma-simple-mode", simpleMode);

    document.querySelectorAll("#gsModeSeg .gs9141-seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tier === t);
      b.setAttribute("aria-checked", b.dataset.tier === t ? "true" : "false");
    });

    const modeSub = document.getElementById("gsMenuModeSub");
    if (modeSub) modeSub.textContent = `${TIER_LABELS[t]} → next`;

    const deck = document.getElementById("gsHomeDeck");
    if (deck) {
      if (t === "beginner") deck.classList.remove("open");
      if (t === "pro" && notify) deck.classList.add("open");
    }

    if (syncBackend) {
      if (typeof window.GemmaSetUiMode === "function") {
        window.GemmaSetUiMode(simpleMode ? "simple" : "pro");
      } else {
        fetch("/api/system/ui-mode", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode: simpleMode ? "simple" : "pro" }),
        }).catch(() => {});
      }
    }
    if (notify) {
      window.GemmaToast(`${TIER_LABELS[t]} active`, "info", 2000);
    }
  }

  window.GemmaSetUiTier = (t) => applyUiTier(t, true, true);

  function updateModeBadge() {
    applyUiTier(getUiTier(), false, false);
  }

  // --- Single Unified Bottom-Right Tools Hub Menu (Zero Corner Overlap) ---
  function ensureDock() {
    if (document.getElementById("gsDock")) return;
    const dock = document.createElement("div");
    dock.id = "gsDock";
    dock.innerHTML = `
      <div id="gsToolsMenu" role="menu" aria-label="Gemma Studio Tools">
        <div class="gs912-menu-hdr">Quick Tools</div>
        <button type="button" class="gs912-menu-item" id="gsMenuSyncBtn">
          <span>Account &amp; Google Sync</span><span class="gs912-menu-sub">OAuth</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuWizardBtn">
          <span>Setup Wizard</span><span class="gs912-menu-sub">Guided</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuDevicesBtn">
          <span>Devices &amp; Mesh Hub</span><span class="gs912-menu-sub">LAN</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuClosetBtn">
          <span>Closet Stack &amp; QR</span><span class="gs912-menu-sub">Pair</span>
        </button>
        <div class="gs912-menu-sep"></div>
        <div class="gs912-menu-hdr">Controls</div>
        <button type="button" class="gs912-menu-item" id="gsMenuModeBtn">
          <span>View Mode</span><span class="gs912-menu-sub" id="gsMenuModeSub">Switch to Pro</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuDeckBtn">
          <span>Toggle Quick Controls</span><span class="gs912-menu-sub">Top bar</span>
        </button>
        <button type="button" class="gs912-menu-item" id="gsMenuUndockBtn">
          <span>Safe Undock eGPU</span><span class="gs912-menu-sub">VRAM</span>
        </button>
      </div>
      <button type="button" id="gsToolsHubBtn" aria-expanded="false" aria-controls="gsToolsMenu">
        <span class="gs912-dot"></span><span>Tools</span>
      </button>
    `;
    document.body.appendChild(dock);

    const btn = dock.querySelector("#gsToolsHubBtn");
    const menu = dock.querySelector("#gsToolsMenu");
    const closeMenu = () => { menu.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); };
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = menu.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      updateModeBadge();
    });
    document.addEventListener("click", (e) => {
      if (!dock.contains(e.target)) closeMenu();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeMenu();
    });

    const triggerClick = (selectors, fallbackMsg) => {
      closeMenu();
      for (const sel of selectors) {
        const el = document.querySelector(sel);
        if (el) { el.click(); return true; }
      }
      if (fallbackMsg) window.GemmaToast(fallbackMsg, "warn");
      return false;
    };

    const callOrClick = (fnName, selectors, fallbackMsg) => {
      closeMenu();
      if (typeof window[fnName] === "function") {
        window[fnName]();
        return true;
      }
      return triggerClick(selectors, fallbackMsg);
    };

    dock.querySelector("#gsMenuSyncBtn").addEventListener("click", () => {
      callOrClick("openGemmaAccountSync", ["#openAccountSyncBtn"], "Account & Sync menu is still loading…");
    });
    dock.querySelector("#gsMenuWizardBtn").addEventListener("click", () => {
      callOrClick("openGemmaSetupWizard", [], "Setup Wizard is still loading…");
    });
    dock.querySelector("#gsMenuDevicesBtn").addEventListener("click", () => {
      callOrClick("openGemmaDevicesHub", ["#openDevicesHubBtn"], "Devices Hub is still loading…");
    });
    dock.querySelector("#gsMenuClosetBtn").addEventListener("click", () => {
      callOrClick("openGemmaClosetDashboard", ["#gcLaunchBtn"], "Closet Stack dashboard is still loading…");
    });
    dock.querySelector("#gsMenuModeBtn").addEventListener("click", () => {
      const order = ["beginner", "standard", "pro"];
      const cur = getUiTier();
      const next = order[(order.indexOf(cur) + 1) % order.length];
      applyUiTier(next, true, true);
      closeMenu();
    });
    dock.querySelector("#gsMenuDeckBtn").addEventListener("click", () => {
      const st = getDeckState();
      setDeckState(!st.open, st.tab);
      closeMenu();
    });
    dock.querySelector("#gsMenuUndockBtn").addEventListener("click", async () => {
      closeMenu();
      window.GemmaToast("Unloading VRAM for safe eGPU undock…", "info", 2500);
      try {
        const res = await fetch("/api/egpu/safe-undock", { method: "POST" }).then((r) => r.json());
        if (res.safe_to_disconnect) window.GemmaToast("Safe to unplug eGPU now.", "ok", 4500);
        else window.GemmaToast("Check VRAM usage before unplugging.", "warn", 4500);
      } catch {
        window.GemmaToast("Could not verify VRAM unload.", "err", 4000);
      }
    });
  }


  // --- v10.5.2 Friendly 1-Click Quick-Start Cards (Zero-Instruction Onboarding) ---
  function ensureStarterCards() {
    const empty = document.getElementById("emptyState");
    if (!empty || document.getElementById("gsStarterCards")) return;
    const grid = document.createElement("div");
    grid.id = "gsStarterCards";
    grid.setAttribute("aria-label", "Quick Start Ideas");
    const items = [
      {
        title: "Make a 3D Part (STL)",
        desc: "Phone stand, clip, or box in millimeters — ready to print",
        prompt: "Design a 3D-printable phone stand in millimeters with a 65-degree tilt and a charging cable slot. Give clean OpenSCAD code.",
      },
      {
        title: "Explain Anything",
        desc: "Easy, fun step-by-step answers for school or curiosity",
        prompt: "Explain how black holes work like I'm 10, using a fun everyday example.",
      },
      {
        title: "Write or Fix Code",
        desc: "Build a simple game, script, or fix a bug right away",
        prompt: "Write a simple Python number-guessing game I can run right now, and explain how each part works.",
      },
      {
        title: "Summarize a File",
        desc: "Attach notes, PDFs, photos, or ZIPs for quick answers",
        prompt: "Summarize the file I attach in 5 simple bullet points.",
        attach: true,
      },
    ];
    for (const item of items) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gs914-card";
      btn.innerHTML = `<span class="gs914-card-title"></span><span class="gs914-card-desc"></span>`;
      btn.querySelector(".gs914-card-title").textContent = item.title;
      btn.querySelector(".gs914-card-desc").textContent = item.desc;
      btn.addEventListener("click", () => {
        const input = document.getElementById("promptInput");
        if (input) {
          input.value = item.prompt;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.focus();
        }
        if (item.attach) {
          window.GemmaToast("Click the paperclip to attach any file, then press Send!", "info", 3800);
        } else {
          window.GemmaToast("Ready! Edit it if you want, or press Enter to send.", "ok", 2600);
        }
      });
      grid.appendChild(btn);
    }
    const hint = document.createElement("div");
    hint.className = "gs914-simple-hint";
    hint.textContent = "Tip: You can type anything normally below — no special commands needed. Switch between Kid, Basic, and Pro Mode anytime at the top right.";
    empty.appendChild(grid);
    empty.appendChild(hint);
  }

  function init() {
    ensureToastStack();
    ensureHomeDeck();
    ensureDock();
    ensureStarterCards();
    adoptWidgetsIntoDeck();

    // Lightweight bounded check for late-mounting widgets (exits immediately once all 4 are docked)
    let tries = 0;
    const allDocked = () =>
      ["gsHomePairBar", "gsBalanceBar", "gsSwarmTrace", "gsTelemetryPanel"].every((id) => {
        const el = document.getElementById(id);
        return el && el.closest("#gsHomeDeckBody");
      });
    const timer = setInterval(() => {
      adoptWidgetsIntoDeck();
      if (allDocked() || ++tries >= 16) clearInterval(timer);
    }, 250);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else setTimeout(init, 60);
})();

/* === Gemma Suite v10.5.2 — Redundant Button Cleanup & Unified Fleet Hub === */
(function () {
  if (window.__gsV1030DedupeInit) return;
  window.__gsV1030DedupeInit = true;

  function normLabel(el) {
    return (el.getAttribute("aria-label") || el.getAttribute("title") || el.textContent || "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
  }

  function dedupeActionButtons() {
    // 1. Inside each discrete toolbar / menu / modal-footer container, hide exact duplicate action buttons
    var scopes = document.querySelectorAll(".topbar, header, nav, .menu-list, .dropdown-menu, .tools-grid, #gsHomeDeck, .sidebar-footer");
    scopes.forEach(function (scope) {
      var seen = Object.create(null);
      var buttons = scope.querySelectorAll("button, a.btn, a[role='button']");
      buttons.forEach(function (btn) {
        if (btn.classList.contains("gs-deduped-hidden")) return;
        // Skip close (×) buttons, filter pills with distinct data attrs, and segmented controls
        var lbl = normLabel(btn);
        if (!lbl || lbl === "×" || lbl === "x" || lbl === "close" || lbl === "cancel") return;
        if (btn.closest(".modal-card") || btn.classList.contains("agent-seg")) return;
        var key = lbl + "|" + (btn.getAttribute("data-action") || btn.getAttribute("data-tab") || btn.getAttribute("href") || "");
        if (seen[key]) {
          // Keep the first visible/primary button; softly hide the redundant duplicate
          btn.classList.add("gs-deduped-hidden");
          btn.setAttribute("data-gs-deduped", "true");
        } else {
          seen[key] = true;
        }
      });
    });

    // 2. Visually badge the primary Fleet Rack trigger so users always have one obvious home for nodes/USB/mesh
    var rackBtn = document.querySelector("#fleetRackBtn, [data-panel='fleet-rack'], [data-open='fleet-rack']");
    if (rackBtn) {
      rackBtn.setAttribute("data-fleet-unified", "1");
      if (!rackBtn.getAttribute("title")) {
        rackBtn.setAttribute("title", "Unified Fleet Rack: Mesh Nodes, Devices, Cluster & USB Links");
      }
    }
  }

  function runCleanup() {
    try {
      dedupeActionButtons();
    } catch (_e) {
      // Never break app startup
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      runCleanup();
      setTimeout(runCleanup, 600);
      setTimeout(runCleanup, 1800);
    });
  } else {
    runCleanup();
    setTimeout(runCleanup, 600);
  }
})();


/* === v10.5.2: Universal One-Click Copy (Responses, Thoughts, Tools, User Messages) === */
(() => {
  if (window.__GemmaCopyControlsLoaded) return;
  window.__GemmaCopyControlsLoaded = true;

  async function copyTextSafe(text) {
    const value = String(text ?? "");
    if (!value) return false;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(value);
        return true;
      }
    } catch (_) {}
    try {
      const ta = document.createElement("textarea");
      ta.value = value;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-9999px";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (_) {
      return false;
    }
  }
  window.GemmaCopyText = copyTextSafe;

  function makeCopyButton(label, getText, title) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "gs-copy-btn";
    btn.textContent = label;
    btn.title = title || label;
    btn.addEventListener("click", async (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      const ok = await copyTextSafe(getText());
      if (ok) {
        const orig = btn.textContent;
        btn.textContent = "Copied ✓";
        btn.classList.add("copied");
        if (window.GemmaToast) window.GemmaToast(`${label} copied`, "ok", 1800);
        setTimeout(() => {
          btn.textContent = orig;
          btn.classList.remove("copied");
        }, 1600);
      } else if (window.GemmaToast) {
        window.GemmaToast("Copy failed — select text and press Ctrl+C", "error", 2400);
      }
    });
    return btn;
  }

  function enhanceCopyControls(root = document) {
    root.querySelectorAll(".thinking-box").forEach((box) => {
      const summary = box.querySelector(":scope > summary");
      const content = box.querySelector(".thinking-content");
      if (summary && content && !summary.querySelector(".gs-copy-btn")) {
        summary.appendChild(
          makeCopyButton("Copy Thought", () => content.innerText || content.textContent || "", "Copy thinking trace")
        );
      }
    });

    root.querySelectorAll(".tool-card").forEach((card) => {
      const summary = card.querySelector(":scope > summary");
      const detail = card.querySelector(".tool-detail");
      if (summary && detail && !summary.querySelector(".gs-copy-btn")) {
        summary.appendChild(
          makeCopyButton("Copy Tool", () => `${summary.childNodes[0]?.textContent?.trim() || "Tool"}\n${detail.innerText || detail.textContent || ""}`, "Copy tool args and result")
        );
      }
    });

    root.querySelectorAll(".msg-row.assistant .msg-bubble").forEach((bubble) => {
      const mdBody = bubble.querySelector(":scope > .md-body");
      if (!mdBody || bubble.querySelector(":scope > .gs-msg-copy-bar")) return;
      const bar = document.createElement("div");
      bar.className = "gs-msg-copy-bar";
      bar.appendChild(
        makeCopyButton("Copy Response", () => mdBody.innerText || mdBody.textContent || "", "Copy generated response")
      );
      if (bubble.querySelector(".thinking-box, .tool-card")) {
        bar.appendChild(
          makeCopyButton("Copy All", () => {
            const parts = [];
            bubble.querySelectorAll(".thinking-content").forEach((el) => parts.push("=== Thinking ===\n" + (el.innerText || el.textContent || "")));
            bubble.querySelectorAll(".tool-card").forEach((card) => {
              const s = card.querySelector("summary")?.childNodes[0]?.textContent?.trim() || "Tool";
              const d = card.querySelector(".tool-detail");
              if (d) parts.push(`=== ${s} ===\n` + (d.innerText || d.textContent || ""));
            });
            parts.push("=== Response ===\n" + (mdBody.innerText || mdBody.textContent || ""));
            return parts.join("\n\n");
          }, "Copy thought trace, tool output, and response")
        );
      }
      bubble.appendChild(bar);
    });

    root.querySelectorAll(".msg-row.user .msg-bubble").forEach((bubble) => {
      if (bubble.querySelector(":scope > .gs-msg-copy-bar")) return;
      const bar = document.createElement("div");
      bar.className = "gs-msg-copy-bar";
      bar.appendChild(
        makeCopyButton("Copy", () => {
          const clone = bubble.cloneNode(true);
          clone.querySelectorAll(".gs-msg-copy-bar").forEach((el) => el.remove());
          return (clone.innerText || clone.textContent || "").trim();
        }, "Copy prompt message")
      );
      bubble.appendChild(bar);
    });
  }

  function startObserver() {
    enhanceCopyControls(document);
    let scheduled = false;
    const obs = new MutationObserver(() => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        enhanceCopyControls(document);
      });
    });
    obs.observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startObserver);
  } else {
    startObserver();
  }
})();


/* === v10.5.2: Single-Open-Menu Manager, Unified Mesh & Consolidated Settings Menu === */
(() => {
  if (window.__GemmaV104ShellLoaded) return;
  window.__GemmaV104ShellLoaded = true;

  const EXCLUSIVE_PANELS = [
    "boostPopover",
    "autoEscalatePopover",
    "meshPopover",
    "liveTuneBar",
    "notifDrawer",
    "gsV104SettingsMenu",
    "fleetRackDrawer",
  ];

  function closeAllExcept(keepId) {
    EXCLUSIVE_PANELS.forEach((id) => {
      if (id === keepId) return;
      const el = document.getElementById(id);
      if (!el) return;
      if (id === "fleetRackDrawer") {
        el.classList.remove("open");
      } else {
        el.classList.add("hidden");
      }
    });
  }
  window.GemmaCloseAllPopovers = closeAllExcept;

  const TRIGGERS = {
    quickBoostBtn: "boostPopover",
    autoEscalateBtn: "autoEscalatePopover",
    meshBtn: "meshPopover",
    quickTuneBtn: "liveTuneBar",
    notifBellBtn: "notifDrawer",
    gsV104SettingsBtn: "gsV104SettingsMenu",
  };

  function hideRedundantBars() {
    // 1. Hide redundant duplicate top-row links (Devices & Bench, Account & Sync, Setup Wizard, mystery 4-squares grid)
    //    and duplicate bottom strip (Quick Controls, Pair & Sync, Compute, Swarm, Telemetry)
    const hidePhrases = new Set(["devices & bench", "account & sync", "setup wizard", "pair & sync", "quick controls"]);
    document.querySelectorAll("div, nav, section, header").forEach((box) => {
      if (box.closest("#gsV104SettingsMenu, #meshPopover, #notifDrawer, .modal, .drawer")) return;
      const children = Array.from(box.children).filter((c) => c.tagName === "BUTTON" || c.tagName === "A");
      if (children.length < 3 || children.length > 7) return;
      const texts = children.map((c) => (c.textContent || "").replace(/[▾▼]/g, "").trim().toLowerCase());
      const matchCount = texts.filter((t) => hidePhrases.has(t)).length;
      if (matchCount >= 2 && box.offsetHeight < 70) {
        box.classList.add("v104-hidden-redundant");
      }
    });

    // 2. Collapse duplicate purple spiderweb Mesh pill so ONLY the single live Mesh button remains
    document.querySelectorAll("button").forEach((btn) => {
      if (btn.id === "meshBtn" || btn.closest("#meshPopover, #gsV104SettingsMenu")) return;
      const txt = (btn.textContent || "").trim().toLowerCase();
      if (txt === "mesh" && btn.getBoundingClientRect().top < 140) {
        btn.classList.add("v104-hidden-redundant");
      }
    });
  }

  function injectSetupGuides() {
    // Auto-Escalate Gemini API setup instructions
    const autoPop = document.getElementById("autoEscalatePopover");
    if (autoPop && !autoPop.querySelector(".gs-v104-guide")) {
      const det = document.createElement("details");
      det.className = "gs-v104-guide";
      det.innerHTML =
        "<summary>How to set up Gemini Auto-Escalate</summary>" +
        "<ol>" +
        "<li>Open <strong>Settings ⚙ → Account &amp; Sync</strong>.</li>" +
        "<li>Create a free or paid key in Google AI Studio.</li>" +
        "<li>Paste the key into the API Vault and click <strong>Save</strong>.</li>" +
        "<li>Pick a slider level (1–3) above; level 0 stays 100% local.</li>" +
        "</ol>";
      autoPop.appendChild(det);
    }

    // Mesh / Fleet Rack button + external setup guide inside unified Mesh menu
    const meshPop = document.getElementById("meshPopover");
    if (meshPop && !meshPop.querySelector(".gs-v104-mesh-rack-btn")) {
      const rackBtn = document.createElement("button");
      rackBtn.type = "button";
      rackBtn.className = "gs-v104-item gs-v104-mesh-rack-btn";
      rackBtn.textContent = "Open Fleet Rack & USB Hub →";
      rackBtn.addEventListener("click", () => {
        if (window.GemmaOpenFleetRack) window.GemmaOpenFleetRack();
      });
      meshPop.appendChild(rackBtn);

      const det = document.createElement("details");
      det.className = "gs-v104-guide";
      det.innerHTML =
        "<summary>How to connect another device (LAN / USB / APK)</summary>" +
        "<ol>" +
        "<li><strong>Same Wi-Fi:</strong> Run the node agent on the other PC or install the Android Companion APK and scan the QR code.</li>" +
        "<li><strong>Firewall (Linux/Fedora):</strong> Allow port <code>8420</code> (Studio) and <code>8788</code> (fallback) if discovery misses a node.</li>" +
        "<li><strong>Away from home:</strong> Install Tailscale on both devices, sign in to the same tailnet, and paste the Tailscale IP in <strong>+ Add Node</strong>.</li>" +
        "</ol>";
      meshPop.appendChild(det);
    }
  }

  function clickOriginalByText(regex) {
    const btns = Array.from(document.querySelectorAll("button, a")).filter(
      (b) => !b.closest("#gsV104SettingsMenu") && regex.test((b.textContent || "").trim())
    );
    if (btns[0]) {
      closeAllExcept(null);
      btns[0].click();
      return true;
    }
    return false;
  }

  function buildConsolidatedSettings() {
    if (document.getElementById("gsV104SettingsBtn")) return;
    const anchor = document.getElementById("notifBellBtn") || document.getElementById("meshBtn");
    if (!anchor || !anchor.parentElement) return;

    const btn = document.createElement("button");
    btn.id = "gsV104SettingsBtn";
    btn.type = "button";
    btn.title = "Settings, Devices, Account, Apps & Setup Wizard";
    btn.textContent = "⚙ Settings";
    anchor.parentElement.insertBefore(btn, anchor);

    const menu = document.createElement("div");
    menu.id = "gsV104SettingsMenu";
    menu.className = "hidden";
    menu.innerHTML =
      '<div class="gs-v104-menu-head"><span>Gemma Studio Settings</span>' +
      '<button type="button" class="gs-copy-btn" id="gsV104SettingsClose">×</button></div>';

    const items = [
      ["Devices & Bench", () => clickOriginalByText(/^devices\s*&\s*bench$/i)],
      ["Account & Sync (API Vault)", () => clickOriginalByText(/^account\s*&\s*sync$/i)],
      ["Apps & Tools Launcher", () => clickOriginalByText(/apps\s*&\s*tools/i) || clickOriginalByText(/^tools$/i)],
      ["Setup Wizard", () => clickOriginalByText(/^setup\s*wizard$/i)],
      ["Open Fleet Rack & USB Hub", () => window.GemmaOpenFleetRack && window.GemmaOpenFleetRack()],
      ["Model & App Settings", () => document.getElementById("modelSettingsBtn")?.click()],
      ["Toggle Quick Controls Bar", () => { const d = document.getElementById("gsHomeDeck"); if (d) d.classList.toggle("gs-deck-user-open"); }],
      ["Light / Dark Theme Toggle", () => document.getElementById("themeModeBtn")?.click()],
    ];
    items.forEach(([label, action]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-v104-item";
      b.textContent = label;
      b.addEventListener("click", () => {
        closeAllExcept(null);
        action();
      });
      menu.appendChild(b);
    });

    const guide = document.createElement("details");
    guide.className = "gs-v104-guide";
    guide.innerHTML =
      "<summary>External Setup Quick Guide</summary>" +
      "<ol>" +
      "<li><strong>Fedora / Linux startup:</strong> Ensure Ollama is running (<code>systemctl status ollama</code>).</li>" +
      "<li><strong>Android APK:</strong> Pair over LAN using the QR code inside <strong>Mesh</strong>.</li>" +
      "<li><strong>Updates:</strong> Open <code>/updater</code> for one-click verified upgrades.</li>" +
      "</ol>";
    menu.appendChild(guide);

    document.body.appendChild(menu);

    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const willOpen = menu.classList.contains("hidden");
      closeAllExcept(willOpen ? "gsV104SettingsMenu" : null);
      if (willOpen) menu.classList.remove("hidden");
    });
    menu.querySelector("#gsV104SettingsClose")?.addEventListener("click", () => menu.classList.add("hidden"));
  }

  function wireExclusivePopovers() {
    Object.entries(TRIGGERS).forEach(([triggerId, panelId]) => {
      if (triggerId === "gsV104SettingsBtn") return;
      const trg = document.getElementById(triggerId);
      if (!trg || trg.dataset.v104Bound) return;
      trg.dataset.v104Bound = "1";
      trg.addEventListener(
        "click",
        () => {
          closeAllExcept(panelId);
        },
        true
      );
    });

    // Global Escape & outside-click close
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") closeAllExcept(null);
    });
    document.addEventListener("click", (ev) => {
      const target = ev.target;
      if (!(target instanceof Element)) return;
      if (
        EXCLUSIVE_PANELS.some((id) => target.closest("#" + id)) ||
        Object.keys(TRIGGERS).some((id) => target.closest("#" + id))
      ) {
        return;
      }
      closeAllExcept(null);
    });
  }

  function initV104() {
    hideRedundantBars();
    injectSetupGuides();
    buildConsolidatedSettings();
    wireExclusivePopovers();
    // Re-run once after dynamic home/shell scripts mount
    setTimeout(() => {
      hideRedundantBars();
      injectSetupGuides();
      wireExclusivePopovers();
    }, 350);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initV104);
  } else {
    initV104();
  }
})();


/* === touch_kiosk.js === */
/* Gemma Studio v10.5.2 — OS-Neutral Touch & Game Mode Kiosk Runtime
 * Activates ONLY when:
 *   1. URL has ?kiosk=1 or ?touch=1 (set automatically by gemma_studio_app.py in Game Mode/Gamescope)
 *   2. localStorage.getItem("gemma_touch_kiosk") === "1"
 *   3. Device is a coarse-pointer touchscreen with compact viewport (< 1600px wide)
 * Standard desktop mouse/keyboard sessions stay 100% untouched.
 */
(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search || "");
  const forceOff = params.get("kiosk") === "0" || localStorage.getItem("gemma_touch_kiosk") === "0";
  const forceOn = params.get("kiosk") === "1" || params.get("touch") === "1" || localStorage.getItem("gemma_touch_kiosk") === "1";

  let autoTouch = false;
  try {
    const coarse = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
    const hasTouch = (navigator.maxTouchPoints || 0) > 0;
    autoTouch = Boolean(coarse && hasTouch && window.innerWidth <= 1600);
  } catch (_) {
    autoTouch = false;
  }

  const active = !forceOff && (forceOn || autoTouch);
  if (!active) return;

  const html = document.documentElement;
  html.setAttribute("data-touch-kiosk", "1");

  let activeInput = null;
  let shiftOn = false;
  let symOn = false;
  let kbdEl = null;

  const ALPHA_ROWS = [
    ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
    ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
    ["SHIFT", "z", "x", "c", "v", "b", "n", "m", "BACK"],
    ["123", "SPACE", ".", "?", "HIDE", "SEND"],
  ];

  const SYM_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["-", "/", ":", ";", "(", ")", "$", "&", "@", '"'],
    ["#", ",", "_", "!", "'", "=", "+", "*", "BACK"],
    ["ABC", "SPACE", ".", "?", "HIDE", "SEND"],
  ];

  function isTextTarget(el) {
    if (!el || !el.tagName) return false;
    const tag = el.tagName.toUpperCase();
    if (tag === "TEXTAREA") return !el.disabled && !el.readOnly;
    if (tag === "INPUT") {
      const t = (el.type || "text").toLowerCase();
      return ["text", "search", "url", "email", "password", "number"].includes(t) && !el.disabled && !el.readOnly;
    }
    return false;
  }

  function insertText(el, str) {
    if (!el) return;
    const start = typeof el.selectionStart === "number" ? el.selectionStart : el.value.length;
    const end = typeof el.selectionEnd === "number" ? el.selectionEnd : el.value.length;
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    const next = el.value.slice(0, start) + str + el.value.slice(end);
    if (setter) setter.call(el, next);
    else el.value = next;
    try { el.setSelectionRange(start + str.length, start + str.length); } catch (_) {}
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function backspace(el) {
    if (!el) return;
    const start = typeof el.selectionStart === "number" ? el.selectionStart : el.value.length;
    const end = typeof el.selectionEnd === "number" ? el.selectionEnd : el.value.length;
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (start !== end) {
      const next = el.value.slice(0, start) + el.value.slice(end);
      if (setter) setter.call(el, next);
      else el.value = next;
      try { el.setSelectionRange(start, start); } catch (_) {}
    } else if (start > 0) {
      const next = el.value.slice(0, start - 1) + el.value.slice(end);
      if (setter) setter.call(el, next);
      else el.value = next;
      try { el.setSelectionRange(start - 1, start - 1); } catch (_) {}
    }
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function setKeyboardOpen(open) {
    html.setAttribute("data-tk-kbd", open ? "open" : "closed");
    if (open && activeInput) {
      try { activeInput.scrollIntoView({ block: "nearest", behavior: "smooth" }); } catch (_) {}
    }
  }

  function submitActive(el) {
    if (!el) return;
    const ev = new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true, cancelable: true });
    el.dispatchEvent(ev);
    const sendBtn = document.getElementById("sendBtn");
    if (sendBtn && el.tagName === "TEXTAREA" && el.id === "chatInput") {
      try { sendBtn.click(); } catch (_) {}
    }
    setKeyboardOpen(false);
  }

  function renderKeyboard() {
    if (!kbdEl) return;
    while (kbdEl.firstChild) kbdEl.removeChild(kbdEl.firstChild);
    const rows = symOn ? SYM_ROWS : ALPHA_ROWS;
    rows.forEach((row) => {
      const rEl = document.createElement("div");
      rEl.className = "tk-row";
      row.forEach((code) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "tk-key";
        let label = code;
        if (code === "SHIFT") {
          label = "⇧";
          b.classList.add("wide");
          if (shiftOn) b.classList.add("active");
        } else if (code === "BACK") {
          label = "⌫";
          b.classList.add("wide");
        } else if (code === "SPACE") {
          label = "Space";
          b.classList.add("space");
        } else if (code === "HIDE") {
          label = "▾";
          b.classList.add("wide");
        } else if (code === "SEND") {
          label = "Send";
          b.classList.add("wide", "accent");
        } else if (code === "123" || code === "ABC") {
          label = code;
          b.classList.add("wide");
        } else if (!symOn && shiftOn && code.length === 1) {
          label = code.toUpperCase();
        }
        b.textContent = label;
        b.addEventListener("pointerdown", (e) => {
          e.preventDefault();
          if (!activeInput) {
            activeInput = document.getElementById("promptInput") || document.querySelector("textarea, input[type='text']");
          }
          if (code === "SHIFT") {
            shiftOn = !shiftOn;
            renderKeyboard();
          } else if (code === "123") {
            symOn = true;
            renderKeyboard();
          } else if (code === "ABC") {
            symOn = false;
            renderKeyboard();
          } else if (code === "BACK") {
            backspace(activeInput);
          } else if (code === "SPACE") {
            insertText(activeInput, " ");
          } else if (code === "HIDE") {
            setKeyboardOpen(false);
          } else if (code === "SEND") {
            submitActive(activeInput);
          } else {
            const ch = !symOn && shiftOn ? code.toUpperCase() : code;
            insertText(activeInput, ch);
            if (!symOn && shiftOn) {
              shiftOn = false;
              renderKeyboard();
            }
          }
        });
        rEl.appendChild(b);
      });
      kbdEl.appendChild(rEl);
    });
  }

  function initUI() {
    if (document.getElementById("tkKeyboard")) return;

    // Auto-collapse sidebar on first kiosk load so chat/welcome fills the screen
    const sidebar = document.getElementById("sidebar");
    const collapseBtn = document.getElementById("sidebarCollapseBtn");
    if (sidebar && !sidebar.classList.contains("collapsed") && window.innerWidth < 1500) {
      if (collapseBtn) {
        try { collapseBtn.click(); } catch (_) {}
      }
    }

    kbdEl = document.createElement("div");
    kbdEl.id = "tkKeyboard";
    kbdEl.setAttribute("role", "group");
    kbdEl.setAttribute("aria-label", "Touch Keyboard");
    document.body.appendChild(kbdEl);
    renderKeyboard();

    const bar = document.createElement("div");
    bar.id = "tkFloatBar";

    const kbdBtn = document.createElement("button");
    kbdBtn.type = "button";
    kbdBtn.className = "tk-fab";
    kbdBtn.textContent = "⌨";
    kbdBtn.title = "Toggle Touch Keyboard";
    kbdBtn.addEventListener("click", () => {
      const open = html.getAttribute("data-tk-kbd") === "open";
      if (!open && !activeInput) {
        activeInput = document.getElementById("promptInput") || document.querySelector("textarea, input[type='text']");
      }
      setKeyboardOpen(!open);
    });

    const exitBtn = document.createElement("button");
    exitBtn.type = "button";
    exitBtn.className = "tk-fab";
    exitBtn.textContent = "Exit";
    exitBtn.title = "Exit Kiosk / Close Gemma Studio";
    let armed = false;
    let armTimer = null;
    exitBtn.addEventListener("click", () => {
      if (!armed) {
        armed = true;
        exitBtn.textContent = "Tap to Exit";
        clearTimeout(armTimer);
        armTimer = setTimeout(() => {
          armed = false;
          exitBtn.textContent = "Exit";
        }, 2800);
        return;
      }
      fetch("/api/system/shutdown", { method: "POST" }).catch(() => {});
      setTimeout(() => {
        try { window.close(); } catch (_) {}
      }, 250);
    });

    bar.appendChild(kbdBtn);
    bar.appendChild(exitBtn);
    document.body.appendChild(bar);

    document.addEventListener("focusin", (e) => {
      if (isTextTarget(e.target)) {
        activeInput = e.target;
        setKeyboardOpen(true);
      }
    });

    document.addEventListener("pointerdown", (e) => {
      if (isTextTarget(e.target)) {
        activeInput = e.target;
        setKeyboardOpen(true);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initUI, { once: true });
  } else {
    initUI();
  }
})();


/* === fleet_rack.js === */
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


/* === smart_picker_v105.js === */
/* Gemma Suite v10.5.2 — Smart Task Launcher, Per-Model Fast/Normal/Accurate Profiles & Balanced Auto-Calibrate */
(() => {
  if (window.__GemmaSmartPicker105Loaded) return;
  window.__GemmaSmartPicker105Loaded = true;

  const TASKS = [
    ["chat", "Quick Chat"],
    ["code", "Build App / Code"],
    ["cad", "3D CAD / OpenSCAD"],
    ["docs", "PDF / Research"],
    ["writing", "Writing & Editing"],
    ["agent", "DeepAgent"],
  ];

  let activeTask = "chat";
  let activeProfile = "normal";
  let lastRec = null;

  function setVal(id, value) {
    const el = document.getElementById(id);
    if (!el || value === undefined || value === null) return;
    el.value = String(value);
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function applyTuningObject(t, modelName) {
    if (modelName) {
      const sel = document.getElementById("modelSelect");
      if (sel && Array.from(sel.options).some((o) => o.value === modelName)) {
        sel.value = modelName;
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
    if (!t) return;
    setVal("tuneCtxSelect", t.num_ctx);
    setVal("tuneThreads", t.num_thread);
    setVal("tuneBatch", t.num_batch);
    setVal("tuneTemp", t.temperature);
    setVal("tuneRepeat", t.repeat_penalty);
    setVal("tuneMaxTok", t.num_predict);
    setVal("tuneKeepAlive", t.keep_alive);
    setVal("tuneComputeMode", t.compute_mode);
  }

  async function refreshRecommendation(container) {
    try {
      const res = await fetch(`/api/models/smart-recommend?task=${encodeURIComponent(activeTask)}&profile=${encodeURIComponent(activeProfile)}`);
      if (!res.ok) return;
      lastRec = await res.json();
      renderRecommendation(container, lastRec);
    } catch (_) {}
  }

  function renderRecommendation(container, rec) {
    const card = container.querySelector(".gs-sl-card");
    const meta = container.querySelector(".gs-sl-meta");
    if (!card || !meta || !rec) return;
    const best = rec.recommended;
    const t = rec.tuning || {};
    card.innerHTML = "";

    const info = document.createElement("div");
    info.innerHTML = best
      ? `<strong>${best.name}</strong> <span class="gs-model-badge ${best.fit_level}">${best.role} · ${best.est_ram_gb} GB</span>`
      : `<strong>No local model found</strong> <span class="gs-model-badge warn">Pull ${rec.pull_suggestion}</span>`;
    card.appendChild(info);

    const profs = document.createElement("div");
    profs.className = "gs-sl-profiles";
    ["fast", "normal", "accurate"].forEach((mode) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = mode[0].toUpperCase() + mode.slice(1);
      if (mode === activeProfile) b.classList.add("active");
      b.addEventListener("click", () => {
        activeProfile = mode;
        refreshRecommendation(container);
      });
      profs.appendChild(b);
    });
    card.appendChild(profs);

    const applyBtn = document.createElement("button");
    applyBtn.type = "button";
    applyBtn.className = "gs-sl-apply";
    applyBtn.textContent = "Apply & Start";
    applyBtn.addEventListener("click", () => {
      applyTuningObject(t, best ? best.name : null);
      if (window.GemmaToast) {
        window.GemmaToast(
          `Applied ${best ? best.name : "tuning"} (${activeProfile.toUpperCase()} · ${t.num_ctx} ctx · temp ${t.temperature})`,
          "ok",
          2600
        );
      }
      document.getElementById("promptInput")?.focus();
    });
    card.appendChild(applyBtn);

    meta.textContent = `${rec.reason}  →  ${t.num_ctx || 8192} ctx · ${t.num_thread || 2} thr · batch ${t.num_batch || 256} · temp ${t.temperature ?? 0.45} · keep-alive ${t.keep_alive || "15m"}`;
  }

  function mountSmartLauncher() {
    if (document.getElementById("gsSmartLauncher")) return;
    const composer = document.getElementById("promptInput")?.closest("form, .composer, .input-wrap") || document.querySelector(".composer");
    if (!composer || !composer.parentElement) return;

    const wrap = document.createElement("div");
    wrap.id = "gsSmartLauncher";
    wrap.innerHTML =
      '<div class="gs-sl-head"><span>What are you working on? <small style="opacity:.7;font-weight:500;">(auto-suggests model &amp; hardware-balanced tuning)</small></span>' +
      '<button type="button" class="gs-copy-btn" id="gsSmartLauncherToggle">Hide</button></div>' +
      '<div class="gs-sl-chips"></div>' +
      '<div class="gs-sl-card"></div>' +
      '<div class="gs-sl-meta">Checking local hardware and installed models…</div>';

    const chips = wrap.querySelector(".gs-sl-chips");
    TASKS.forEach(([id, label]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-sl-chip" + (id === activeTask ? " active" : "");
      b.textContent = label;
      b.addEventListener("click", () => {
        activeTask = id;
        chips.querySelectorAll(".gs-sl-chip").forEach((c) => c.classList.remove("active"));
        b.classList.add("active");
        refreshRecommendation(wrap);
      });
      chips.appendChild(b);
    });

    wrap.querySelector("#gsSmartLauncherToggle")?.addEventListener("click", (ev) => {
      const bodyEls = [chips, wrap.querySelector(".gs-sl-card"), wrap.querySelector(".gs-sl-meta")];
      const hiding = chips.style.display !== "none";
      bodyEls.forEach((el) => { if (el) el.style.display = hiding ? "none" : ""; });
      ev.currentTarget.textContent = hiding ? "Show" : "Hide";
    });

    composer.parentElement.insertBefore(wrap, composer);
    refreshRecommendation(wrap);
  }

  function enhanceCalibrateBalanced() {
    const btn = document.getElementById("tuneCalibrateBtn");
    if (!btn || btn.dataset.v105Bound) return;
    btn.dataset.v105Bound = "1";
    btn.textContent = "Auto-Calibrate HW (Balanced)";
    btn.title = "Balances context, threads, batch & keep-alive to ~70% RAM headroom so your PC stays snappy";
    btn.addEventListener(
      "click",
      async (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        try {
          const res = await fetch("/api/hardware/calibrate-balanced", { method: "POST" });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const data = await res.json();
          applyTuningObject(data.settings, null);
          if (window.GemmaToast) window.GemmaToast(data.summary, "ok", 3200);
        } catch (err) {
          if (window.GemmaToast) window.GemmaToast("Balanced calibrate failed — check backend", "error", 2400);
        }
      },
      true
    );
  }

  function initV105() {
    mountSmartLauncher();
    enhanceCalibrateBalanced();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initV105);
  } else {
    initV105();
  }
})();


/* === playwright_v107.js === */
/* Gemma Suite v10.7.0 — Playwright Live Browser Settings Helper */
(function initPlaywrightHelperV107() {
  async function refreshStatus(el, btn) {
    try {
      const r = await fetch("/api/action-agent/playwright-status");
      if (!r.ok) return;
      const d = await r.json();
      el.textContent = d.installed ? "Ready (Headless Chromium active)" : (d.detail || "HTTP fallback active");
      if (btn) {
        btn.textContent = d.installed ? "Installed" : "Install Playwright";
        btn.disabled = !!d.installed;
      }
    } catch (_) {
      el.textContent = "Unable to check Playwright status";
    }
  }

  function injectCard() {
    if (document.getElementById("pwHelperCard")) return;
    const anchor = document.querySelector("#settingsModal .modal-body, #modelSettingsModal .modal-body, .settings-body");
    if (!anchor) return;
    const card = document.createElement("div");
    card.id = "pwHelperCard";
    card.className = "pw-helper-card";
    card.innerHTML =
      '<div class="pw-helper-row">' +
      '<strong>Live Browser Engine (Playwright — Level 2 Errands)</strong>' +
      '<button type="button" class="compact-btn" id="pwInstallBtn">Install Playwright</button>' +
      '</div>' +
      '<div class="muted" id="pwStatusText" style="font-size:11.5px;">Checking status...</div>';
    anchor.appendChild(card);
    const stEl = card.querySelector("#pwStatusText");
    const btn = card.querySelector("#pwInstallBtn");
    refreshStatus(stEl, btn);
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      btn.textContent = "Installing...";
      stEl.textContent = "Installing playwright + Chromium (may take 1-2 min)...";
      try {
        const r = await fetch("/api/action-agent/playwright-install", { method: "POST" });
        const d = await r.json();
        if (d.ok) {
          stEl.textContent = "Ready — Live JS page rendering enabled for Deep Agent!";
          btn.textContent = "Installed";
        } else {
          stEl.textContent = "Install failed: " + (d.error || "check terminal logs");
          btn.disabled = false;
          btn.textContent = "Retry Install";
        }
      } catch (e) {
        stEl.textContent = "Install error: " + e;
        btn.disabled = false;
        btn.textContent = "Retry Install";
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", injectCard);
  else injectCard();
  document.addEventListener("click", (e) => {
    if (e.target && e.target.closest("#modelSettingsBtn")) setTimeout(injectCard, 120);
  });
})();


/* === pair_backup_v109.js === */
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


/* === ui_polish_v1010.js === */
/* Gemma Suite v10.10.0 — Settings Quick-Search & Redundant Card Deduplication */
(function () {
  'use strict';

  function initSettingsPolish() {
    const settingsModal = document.getElementById('settingsModal') || document.querySelector('[id*="settings"][class*="modal"], .settings-body');
    if (!settingsModal) return;

    const body = settingsModal.querySelector('.modal-body, .settings-content, .drawer-body') || settingsModal;
    if (!body || document.getElementById('v1010SettingsSearch')) return;

    // 1. Inject Settings Quick-Search bar at top of Settings
    const wrap = document.createElement('div');
    wrap.className = 'v1010-settings-search-wrap';
    wrap.innerHTML = '<input id="v1010SettingsSearch" class="v1010-settings-search" type="search" placeholder="Filter settings (e.g. QR, PIN, Backup, Playwright, Theme, Model)..." autocomplete="off" />';
    body.insertBefore(wrap, body.firstChild);

    const input = document.getElementById('v1010SettingsSearch');
    input.addEventListener('input', function () {
      const q = (input.value || '').trim().toLowerCase();
      const sections = body.querySelectorAll('.settings-group, .settings-section, .setting-card, .pb-card, .pw-helper-card');
      sections.forEach(function (sec) {
        if (sec.classList.contains('v1010-hidden-dup')) return;
        if (!q) {
          sec.style.display = '';
        } else {
          const text = (sec.textContent || '').toLowerCase();
          sec.style.display = text.indexOf(q) !== -1 ? '' : 'none';
        }
      });
    });

    // 2. Visually hide legacy duplicate Backup & Restore heading block when unified Recovery Kit card is active
    setTimeout(function () {
      const hasUnifiedBackup = !!document.querySelector('.pb-card, #pbRecoveryCard, #pbBackupSection');
      if (!hasUnifiedBackup) return;
      const headings = body.querySelectorAll('h3, h4');
      headings.forEach(function (h) {
        const t = (h.textContent || '').trim().toLowerCase();
        if (t === 'backup & restore' && !h.closest('.pb-card')) {
          const parent = h.closest('.settings-group, .settings-section, .setting-card');
          if (parent && !parent.querySelector('.pb-card')) {
            parent.classList.add('v1010-hidden-dup');
          }
        }
      });
    }, 600);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initSettingsPolish);
  } else {
    initSettingsPolish();
  }
})();


/* === ui_v11_overhaul.js === */
/* Gemma Suite v11.0.0 — Interactive Overhaul Module
 * 1. Working Theme & Workspace Layout Popover on .theme-switcher-top
 * 2. Adds Models / Memory / Files / Backup into unified ⚙ Settings menu (replacing sidebar-footer)
 * 3. Autonomous 3D Lab 3-step explainer + quick-start presets
 * 4. Accounts & Cloud direct Sign-In / API Key portal links + Gemini key setup guide
 * 5. Model Advisor auto-imports saved Gemini API key so live Gemini + local Gemma selection works seamlessly
 */
(function () {
  "use strict";
  if (window.__GemmaV11OverhaulLoaded) return;
  window.__GemmaV11OverhaulLoaded = true;

  function wireThemeSwitcherPopover() {
    const trigger = document.querySelector(".theme-switcher-top");
    const select = document.getElementById("themeSelect");
    if (!trigger || !select || trigger.dataset.v11Bound) return;
    trigger.dataset.v11Bound = "1";

    let pop = document.getElementById("gsV11ThemePopover");
    if (!pop) {
      pop = document.createElement("div");
      pop.id = "gsV11ThemePopover";
      pop.style.cssText = "display:none;position:fixed;";
      document.body.appendChild(pop);
    }

    function rebuildOptions() {
      pop.innerHTML =
        '<div class="gs-v11-pop-head" style="position:sticky;top:0;z-index:2;display:flex;align-items:center;justify-content:space-between;padding-bottom:8px;margin-bottom:6px;border-bottom:1px solid rgba(148,163,184,0.22);background:inherit;">' +
        '<span>Theme &amp; Workspace Layout</span>' +
        '<button type="button" id="gsV11ThemeClose" style="background:rgba(148,163,184,0.16);border:1px solid rgba(148,163,184,0.35);color:#f8fafc;border-radius:6px;padding:2px 8px;font-size:15px;font-weight:700;cursor:pointer;">×</button></div>' +
        '<div class="gs-v11-theme-list" style="overflow-y:auto;overscroll-behavior:contain;max-height:calc(100vh - 150px);padding-right:4px;display:flex;flex-direction:column;gap:5px;"></div>';
      const listEl = pop.querySelector(".gs-v11-theme-list");
      const opts = Array.from(select.options || []);
      opts.forEach((opt) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "gs-v11-theme-item" + (opt.value === select.value ? " active" : "");
        b.textContent = opt.textContent || opt.value;
        b.addEventListener("click", () => {
          select.value = opt.value;
          select.dispatchEvent(new Event("change", { bubbles: true }));
          pop.style.display = "none";
        });
        listEl.appendChild(b);
      });
      const modeBtn = document.getElementById("themeModeBtn");
      if (modeBtn) {
        const divider = document.createElement("div");
        divider.style.cssText = "height:1px;background:rgba(148,163,184,0.22);margin:6px 0;flex-shrink:0;";
        pop.appendChild(divider);
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "gs-v11-theme-item";
        toggle.style.flexShrink = "0";
        toggle.textContent = "🌗 Toggle Light / Dark Mode";
        toggle.addEventListener("click", () => {
          modeBtn.click();
          pop.style.display = "none";
        });
        pop.appendChild(toggle);
      }
      const closeBtn = pop.querySelector("#gsV11ThemeClose");
      if (closeBtn) closeBtn.addEventListener("click", () => (pop.style.display = "none"));
    }

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (pop.style.display === "flex") {
        pop.style.display = "none";
        return;
      }
      rebuildOptions();
      const rect = trigger.getBoundingClientRect();
      pop.style.display = "flex";
      pop.style.flexDirection = "column";
      pop.style.maxHeight = "calc(100vh - 80px)";
      pop.style.overflow = "hidden";
      pop.style.zIndex = "99996";
      const pw = Math.min(290, window.innerWidth - 20);
      pop.style.width = pw + "px";
      const left = Math.max(10, Math.min(rect.left, window.innerWidth - pw - 12));
      pop.style.left = left + "px";
      pop.style.top = Math.min(rect.bottom + 6, Math.max(12, window.innerHeight - 240)) + "px";
    });

    document.addEventListener("click", (e) => {
      if (pop.style.display === "flex" && !pop.contains(e.target) && !trigger.contains(e.target)) {
        pop.style.display = "none";
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && pop.style.display === "flex") pop.style.display = "none";
    });
  }

  function enhanceSettingsMenu() {
    const menu = document.getElementById("gsV104SettingsMenu");
    if (!menu || menu.dataset.v11Enhanced) return;
    menu.dataset.v11Enhanced = "1";

    const extraLinks = [
      ["Models & Downloader", () => document.getElementById("openModelsBtn")?.click() || document.querySelector(".sidebar-footer button")?.click()],
      ["Memory & Saved Context", () => document.getElementById("openMemoryBtn")?.click()],
      ["Workspace Files", () => document.getElementById("backupSyncWsBtn")?.click()],
      ["Backup & Recovery Kit", () => document.getElementById("openBackupBtn")?.click()],
    ];
    const guide = menu.querySelector(".gs-v104-guide");
    extraLinks.forEach(([label, fn]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "gs-v104-item";
      b.textContent = label;
      b.addEventListener("click", () => {
        menu.classList.add("hidden");
        fn();
      });
      if (guide) menu.insertBefore(b, guide);
      else menu.appendChild(b);
    });
  }

  function enhanceAutonomous3DLab() {
    const startBtn = document.getElementById("startCadJobBtn");
    if (!startBtn || document.getElementById("gsV11CadGuide")) return;
    const container = startBtn.parentElement;
    if (!container || !container.parentElement) return;

    const card = document.createElement("div");
    card.id = "gsV11CadGuide";
    card.className = "gs-v11-card";
    card.innerHTML =
      "<h4>How Autonomous 3D Lab Works</h4>" +
      "<ol style='margin:4px 0 8px 18px;padding:0;'>" +
      "<li><b>Describe your part in millimeters</b> (dimensions, wall thickness, screw holes, tolerances) from the home 3D Lab box or chat.</li>" +
      "<li><b>Gemma generates &amp; validates parametric CAD</b> (OpenSCAD / FreeCAD) automatically in the background queue below.</li>" +
      "<li><b>Preview &amp; export STL</b> directly to OrcaSlicer or your printer once the run completes.</li>" +
      "</ol>" +
      "<div class='gs-v11-portals'>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='Parametric 45mm x 20mm desk cable clip, 4mm wall, 6mm slot, 0.3mm tolerance'>+ Cable Clip Example</button>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='Angled phone &amp; handheld stand, 85mm wide, 65 degree tilt, 14mm lip, 3mm walls'>+ Handheld Stand Example</button>" +
      "<button type='button' class='gs-v11-portal-link' data-cad-sample='L-bracket 50x50x25mm, 5mm thick, two M4 countersunk mounting holes per side'>+ M4 L-Bracket Example</button>" +
      "</div>";

    card.querySelectorAll("[data-cad-sample]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const promptInput = document.getElementById("cadQuickInput") || document.querySelector("textarea, input[placeholder*='3D part']");
        if (promptInput) {
          promptInput.value = btn.getAttribute("data-cad-sample") || "";
          promptInput.dispatchEvent(new Event("input", { bubbles: true }));
          promptInput.focus();
        }
      });
    });

    container.parentElement.insertBefore(card, container);
  }

  function enhanceAccountsAndCloud() {
    const savedList = document.getElementById("savedKeysList");
    if (!savedList || document.getElementById("gsV11PortalsCard")) return;
    const parent = savedList.parentElement;
    if (!parent) return;

    const card = document.createElement("div");
    card.id = "gsV11PortalsCard";
    card.className = "gs-v11-card";
    card.style.marginTop = "12px";
    card.innerHTML =
      "<h4>Direct Sign-In &amp; API Key Setup Portals</h4>" +
      "<p style='margin:0 0 6px 0;color:#cbd5e1;'>Click any service below to sign in, generate your key, and paste it straight into Gemma Studio (stored locally with <code>0600</code> permissions):</p>" +
      "<div class='gs-v11-portals'>" +
      "<a class='gs-v11-portal-link' href='https://aistudio.google.com/apikey' target='_blank' rel='noopener'>1. Google AI Studio (Gemini Key) ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://console.cloud.google.com/apis/credentials' target='_blank' rel='noopener'>2. Google Cloud OAuth ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://steamcommunity.com/dev/apikey' target='_blank' rel='noopener'>3. Steam Web API Key ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://github.com/settings/tokens' target='_blank' rel='noopener'>4. GitHub Token ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://myaccount.google.com/apppasswords' target='_blank' rel='noopener'>5. Gmail App Password ↗</a>" +
      "<a class='gs-v11-portal-link' href='https://account.live.com/proofs/manage/additional' target='_blank' rel='noopener'>6. Outlook / Hotmail Security ↗</a>" +
      "</div>" +
      "<div style='font-size:11.5px;color:#94a3b8;margin-top:6px;'>" +
      "<b>Gemini Key Quick Steps:</b> Click <b>Google AI Studio ↗</b> → Sign in with Google → Click <b>Create API Key</b> → Copy the <code>AIza…</code> key → Paste it in <b>Gemini API Key &amp; Vault</b> below and click <b>Save Key</b>. Model Advisor automatically imports it for live Gemini + local Gemma selection." +
      "</div>";
    parent.appendChild(card);
  }

  async function autoImportAdvisorGeminiKey() {
    const keyInput = document.getElementById("advisorKeyInput");
    if (!keyInput || keyInput.dataset.v11Checked) return;
    keyInput.dataset.v11Checked = "1";
    try {
      const r = await fetch("/api/advisor/status");
      if (!r.ok) return;
      const d = await r.json();
      if (d && d.has_gemini_key) {
        const row = keyInput.parentElement;
        if (!row || document.getElementById("gsV11AdvisorBadge")) return;
        const badge = document.createElement("div");
        badge.id = "gsV11AdvisorBadge";
        badge.className = "gs-v11-advisor-badge";
        badge.innerHTML =
          "<span>✓ Saved Gemini Key Auto-Imported (Live Gemini + Local Gemma Ready)</span>" +
          "<button type='button' id='gsV11ChangeAdvKey' style='background:rgba(255,255,255,0.1);color:#e2e8f0;border:1px solid rgba(255,255,255,0.2);border-radius:6px;padding:2px 8px;font-size:11px;cursor:pointer;'>Change Key</button>";
        row.parentElement.insertBefore(badge, row);
        row.style.display = "none";
        badge.querySelector("#gsV11ChangeAdvKey").addEventListener("click", () => {
          row.style.display = "";
          keyInput.focus();
        });
      }
    } catch (_) {}
  }

  function runAll() {
    wireThemeSwitcherPopover();
    enhanceSettingsMenu();
    enhanceAutonomous3DLab();
    enhanceAccountsAndCloud();
    autoImportAdvisorGeminiKey();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(runAll, 350));
  } else {
    setTimeout(runAll, 350);
  }
  setTimeout(runAll, 1400);

  /* v12.3.4: Strictly viewport-clamped Mesh Popover + Easy Model Settings Drawer close */
  function positionMeshPopover() {
    const btn = document.getElementById("meshBtn");
    const pop = document.getElementById("meshPopover");
    if (!btn || !pop || pop.classList.contains("hidden")) return;
    const r = btn.getBoundingClientRect();
    const w = Math.min(376, window.innerWidth - 20);
    const top = Math.max(54, Math.min(r.bottom + 8, window.innerHeight - 180));
    const maxH = Math.max(220, window.innerHeight - top - 14);
    pop.style.position = "fixed";
    pop.style.right = "12px";
    pop.style.left = "auto";
    pop.style.top = top + "px";
    pop.style.width = w + "px";
    pop.style.maxWidth = "calc(100vw - 20px)";
    pop.style.maxHeight = maxH + "px";
    pop.style.overflowY = "auto";
    pop.style.overflowX = "hidden";
    pop.style.zIndex = "99995";
  }
  function wireEasyDrawerClose() {
    const backdrop = document.getElementById("settingsBackdrop");
    const closeBtn = document.getElementById("closeSettingsBtn");
    const gearBtn = document.getElementById("modelSettingsBtn");
    if (closeBtn && !closeBtn.dataset.v1123Styled) {
      closeBtn.dataset.v1123Styled = "1";
      closeBtn.innerHTML = "✕ Close";
      closeBtn.setAttribute("aria-label", "Close Model Settings");
    }
    if (backdrop && !backdrop.dataset.v1123CloseBound) {
      backdrop.dataset.v1123CloseBound = "1";
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.add("hidden");
      });
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !backdrop.classList.contains("hidden")) {
          backdrop.classList.add("hidden");
        }
      });
    }
    if (gearBtn && backdrop && !gearBtn.dataset.v1123ToggleBound) {
      gearBtn.dataset.v1123ToggleBound = "1";
      gearBtn.addEventListener("click", (e) => {
        if (!backdrop.classList.contains("hidden")) {
          e.stopImmediatePropagation();
          backdrop.classList.add("hidden");
        }
      }, true);
    }
  }
  setTimeout(wireEasyDrawerClose, 400);
  setTimeout(wireEasyDrawerClose, 1500);
  document.addEventListener("click", (e) => {
    if (e.target && e.target.closest("#meshBtn")) {
      requestAnimationFrame(positionMeshPopover);
      setTimeout(positionMeshPopover, 40);
    }
  }, true);
  window.addEventListener("resize", positionMeshPopover);

})();


/* === unified_hub_v1124.js === */
/* Gemma Suite v12.3.4 — Unified Devices, Mesh & Pairing Hub + Cohesive Settings + Working View/Quick Controls */
(function () {
  "use strict";
  if (window.__GemmaUnifiedHubV1124) return;
  window.__GemmaUnifiedHubV1124 = true;

  const notify = (msg, kind = "info") => {
    if (typeof window.GemmaToast === "function") return window.GemmaToast(msg, kind === "error" ? "err" : (kind === "success" ? "ok" : "info"), 3200);
    if (typeof window.showToast === "function") return window.showToast(msg, kind);
    if (typeof window.toast === "function") return window.toast(msg);
  };

  /* ── 1. Working View Mode (Standard -> Compact -> Focus) ────────────────── */
  const VIEW_MODES = ["standard", "compact", "focus"];
  const VIEW_LABELS = { standard: "Standard", compact: "Compact", focus: "Focus" };

  function getViewMode() {
    const saved = (localStorage.getItem("gemma_view_mode_v1124") || "standard").toLowerCase();
    return VIEW_MODES.includes(saved) ? saved : "standard";
  }

  function applyViewMode(mode, announce = false) {
    const m = VIEW_MODES.includes(mode) ? mode : "standard";
    localStorage.setItem("gemma_view_mode_v1124", m);
    document.documentElement.setAttribute("data-view-mode", m);
    document.body.classList.remove("gs-view-standard", "gs-view-compact", "gs-view-focus");
    document.body.classList.add("gs-view-" + m);
    const sub = document.getElementById("gsMenuModeSub");
    if (sub) sub.textContent = VIEW_LABELS[m] + " → next";
    const setBadge = document.getElementById("gsSettingsViewBadge");
    if (setBadge) setBadge.textContent = VIEW_LABELS[m];
    if (announce) notify("View Mode: " + VIEW_LABELS[m], "success");
  }

  function cycleViewMode() {
    const cur = getViewMode();
    const next = VIEW_MODES[(VIEW_MODES.indexOf(cur) + 1) % VIEW_MODES.length];
    applyViewMode(next, true);
  }
  window.GemmaCycleViewMode = cycleViewMode;

  /* ── 2. Working Toggle Quick Controls Bar (real #quickTuneBtn) ──────────── */
  function toggleQuickControlsBar() {
    const tuneBtn = document.getElementById("quickTuneBtn");
    if (tuneBtn) {
      tuneBtn.click();
      const isActive = tuneBtn.classList.contains("active");
      notify(isActive ? "Quick Controls bar shown" : "Quick Controls bar hidden", "info");
      return;
    }
    const bar = document.getElementById("quickTuneBtn");
    if (bar) {
      bar.classList.toggle("hidden");
      notify(bar.classList.contains("hidden") ? "Quick Controls bar hidden" : "Quick Controls bar shown", "info");
    }
  }
  window.GemmaToggleQuickControls = toggleQuickControlsBar;

  /* ── 3. ONE Unified "Devices, Mesh & Pairing Hub" Modal ─────────────────── */
  function ensureUnifiedHubModal() {
    let ov = document.getElementById("gsUnifiedHubBackdrop");
    if (ov) return ov;
    ov = document.createElement("div");
    ov.id = "gsUnifiedHubBackdrop";
    ov.className = "gs-uhub-backdrop hidden";
    ov.innerHTML = `
      <div class="gs-uhub-modal" role="dialog" aria-label="Devices, Mesh & Pairing Hub">
        <div class="gs-uhub-header">
          <div>
            <h2>Devices, Mesh &amp; Pairing Hub</h2>
            <p class="gs-uhub-sub" id="gsUhubSub">Gemma Suite v12.3.4 · QR Pairing, LAN/USB Mesh, Fit Predictor, USB Kit &amp; Connection Doctor</p>
          </div>
          <button type="button" class="gs-uhub-close" id="gsUhubCloseBtn">✕ Close</button>
        </div>
        <div class="gs-uhub-tabs" role="tablist">
          <button type="button" class="gs-uhub-tab active" data-uhub-tab="pair">1. QR Pairing &amp; Devices</button>
          <button type="button" class="gs-uhub-tab" data-uhub-tab="mesh">2. Mesh, Fit &amp; Power</button>
          <button type="button" class="gs-uhub-tab" data-uhub-tab="usb">3. USB Kit &amp; Gemma Bench</button>
        </div>
        <div class="gs-uhub-body">
          <!-- TAB 1: QR PAIRING & DEVICES -->
          <section class="gs-uhub-pane active" data-uhub-pane="pair">
            <div class="gs-uhub-grid-2">
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>LAN QR (Home Wi-Fi / Android / iPhone)</strong><button type="button" class="gs-uhub-btn-sm" id="uhCopyLanBtn">Copy URL</button></div>
                <div class="gs-uhub-qr" id="uhQrLan">Loading QR…</div>
                <div class="gs-uhub-mono" id="uhLanUrl">—</div>
              </div>
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Tailscale / Remote QR</strong><button type="button" class="gs-uhub-btn-sm" id="uhCopyTsBtn">Copy URL</button></div>
                <div class="gs-uhub-qr" id="uhQrTs">Loading QR…</div>
                <div class="gs-uhub-mono" id="uhTsUrl">—</div>
              </div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>6-Digit Universal Pairing Code &amp; 2-Way Peer Handshake</strong>
                <button type="button" class="gs-uhub-btn-sm" id="uhRefreshPairBtn">↻ New Code</button>
              </div>
              <div class="gs-uhub-pair-row">
                <div class="gs-uhub-code-pill" id="uhPairCode">------</div>
                <input type="text" id="uhPairHostInput" class="gs-uhub-input" placeholder="Peer IP or Tailscale (e.g. 192.168.4.55 or 100.x.x.x)" />
                <input type="text" id="uhPairNameInput" class="gs-uhub-input" style="max-width:160px;" placeholder="Name (optional)" />
                <button type="button" class="gs-uhub-btn-primary" id="uhPairNowBtn">Pair 2-Way</button>
              </div>
              <div class="gs-uhub-hint" id="uhPairResult">Scan a QR code, enter the 6-digit code on Android/handheld, or type a peer IP above for verified 2-way pairing.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>Connected &amp; Paired Mesh Nodes</strong>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="gs-uhub-btn-primary" id="uhScanBtn">🔍 Scan USB / LAN</button>
                </div>
              </div>
              <div id="uhNodesList" class="gs-uhub-nodes">Scanning…</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head">
                <strong>Cross-OS Connection Doctor</strong>
                <div style="display:flex;gap:6px;">
                  <button type="button" class="gs-uhub-btn-sm" id="uhRestartOllamaBtn">Restart Ollama</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhRerunDoctorBtn">↻ Re-run Doctor</button>
                </div>
              </div>
              <div id="uhDoctorList" class="gs-uhub-doctor">Checking services…</div>
            </div>
          </section>

          <!-- TAB 2: MESH, FIT & POWER -->
          <section class="gs-uhub-pane" data-uhub-pane="mesh">
            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Compute Mesh Routing Mode</strong><span id="uhMeshBadge" class="gs-uhub-pill">Local Only</span></div>
              <div class="gs-uhub-mode-grid">
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="off">Off (Local)</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="auto">Smart Auto</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="offload">Fast Offload</button>
                <button type="button" class="gs-uhub-mode-btn" data-uh-mode="pool">Big Brain Pool</button>
              </div>
              <div class="gs-uhub-hint" id="uhMeshHint">Smart Auto routes to your fastest online Studio peer when a model fits, or pools RAM for 27B+ models.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Model-Size Fit Predictor ("Can My Stack Run This?")</strong></div>
              <div class="gs-uhub-inline-form">
                <input type="number" id="uhFitParams" class="gs-uhub-input" style="max-width:90px;" value="12" min="1" max="200" />
                <span>B params</span>
                <select id="uhFitQuant" class="gs-uhub-input" style="max-width:130px;">
                  <option value="q4" selected>Q4 (4-bit)</option>
                  <option value="q8">Q8 (8-bit)</option>
                  <option value="fp16">FP16 (16-bit)</option>
                </select>
                <input type="number" id="uhFitRam" class="gs-uhub-input" style="max-width:90px;" value="32" min="4" max="512" />
                <span>GB pool</span>
                <button type="button" class="gs-uhub-btn-primary" id="uhFitCheckBtn">Check Fit</button>
              </div>
              <div class="gs-uhub-hint" id="uhFitOut">Enter model size and combined mesh RAM/VRAM to estimate fit.</div>
            </div>

            <div class="gs-uhub-card">
              <div class="gs-uhub-card-head"><strong>Wake-on-LAN &amp; Node Thermal Check</strong></div>
              <div class="gs-uhub-inline-form">
                <input type="text" id="uhWolMac" class="gs-uhub-input" style="max-width:180px;" placeholder="AA:BB:CC:DD:EE:FF" />
                <button type="button" class="gs-uhub-btn-sm" id="uhWolBtn">Wake Node (WoL)</button>
                <input type="text" id="uhThermUrl" class="gs-uhub-input" placeholder="http://192.168.4.55:8420" />
                <button type="button" class="gs-uhub-btn-sm" id="uhThermBtn">Poll Thermals</button>
              </div>
              <div class="gs-uhub-hint" id="uhWolOut">Wake sleeping LAN nodes or inspect live temperature and RAM telemetry.</div>
            </div>
          </section>

          <!-- TAB 3: USB KIT & GEMMA BENCH -->
          <section class="gs-uhub-pane" data-uhub-pane="usb">
            <div class="gs-uhub-grid-2">
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Ventoy USB &amp; Offline Pair Kit</strong></div>
                <p class="gs-uhub-hint">Works across Linux (/run/media, /media, /mnt), macOS (/Volumes), and Windows (D:–Z:).</p>
                <div class="gs-uhub-btn-wrap">
                  <button type="button" class="gs-uhub-btn-primary" id="uhVentoySync">🔄 Sync Ventoy USB</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhVentoyPush">💾 Push Model to USB</button>
                  <a class="gs-uhub-btn-sm" href="/api/mesh/export-kit" download="gemma-node-pair-kit.zip" style="text-decoration:none;">📦 Offline Pair Kit (.zip)</a>
                </div>
              </div>
              <div class="gs-uhub-card">
                <div class="gs-uhub-card-head"><strong>Gemma Bench Reports</strong></div>
                <p class="gs-uhub-hint">Import diagnostic JSON/HTML/ZIP reports, compare Before vs. After diffs, or generate Customer Health Summaries.</p>
                <div class="gs-uhub-btn-wrap">
                  <button type="button" class="gs-uhub-btn-primary" id="uhBenchImport">📥 Import Bench</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhBenchDiff">⚖️ Diff Reports</button>
                  <button type="button" class="gs-uhub-btn-sm" id="uhBenchCust">📄 Customer Summary</button>
                </div>
              </div>
            </div>
          </section>
        </div>
      </div>
    `;
    document.body.appendChild(ov);

    const close = () => ov.classList.add("hidden");
    ov.querySelector("#gsUhubCloseBtn").addEventListener("click", close);
    ov.addEventListener("click", (e) => { if (e.target === ov) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !ov.classList.contains("hidden")) close(); });

    ov.querySelectorAll(".gs-uhub-tab").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        const target = tabBtn.dataset.uhubTab;
        ov.querySelectorAll(".gs-uhub-tab").forEach((b) => b.classList.toggle("active", b.dataset.uhubTab === target));
        ov.querySelectorAll(".gs-uhub-pane").forEach((p) => p.classList.toggle("active", p.dataset.uhubPane === target));
      });
    });

    /* Wire live actions */
    let _lanUrl = "", _tsUrl = "";
    ov.querySelector("#uhCopyLanBtn").addEventListener("click", () => { if (_lanUrl) { navigator.clipboard.writeText(_lanUrl); notify("Copied LAN URL", "success"); } });
    ov.querySelector("#uhCopyTsBtn").addEventListener("click", () => { if (_tsUrl) { navigator.clipboard.writeText(_tsUrl); notify("Copied Tailscale URL", "success"); } });

    async function loadQrAndCode() {
      try {
        const pi = await fetch("/api/system/pwa-info").then((r) => r.json());
        _lanUrl = pi.lan_url || window.location.origin;
        _tsUrl = pi.tailscale_url || "";
        ov.querySelector("#uhLanUrl").textContent = _lanUrl;
        ov.querySelector("#uhTsUrl").textContent = _tsUrl || "Tailscale not detected on this host";
        const lanSvg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(_lanUrl)}`).then((r) => r.text());
        ov.querySelector("#uhQrLan").innerHTML = lanSvg;
        if (_tsUrl) {
          const tsSvg = await fetch(`/api/system/qr-svg?url=${encodeURIComponent(_tsUrl)}`).then((r) => r.text());
          ov.querySelector("#uhQrTs").innerHTML = tsSvg;
        } else {
          ov.querySelector("#uhQrTs").innerHTML = '<div class="gs-uhub-hint">Enable Tailscale for remote QR access.</div>';
        }
      } catch (_) {}
      try {
        const up = await fetch("/api/pair/universal").then((r) => r.json());
        if (up && up.code) ov.querySelector("#uhPairCode").textContent = String(up.code);
      } catch (_) {}
    }

    async function loadNodes(force = false) {
      const box = ov.querySelector("#uhNodesList");
      if (force) box.innerHTML = '<div class="gs-uhub-hint">Scanning LAN &amp; USB-C peers…</div>';
      try {
        const d = await fetch(`/api/mesh/status?force=${force ? "true" : "false"}`).then((r) => r.json());
        const cfg = d.config || {};
        const mode = cfg.mode || "off";
        ov.querySelectorAll(".gs-uhub-mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.uhMode === mode));
        const badge = ov.querySelector("#uhMeshBadge");
        if (badge) badge.textContent = mode === "off" ? "Local Only" : (mode.toUpperCase() + " · " + ((d.summary && d.summary.healthy_enabled) || 0) + " online");
        const nodes = d.nodes || [];
        if (!nodes.length) {
          box.innerHTML = '<div class="gs-uhub-hint">No nodes paired yet. Click <strong>Scan USB / LAN</strong> or enter a peer IP above.</div>';
          return;
        }
        box.innerHTML = nodes.map((n) => `
          <div class="gs-uhub-node-row">
            <div>
              <strong>${n.name}</strong> <span class="gs-uhub-pill">${n.link_type || "LAN"}</span>
              <div class="gs-uhub-hint">${n.host}:${n.port} · ${n.online ? "Online" : "Offline"} · ${n.ram_free_gb || "--"}/${n.ram_total_gb || "--"} GB free${n.measured_tok_s ? ` · ${n.measured_tok_s} tok/s` : (n.measured_ttft_ms ? ` · ${n.measured_ttft_ms}ms` : "")}</div>
            </div>
            <div style="display:flex;gap:6px;">
              ${n.online ? `<button type="button" class="gs-uhub-btn-sm uh-speed-btn" data-id="${n.id}">⚡ Test Speed</button>` : ""}
              ${n.source === "saved" ? `<button type="button" class="gs-uhub-btn-sm uh-del-btn" data-id="${n.id}">Remove</button>` : ""}
            </div>
          </div>
        `).join("");
        box.querySelectorAll(".uh-speed-btn").forEach((sb) => {
          sb.addEventListener("click", async () => {
            sb.disabled = true; sb.textContent = "Testing…";
            try {
              const r = await fetch(`/api/mesh/nodes/${encodeURIComponent(sb.dataset.id)}/benchmark`, { method: "POST" }).then((x) => x.json());
              if (r.ok) notify(r.tok_s ? `⚡ ${r.tok_s} tok/s (${r.ttft_ms}ms TTFT)` : `⚡ Link OK (${r.ttft_ms}ms RTT)`, "success");
              else notify(r.error || "Speed test failed", "error");
            } catch (_) { notify("Speed test failed", "error"); }
            loadNodes(false);
          });
        });
        box.querySelectorAll(".uh-del-btn").forEach((db) => {
          db.addEventListener("click", async () => {
            await fetch(`/api/mesh/nodes/${encodeURIComponent(db.dataset.id)}`, { method: "DELETE" });
            loadNodes(true);
          });
        });
      } catch (_) {
        box.innerHTML = '<div class="gs-uhub-hint">Could not load mesh status.</div>';
      }
    }

    async function loadDoctor() {
      const box = ov.querySelector("#uhDoctorList");
      box.innerHTML = '<div class="gs-uhub-hint">Running diagnostics…</div>';
      try {
        const d = await fetch("/api/system/connection-doctor").then((r) => r.json());
        const checks = d.checks || [];
        if (!checks.length) { box.innerHTML = '<div class="gs-uhub-hint">All checks OK.</div>'; return; }
        box.innerHTML = checks.map((c) => `
          <div class="gs-uhub-doc-row">
            <div><strong>${c.name || c.title || "Check"}</strong><div class="gs-uhub-hint">${c.detail || c.message || ""}</div></div>
            <span class="gs-uhub-pill">${(c.status || "OK").toUpperCase()}</span>
          </div>
        `).join("");
      } catch (_) {
        box.innerHTML = '<div class="gs-uhub-hint">Connection Doctor unavailable.</div>';
      }
    }

    ov.querySelector("#uhRefreshPairBtn").addEventListener("click", loadQrAndCode);
    ov.querySelector("#uhScanBtn").addEventListener("click", () => loadNodes(true));
    ov.querySelector("#uhRerunDoctorBtn").addEventListener("click", loadDoctor);
    ov.querySelector("#uhRestartOllamaBtn").addEventListener("click", async () => {
      notify("Restarting Ollama…", "info");
      await fetch("/api/ollama/watchdog/restart-now", { method: "POST" }).catch(() => {});
      setTimeout(loadDoctor, 1500);
    });

    ov.querySelector("#uhPairNowBtn").addEventListener("click", async () => {
      const host = (ov.querySelector("#uhPairHostInput").value || "").trim();
      const name = (ov.querySelector("#uhPairNameInput").value || "").trim();
      const out = ov.querySelector("#uhPairResult");
      if (!host) { out.textContent = "Enter a peer IP or Tailscale hostname first."; return; }
      out.textContent = "Running 2-way handshake with " + host + "…";
      try {
        const r = await fetch("/api/mesh/pair-peer", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ host, name }),
        }).then((x) => x.json());
        if (r.ok) {
          out.textContent = `✓ Paired with ${r.name || host} (${r.mutual ? "verified 2-way" : "1-way"})`;
          notify("Paired with " + (r.name || host), "success");
          loadNodes(true);
        } else {
          out.textContent = r.error || "Could not pair with " + host;
        }
      } catch (_) {
        out.textContent = "Network error while pairing with " + host;
      }
    });

    ov.querySelectorAll(".gs-uhub-mode-btn").forEach((mb) => {
      mb.addEventListener("click", async () => {
        await fetch("/api/mesh/config", {
          method: "PUT", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode: mb.dataset.uhMode }),
        });
        notify("Mesh Mode: " + mb.textContent, "success");
        loadNodes(false);
        document.getElementById("meshScanBtn")?.click();
      });
    });

    ov.querySelector("#uhFitCheckBtn").addEventListener("click", async () => {
      const out = ov.querySelector("#uhFitOut");
      try {
        const r = await fetch("/api/mesh/predict-model-fit", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            params_b: Number(ov.querySelector("#uhFitParams").value || 12),
            quant: ov.querySelector("#uhFitQuant").value || "q4",
            pool_ram_gb: Number(ov.querySelector("#uhFitRam").value || 32),
          }),
        }).then((x) => x.json());
        out.textContent = r.summary || r.recommendation || JSON.stringify(r);
      } catch (_) { out.textContent = "Fit predictor failed."; }
    });

    ov.querySelector("#uhWolBtn").addEventListener("click", async () => {
      const mac = (ov.querySelector("#uhWolMac").value || "").trim();
      const out = ov.querySelector("#uhWolOut");
      if (!mac) { out.textContent = "Enter a MAC address first."; return; }
      const r = await fetch("/api/mesh/wol", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mac }),
      }).then((x) => x.json()).catch(() => ({ ok: false }));
      out.textContent = r.ok ? "Magic Wake-on-LAN packet sent to " + mac : (r.error || "WoL failed.");
    });

    ov.querySelector("#uhThermBtn").addEventListener("click", async () => {
      const url = (ov.querySelector("#uhThermUrl").value || "").trim();
      const out = ov.querySelector("#uhWolOut");
      if (!url) { out.textContent = "Enter a node URL first."; return; }
      const r = await fetch(`/api/mesh/closet-telemetry?node_url=${encodeURIComponent(url)}`).then((x) => x.json()).catch(() => null);
      out.textContent = r ? JSON.stringify(r) : "Could not read telemetry from " + url;
    });

    /* Tab 3 proxies to existing tested Studio handlers */
    const proxyBtn = (id, targetId) => {
      const el = ov.querySelector(id);
      if (el) el.addEventListener("click", () => { close(); document.getElementById(targetId)?.click(); });
    };
    proxyBtn("#uhVentoySync", "ventoySyncBtn");
    proxyBtn("#uhVentoyPush", "ventoyPushModelBtn");
    proxyBtn("#uhBenchImport", "benchImportBtn");
    proxyBtn("#uhBenchDiff", "benchDiffBtn");
    proxyBtn("#uhBenchCust", "benchCustomerBtn");

    ov._refreshAll = (tab) => {
      if (tab) {
        ov.querySelectorAll(".gs-uhub-tab").forEach((b) => b.classList.toggle("active", b.dataset.uhubTab === tab));
        ov.querySelectorAll(".gs-uhub-pane").forEach((p) => p.classList.toggle("active", p.dataset.uhubPane === tab));
      }
      loadQrAndCode();
      loadNodes(false);
      loadDoctor();
    };
    return ov;
  }

  function openUnifiedDevicesHub(tab = "pair") {
    const ov = ensureUnifiedHubModal();
    if (window.GemmaCloseAllPopovers) window.GemmaCloseAllPopovers(null);
    ov.classList.remove("hidden");
    ov._refreshAll(tab);
  }
  window.openGemmaUnifiedDevicesHub = openUnifiedDevicesHub;
  /* Redirect ALL legacy scattered hub/closet/rack openers into the ONE unified hub */
  window.openGemmaDevicesHub = () => openUnifiedDevicesHub("pair");
  window.openGemmaClosetDashboard = () => openUnifiedDevicesHub("pair");
  window.GemmaOpenFleetRack = () => openUnifiedDevicesHub("mesh");

  /* ── 4. Reorganize & Trim Settings Menu + Fix • Tools Quick Menu ────────── */
  function rebuildCohesiveMenus() {
    /* 4a. Rebuild #gsV104SettingsMenu into 3 clean, non-redundant groups */
    const smenu = document.getElementById("gsV104SettingsMenu");
    if (smenu && !smenu.dataset.v1124Cohesive) {
      smenu.dataset.v1124Cohesive = "1";
      smenu.innerHTML = `
        <div class="gs-v104-menu-head">
          <span>Gemma Studio Settings</span>
          <button type="button" class="gs-copy-btn" id="gsV104SettingsClose" aria-label="Close Settings">×</button>
        </div>
        <div class="gs-set-grp">Workspace</div>
        <button type="button" class="gs-v104-item" data-act="model"><span>Model &amp; App Settings</span><small>Tune · Boost</small></button>
        <button type="button" class="gs-v104-item" data-act="models"><span>Models &amp; Downloader</span><small>Gemma · Gemini</small></button>
        <button type="button" class="gs-v104-item" data-act="memory"><span>Memory &amp; Saved Context</span><small>Context</small></button>
        <button type="button" class="gs-v104-item" data-act="files"><span>Workspace Files &amp; Backup</span><small>Files</small></button>

        <div class="gs-set-grp">Devices &amp; Integrations</div>
        <button type="button" class="gs-v104-item" data-act="hub"><span>Devices, Mesh &amp; Pairing Hub</span><small>QR · LAN · USB</small></button>
        <button type="button" class="gs-v104-item" data-act="accounts"><span>Accounts, API Vault &amp; Apps</span><small>Keys · Tools</small></button>

        <div class="gs-set-grp">View &amp; Setup</div>
        <button type="button" class="gs-v104-item" data-act="view"><span>View Mode</span><small id="gsSettingsViewBadge">Standard</small></button>
        <button type="button" class="gs-v104-item" data-act="quickbar"><span>Toggle Quick Controls Bar</span><small>⚡ Tune</small></button>
        <button type="button" class="gs-v104-item" data-act="wizard"><span>Setup Wizard</span><small>Guided</small></button>
      `;
      const closeS = () => smenu.classList.add("hidden");
      smenu.querySelector("#gsV104SettingsClose")?.addEventListener("click", closeS);
      const actions = {
        model: () => document.getElementById("modelSettingsBtn")?.click(),
        models: () => document.getElementById("openModelsBtn")?.click() || document.querySelector(".sidebar-footer button")?.click(),
        memory: () => document.getElementById("openMemoryBtn")?.click(),
        files: () => (() => { document.getElementById("modelSettingsBtn")?.click(); setTimeout(() => document.getElementById("backupExportBtn")?.scrollIntoView({ behavior: "smooth", block: "center" }), 180); })(),
        hub: () => openUnifiedDevicesHub("pair"),
        accounts: () => (typeof window.openGemmaAccountSync === "function" ? window.openGemmaAccountSync() : document.getElementById("openAccountSyncBtn")?.click()),
        view: () => cycleViewMode(),
        quickbar: () => toggleQuickControlsBar(),
        wizard: () => (typeof window.openGemmaSetupWizard === "function" ? window.openGemmaSetupWizard() : notify("Setup Wizard ready", "info")),
      };
      smenu.querySelectorAll("[data-act]").forEach((b) => {
        b.addEventListener("click", () => {
          closeS();
          const fn = actions[b.dataset.act];
          if (fn) fn();
        });
      });
    }

    /* 4b. Fix bottom-right • Tools Quick Menu (consolidate Devices/Closet + fix View Mode & Quick Controls) */
    const tmenu = document.getElementById("gsToolsMenu");
    if (tmenu && !tmenu.dataset.v1124Fixed) {
      tmenu.dataset.v1124Fixed = "1";
      const closetBtn = tmenu.querySelector("#gsMenuClosetBtn");
      if (closetBtn) closetBtn.style.display = "none";
      const devBtn = tmenu.querySelector("#gsMenuDevicesBtn");
      if (devBtn) devBtn.innerHTML = '<span>Devices, Mesh &amp; Pairing</span><span class="gs912-menu-sub">QR · LAN</span>';

      const replaceClick = (id, fn) => {
        const oldEl = tmenu.querySelector(id);
        if (!oldEl) return;
        const clone = oldEl.cloneNode(true);
        oldEl.parentNode.replaceChild(clone, oldEl);
        clone.addEventListener("click", () => {
          tmenu.classList.remove("open");
          document.getElementById("gsToolsHubBtn")?.setAttribute("aria-expanded", "false");
          fn();
        });
      };
      replaceClick("#gsMenuDevicesBtn", () => openUnifiedDevicesHub("pair"));
      replaceClick("#gsMenuModeBtn", () => cycleViewMode());
      replaceClick("#gsMenuDeckBtn", () => toggleQuickControlsBar());
    }

    /* 4c. Slim down #meshPopover: hide USB/Bench clutter (now in Hub Tab 3) & add 1 clean Hub button */
    const mpop = document.getElementById("meshPopover");
    if (mpop && !mpop.dataset.v1124Slim) {
      mpop.dataset.v1124Slim = "1";
      ["ventoySymbiosisRow", "meshExportKitBtn", "benchImportBtn", "openFleetRackBtn"].forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.style.display = "none";
      });
      const hubBtn = document.createElement("button");
      hubBtn.type = "button";
      hubBtn.id = "meshOpenUnifiedHubBtn";
      hubBtn.className = "gs-uhub-btn-primary";
      hubBtn.style.cssText = "width:100%;margin-top:10px;";
      hubBtn.textContent = "Open Devices, Pairing & Bench Hub →";
      hubBtn.addEventListener("click", () => {
        mpop.classList.add("hidden");
        openUnifiedDevicesHub("pair");
      });
      mpop.appendChild(hubBtn);
    }

    applyViewMode(getViewMode(), false);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => setTimeout(rebuildCohesiveMenus, 450));
  } else {
    setTimeout(rebuildCohesiveMenus, 450);
  }
  setTimeout(rebuildCohesiveMenus, 1600);
})();


/* === gamepad_nav.js === */
/* Gemma Suite v12.3.4 — Intuitive Universal Controller Navigation & UI Scale Manager
 * Works on PC gaming handhelds, GemmaTurbo OS handhelds, Xbox, PlayStation,
 * Switch Pro, and any standard USB/Bluetooth PC controller via the W3C Gamepad API.
 *
 * Controls:
 *   D-Pad / Left Stick : 2D Spatial Navigation across buttons, cards, inputs & modals
 *   Right Stick        : Smooth scroll active chat / modal / panel
 *   A (Btn 0)          : Click / activate focused item (opens OS keyboard on text inputs)
 *   B (Btn 1)          : Back / close active modal or popover / blur input
 *   X (Btn 2)          : Focus chat prompt input
 *   Y (Btn 3)          : Open/toggle Devices & Mesh panel
 *   LB / RB (Btn 4/5)  : Switch tabs inside open modal or top Quick Controls bar
 *   Start (Btn 9)      : Toggle Settings menu
 *   Select (Btn 8)     : Show/hide bottom Controller Legend HUD
 */
(() => {
  if (window.__GemmaGamepadNavLoaded) return;
  window.__GemmaGamepadNavLoaded = true;

  /* ===== 1. Persistent UI Scale Preset (Auto / Compact / Standard / Handheld / TV) ===== */
  const SCALE_KEY = "gemma_ui_scale";
  function applyUiScale(mode) {
    const valid = ["auto", "compact", "standard", "handheld", "tv"];
    const val = valid.includes(mode) ? mode : "auto";
    if (val === "auto") {
      document.documentElement.removeAttribute("data-ui-scale");
    } else {
      document.documentElement.setAttribute("data-ui-scale", val);
    }
    try { localStorage.setItem(SCALE_KEY, val); } catch (_) {}
  }
  try {
    applyUiScale(localStorage.getItem(SCALE_KEY) || "auto");
  } catch (_) {}
  window.setGemmaUiScale = applyUiScale;

  function injectScaleControlIntoSettings() {
    const host =
      document.getElementById("gsV104SettingsMenu") ||
      document.getElementById("settingsBackdrop") ||
      document.querySelector(".settings-dropdown, .settings-panel, #settingsModal .modal-body");
    if (!host || document.getElementById("gemmaUiScaleWrap")) return;
    const wrap = document.createElement("div");
    wrap.id = "gemmaUiScaleWrap";
    wrap.style.cssText =
      "display:flex;align-items:center;justify-content:space-between;gap:8px;" +
      "padding:8px 10px;margin:6px 0;border-radius:8px;" +
      "background:rgba(15,23,42,0.72);border:1px solid rgba(148,163,184,0.22);font-size:12.5px;";
    const cur = (() => { try { return localStorage.getItem(SCALE_KEY) || "auto"; } catch (_) { return "auto"; } })();
    wrap.innerHTML =
      `<label for="gemmaUiScaleSelect" style="font-weight:600;color:#e2e8f0;white-space:nowrap;">🖥️ UI Scale</label>` +
      `<select id="gemmaUiScaleSelect" style="padding:4px 8px;border-radius:6px;background:#0f172a;color:#f8fafc;border:1px solid rgba(45,212,191,0.45);font-size:12px;">` +
      `<option value="auto"${cur === "auto" ? " selected" : ""}>Auto (Responsive)</option>` +
      `<option value="compact"${cur === "compact" ? " selected" : ""}>Compact (90%)</option>` +
      `<option value="standard"${cur === "standard" ? " selected" : ""}>Standard (100%)</option>` +
      `<option value="handheld"${cur === "handheld" ? " selected" : ""}>Handheld (112%)</option>` +
      `<option value="tv"${cur === "tv" ? " selected" : ""}>TV / Couch (124%)</option>` +
      `</select>`;
    host.appendChild(wrap);
    const sel = wrap.querySelector("#gemmaUiScaleSelect");
    if (sel) sel.addEventListener("change", () => applyUiScale(sel.value));
  }

  /* ===== 2. Controller Legend HUD ===== */
  let hudHiddenByUser = false;
  let hudEl = null;

  function ensureHud() {
    if (hudEl) return hudEl;
    hudEl = document.createElement("div");
    hudEl.id = "gemmaGamepadHud";
    hudEl.className = "visible";
    hudEl.innerHTML =
      `<span class="gp-key"><span class="gp-pill">D-Pad / LS</span> Move</span>` +
      `<span class="gp-key"><span class="gp-pill">A</span> Select</span>` +
      `<span class="gp-key"><span class="gp-pill">B</span> Back</span>` +
      `<span class="gp-key"><span class="gp-pill">X</span> Chat</span>` +
      `<span class="gp-key"><span class="gp-pill">Y</span> Devices</span>` +
      `<span class="gp-key"><span class="gp-pill">LB/RB</span> Tabs</span>` +
      `<span class="gp-key"><span class="gp-pill">RS</span> Scroll</span>` +
      `<span class="gp-key"><span class="gp-pill">Start</span> Settings</span>`;
    document.body.appendChild(hudEl);
    return hudEl;
  }

  let currentEl = null;

  function activateGamepadMode() {
    if (!document.body.classList.contains("gamepad-active")) {
      document.body.classList.add("gamepad-active");
    }
    const hud = ensureHud();
    if (!hudHiddenByUser) hud.classList.add("visible");
  }

  function deactivateGamepadMode() {
    document.body.classList.remove("gamepad-active");
    if (currentEl) {
      currentEl.classList.remove("gp-focus");
      currentEl = null;
    }
  }

  // Hide controller ring & HUD automatically when mouse or touch is used
  let lastMouseTs = 0;
  window.addEventListener("mousemove", () => {
    const now = performance.now();
    if (now - lastMouseTs > 120) {
      lastMouseTs = now;
      if (document.body.classList.contains("gamepad-active")) deactivateGamepadMode();
    }
  }, { passive: true });
  window.addEventListener("touchstart", () => {
    if (document.body.classList.contains("gamepad-active")) deactivateGamepadMode();
  }, { passive: true });

  /* ===== 3. Focusable Discovery & Modal Scoping ===== */
  const FOCUS_SELECTOR = [
    "button:not([disabled])",
    "a[href]",
    "input:not([disabled]):not([type='hidden'])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[role='button']:not([aria-disabled='true'])",
    "[tabindex]:not([tabindex='-1'])",
    ".quick-card",
    ".starter-card",
    ".conv-item",
    ".tab-btn"
  ].join(",");

  function isVisible(el) {
    if (!el || !el.isConnected) return false;
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || parseFloat(style.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 4 && r.height > 4;
  }

  function getActiveScope() {
    const openDialog = document.querySelector("dialog[open]");
    if (openDialog && isVisible(openDialog)) return openDialog;
    const modals = Array.from(
      document.querySelectorAll(".modal:not(.hidden), .modal-overlay:not(.hidden), .modal-backdrop:not(.hidden), [role='dialog']:not(.hidden)")
    ).filter(isVisible);
    if (modals.length) return modals[modals.length - 1];
    return document.body;
  }

  function getFocusables() {
    const scope = getActiveScope();
    return Array.from(scope.querySelectorAll(FOCUS_SELECTOR)).filter(isVisible);
  }

  function setFocus(el) {
    if (!el) return;
    if (currentEl && currentEl !== el) currentEl.classList.remove("gp-focus");
    currentEl = el;
    currentEl.classList.add("gp-focus");
    try {
      currentEl.focus({ preventScroll: true });
    } catch (_) {}
    try {
      currentEl.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "nearest" });
    } catch (_) {}
  }

  /* ===== 4. 2D Spatial Navigation ===== */
  function moveFocus(dir) {
    const items = getFocusables();
    if (!items.length) return;
    if (!currentEl || !isVisible(currentEl) || !items.includes(currentEl)) {
      setFocus(items[0]);
      return;
    }
    const cur = currentEl.getBoundingClientRect();
    const cx = cur.left + cur.width / 2;
    const cy = cur.top + cur.height / 2;

    let best = null;
    let bestScore = Infinity;

    for (const el of items) {
      if (el === currentEl) continue;
      const r = el.getBoundingClientRect();
      const ex = r.left + r.width / 2;
      const ey = r.top + r.height / 2;
      const dx = ex - cx;
      const dy = ey - cy;

      if (dir === "right" && dx <= 4) continue;
      if (dir === "left" && dx >= -4) continue;
      if (dir === "down" && dy <= 4) continue;
      if (dir === "up" && dy >= -4) continue;

      const primary = (dir === "left" || dir === "right") ? Math.abs(dx) : Math.abs(dy);
      const secondary = (dir === "left" || dir === "right") ? Math.abs(dy) : Math.abs(dx);
      // Strongly prefer aligned elements in the same row/column
      const score = primary + secondary * 2.4;
      if (score < bestScore) {
        bestScore = score;
        best = el;
      }
    }
    if (best) setFocus(best);
  }

  /* ===== 5. Intuitive Action Handlers ===== */
  function clickOrActivate() {
    if (!currentEl || !isVisible(currentEl)) {
      const items = getFocusables();
      if (items.length) setFocus(items[0]);
      return;
    }
    const tag = currentEl.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
      currentEl.focus();
      if (tag === "INPUT" && (currentEl.type === "checkbox" || currentEl.type === "radio" || currentEl.type === "button" || currentEl.type === "submit")) {
        currentEl.click();
      }
      return;
    }
    currentEl.click();
  }

  function handleBack() {
    const active = document.activeElement;
    if (active && (active.tagName === "INPUT" || active.tagName === "TEXTAREA")) {
      active.blur();
      return;
    }
    const scope = getActiveScope();
    if (scope !== document.body) {
      const closeBtn = scope.querySelector(".modal-close, .close-btn, [data-close], button[aria-label*='Close' i]");
      if (closeBtn && isVisible(closeBtn)) {
        closeBtn.click();
        currentEl = null;
        return;
      }
      if (scope.tagName === "DIALOG" && typeof scope.close === "function") {
        scope.close();
        currentEl = null;
        return;
      }
    }
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  }

  function focusChatInput() {
    const inp =
      document.getElementById("promptInput") ||
      document.getElementById("promptInput") ||
      document.querySelector("textarea#messageInput, textarea.composer-input, textarea");
    if (inp && isVisible(inp)) {
      setFocus(inp);
      inp.focus();
    }
  }

  function toggleDevicesPanel() {
    const btn =
      document.getElementById("meshBtn") ||
      document.getElementById("openDevicesHubBtn") ||
      document.querySelector("[data-tab='devices'], button[title*='Device' i], button[title*='Mesh' i]");
    if (btn && isVisible(btn)) btn.click();
  }

  function toggleSettingsMenu() {
    const btn =
      document.getElementById("gsV104SettingsBtn") ||
      document.querySelector("button[aria-label*='Settings' i], button[title*='Settings' i]");
    if (btn && isVisible(btn)) btn.click();
  }

  function cycleTabs(step) {
    const scope = getActiveScope();
    let tabs = Array.from(scope.querySelectorAll("[role='tab'], .tab-btn, .modal-tab, .qc-tab")).filter(isVisible);
    if (!tabs.length) {
      tabs = Array.from(document.querySelectorAll(".quick-controls-bar button, .qc-bar button")).filter(isVisible);
    }
    if (tabs.length < 2) return;
    let idx = tabs.findIndex((t) => t.classList.contains("active") || t.getAttribute("aria-selected") === "true");
    if (idx < 0) idx = 0;
    const next = tabs[(idx + step + tabs.length) % tabs.length];
    if (next) {
      next.click();
      setFocus(next);
    }
  }

  function scrollActiveContainer(dy) {
    const scope = getActiveScope();
    const candidates = [
      scope !== document.body ? scope : null,
      document.getElementById("chatViewport"),
      document.querySelector(".messages-container, .chat-messages, main"),
      document.scrollingElement,
    ].filter(Boolean);
    for (const c of candidates) {
      if (c.scrollHeight > c.clientHeight + 8) {
        c.scrollBy({ top: dy, behavior: "auto" });
        return;
      }
    }
  }

  /* ===== 6. 60fps Gamepad Polling Loop ===== */
  const prevButtons = new Map();
  let lastDir = null;
  let dirHeldSince = 0;
  let lastDirFire = 0;
  const DEADZONE = 0.42;
  const SCROLL_DEADZONE = 0.22;

  function pollGamepads() {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    const now = performance.now();

    for (let i = 0; i < pads.length; i++) {
      const gp = pads[i];
      if (!gp || !gp.connected) continue;

      const btns = gp.buttons || [];
      const axes = gp.axes || [];
      const pressed = (idx) => !!(btns[idx] && (btns[idx].pressed || btns[idx].value > 0.5));
      const keyBase = `${i}:`;

      const justPressed = (idx) => {
        const cur = pressed(idx);
        const was = !!prevButtons.get(keyBase + idx);
        prevButtons.set(keyBase + idx, cur);
        return cur && !was;
      };

      // Directional input (D-Pad 12-15 or Left Stick axes 0/1)
      let dir = null;
      if (pressed(12) || (axes[1] || 0) < -DEADZONE) dir = "up";
      else if (pressed(13) || (axes[1] || 0) > DEADZONE) dir = "down";
      else if (pressed(14) || (axes[0] || 0) < -DEADZONE) dir = "left";
      else if (pressed(15) || (axes[0] || 0) > DEADZONE) dir = "right";

      if (dir) {
        activateGamepadMode();
        if (dir !== lastDir) {
          lastDir = dir;
          dirHeldSince = now;
          lastDirFire = now;
          moveFocus(dir);
        } else {
          const delay = (now - dirHeldSince > 360) ? 125 : 360;
          if (now - lastDirFire >= delay) {
            lastDirFire = now;
            moveFocus(dir);
          }
        }
      } else if (lastDir) {
        lastDir = null;
      }

      // Right Stick Smooth Scroll (axes[3] vertical)
      const ry = axes[3] || 0;
      if (Math.abs(ry) > SCROLL_DEADZONE) {
        activateGamepadMode();
        scrollActiveContainer(ry * 22);
      }

      // Face & Shoulder Buttons
      if (justPressed(0)) { activateGamepadMode(); clickOrActivate(); }
      if (justPressed(1)) { activateGamepadMode(); handleBack(); }
      if (justPressed(2)) { activateGamepadMode(); focusChatInput(); }
      if (justPressed(3)) { activateGamepadMode(); toggleDevicesPanel(); }
      if (justPressed(4)) { activateGamepadMode(); cycleTabs(-1); }
      if (justPressed(5)) { activateGamepadMode(); cycleTabs(1); }
      if (justPressed(9)) { activateGamepadMode(); toggleSettingsMenu(); }
      if (justPressed(8)) {
        activateGamepadMode();
        hudHiddenByUser = !hudHiddenByUser;
        const h = ensureHud();
        h.classList.toggle("visible", !hudHiddenByUser);
      }
      // Track remaining buttons so state stays synced
      for (const extra of [6, 7, 10, 11]) justPressed(extra);
    }

    requestAnimationFrame(pollGamepads);
  }

  window.addEventListener("gamepadconnected", () => {
    activateGamepadMode();
  });

  document.addEventListener("DOMContentLoaded", () => {
    injectScaleControlIntoSettings();
    setTimeout(injectScaleControlIntoSettings, 1200);
    requestAnimationFrame(pollGamepads);
  });
})();


/* === handheld_v12.js === */
/* Gemma Studio v12.3.4 — GemmaTurbo OS v4.3.4 Console Bar & Idle Performance Guard */
(function () {
  if (window.__gemmaHandheldV12Init) return;
  window.__gemmaHandheldV12Init = true;

  async function initHandheldBar() {
    try {
      const r = await fetch('/api/handheld/status', { cache: 'no-store' });
      if (!r.ok) return;
      const st = await r.json();
      if (!st || !st.is_gemmaturbo) return;

      document.documentElement.dataset.gemmaturbo = '4.3.4';
      const anchor = document.querySelector('.topbar-actions, .top-actions, header');
      if (!anchor || document.getElementById('gtV4ModeBar')) return;

      const bar = document.createElement('div');
      bar.id = 'gtV4ModeBar';
      bar.style.cssText = 'display:inline-flex;align-items:center;gap:6px;margin-right:6px;';
      bar.innerHTML =
        '<button type="button" id="gtV4AccBtn" class="btn-chip" title="Switch to Lid-Closed Clamshell Accelerator Mode">⚡ Accelerator</button>' +
        '<button type="button" id="gtV4GameBtn" class="btn-chip" style="background:var(--accent,#38bdf8);color:var(--accent-fg,#082f49);font-weight:700;" title="Reclaim 100% RAM and return to SteamOS Game Mode">🎮 Game Mode</button>';
      anchor.prepend(bar);

      document.getElementById('gtV4GameBtn')?.addEventListener('click', async () => {
        await fetch('/api/handheld/mode', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mode: 'game' }),
        });
      });

      document.getElementById('gtV4AccBtn')?.addEventListener('click', async () => {
        await fetch('/api/handheld/mode', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mode: 'accelerator' }),
        });
      });
    } catch (_e) {
      // Desktop mode or offline — zero overhead
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initHandheldBar);
  } else {
    initHandheldBar();
  }

  async function pollFailoverPill() {
    if (document.visibilityState === 'hidden') return;
    try {
      const r = await fetch('/api/mesh/failover-status', { cache: 'no-store' });
      if (!r.ok) return;
      const st = await r.json();
      let pill = document.getElementById('gtFailoverPill');
      if (st && st.failover_active) {
        if (!pill) {
          const anchor = document.querySelector('.topbar-actions, .top-actions, header');
          if (!anchor) return;
          pill = document.createElement('span');
          pill.id = 'gtFailoverPill';
          pill.style.cssText = 'display:inline-flex;align-items:center;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;background:rgba(245,158,11,.18);color:#fbbf24;border:1px solid rgba(245,158,11,.4);margin-right:6px;';
          anchor.prepend(pill);
        }
        pill.textContent = '⚡ ' + (st.active_model ? ('Local Failover: ' + st.active_model) : 'Local Failover Active');
      } else if (pill) {
        pill.remove();
      }
    } catch (_e) {}
  }

  window.gemmaPushFleetUpdate = async function () {
    try {
      const r = await fetch('/api/fleet/push-update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sync_ventoy: true, notify_nodes: true }),
      });
      return await r.json();
    } catch (e) {
      return { ok: false, error: String(e) };
    }
  };

  setInterval(pollFailoverPill, 12000);

})();


/* === external_providers.js === */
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


/* === debug_reporter.js === */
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

