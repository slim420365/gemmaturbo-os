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
