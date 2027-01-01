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
