/* Shared helpers: CSRF-aware fetch, toasts, theme toggle, dashboard language preference. */
(function () {
  'use strict';

  const csrfToken = () => {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : '';
  };

  async function api(url, options) {
    const opts = options || {};
    const init = {
      method: opts.method || 'GET',
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'X-CSRFToken': csrfToken() },
    };
    if (opts.body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.body);
    }
    let response;
    try {
      response = await fetch(url, init);
    } catch (err) {
      throw { message: 'Network error. Check your connection and try again.', status: 0 };
    }
    let data = {};
    try { data = await response.json(); } catch (err) { /* empty body */ }
    if (response.status === 401) {
      window.location.href = '/accounts/login/?next=' + encodeURIComponent(window.location.pathname);
      throw { message: 'Please log in again.', status: 401 };
    }
    if (!response.ok) {
      throw { message: data.error || 'Something went wrong. Please try again.', status: response.status, data: data };
    }
    return data;
  }

  function toast(message, kind) {
    const host = document.getElementById('toasts');
    if (!host || !window.bootstrap) return;
    const el = document.createElement('div');
    el.className = 'toast align-items-center border-0 text-bg-' + (kind || 'dark');
    el.setAttribute('role', 'status');
    el.setAttribute('aria-live', 'polite');
    const body = document.createElement('div');
    body.className = 'd-flex';
    const text = document.createElement('div');
    text.className = 'toast-body';
    text.textContent = message;
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'btn-close btn-close-white me-2 m-auto';
    close.setAttribute('data-bs-dismiss', 'toast');
    close.setAttribute('aria-label', 'Close');
    body.append(text, close);
    el.appendChild(body);
    host.appendChild(el);
    const t = new bootstrap.Toast(el, { delay: 3200 });
    el.addEventListener('hidden.bs.toast', () => el.remove());
    t.show();
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      ta.remove();
      return ok;
    }
  }

  window.MC = { api: api, toast: toast, copyText: copyText, csrfToken: csrfToken };

  // ---- Theme toggle (dark mode) ----
  const toggle = document.getElementById('theme-toggle');
  if (toggle) {
    toggle.addEventListener('click', function () {
      const root = document.documentElement;
      const next = root.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-bs-theme', next);
      try { localStorage.setItem('mc-theme', next); } catch (e) { /* private mode */ }
      if (document.body.dataset.authenticated === 'true') {
        api(document.body.dataset.preferencesUrl, { method: 'PATCH', body: { theme: next } }).catch(function () {});
      }
    });
  }

  // ---- Dashboard: reply-language preference ----
  const prefLang = document.getElementById('pref-lang');
  if (prefLang) {
    prefLang.addEventListener('change', async function () {
      try {
        await api(document.body.dataset.preferencesUrl, { method: 'PATCH', body: { preferred_language: prefLang.value } });
        const label = prefLang.options[prefLang.selectedIndex].text.replace(/\s*\(.*\)$/, '');
        const hint = document.querySelector('.stat-hint');
        if (hint) hint.textContent = 'Used when auto-detect is unsure. Currently ' + label + '.';
        toast('Language preference saved', 'success');
      } catch (err) {
        toast(err.message, 'danger');
      }
    });
  }
})();
