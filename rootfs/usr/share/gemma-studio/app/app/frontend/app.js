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
