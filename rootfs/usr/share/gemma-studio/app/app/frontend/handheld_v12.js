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
