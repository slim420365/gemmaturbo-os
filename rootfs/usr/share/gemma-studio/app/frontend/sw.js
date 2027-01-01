/* Gemma Studio v10.5.2 Service Worker — PWA installability + safe network-first caching */
const CACHE_NAME = 'gemma-studio-v10.5.2';
const STATIC_ASSETS = [
  '/manifest.webmanifest',
  '/static/icon.svg',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/icons/icon-512-maskable.png',
  '/static/icons/apple-touch-icon.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(STATIC_ASSETS).catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // Always bypass cache for live API / streaming endpoints
  if (url.pathname.startsWith('/api/')) return;

  // Cache-first for static icons & manifest
  if (url.pathname.startsWith('/static/icons/') || url.pathname === '/manifest.webmanifest') {
    event.respondWith(
      caches.match(req).then((cached) => cached || fetch(req).then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      }))
    );
    return;
  }

  // Network-first for HTML/JS/CSS so upgrades always show immediately
  event.respondWith(
    fetch(req).catch(() => caches.match(req).then((cached) => cached || new Response(
      '<!doctype html><html><body style="font-family:sans-serif;background:#0b1220;color:#e2e8f0;padding:2rem;">' +
      '<h2>Gemma Studio host unreachable</h2>' +
      '<p>Verify your primary Gemma Studio host is running on your LAN or Tailscale tailnet, then tap Retry.</p>' +
      '<button onclick="location.reload()" style="padding:10px 18px;border-radius:8px;border:0;background:#0d9488;color:#fff;font-size:15px;">Retry</button>' +
      '</body></html>',
      { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
    )))
  );
});
