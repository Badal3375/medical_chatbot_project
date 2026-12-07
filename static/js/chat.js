/* Chat workspace: sidebar, messages, sending, feedback, rename/delete, language selection. */
(function () {
  'use strict';

  const MC = window.MC;
  const API = '/api/v1';
  const initial = JSON.parse(document.getElementById('initial-data').textContent);
  const $ = (id) => document.getElementById(id);

  const els = {
    list: $('conv-list'), search: $('conv-search'), newChat: $('new-chat'), title: $('chat-title'),
    lang: $('lang-select'), menu: $('chat-menu'), messages: $('messages'), welcome: $('welcome'),
    suggest: $('suggest-grid'), form: $('composer'), input: $('input'), send: $('send'),
    counter: $('counter'), error: $('composer-error'),
    exportTxt: $('act-export-txt'), exportMd: $('act-export-md'), exportJson: $('act-export-json'),
    rename: $('act-rename'), del: $('act-delete'),
  };
  const thread = document.createElement('div');
  thread.className = 'chat-inner';
  els.messages.appendChild(thread);

  const state = {
    conversations: initial.conversations.slice(),
    current: initial.current,
    messages: initial.messages.slice(),
    setting: initial.current ? initial.current.language : 'auto',
    sending: false,
    filter: '',
  };
  const langName = {};
  initial.languages.forEach((l) => { langName[l.code] = l.name; });
  const userInitial = (document.querySelector('.avatar-sm') || { textContent: 'U' }).textContent.trim() || 'U';

  // ---------- helpers ----------
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  function inline(text) {
    let t = esc(text);
    t = t.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    t = t.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    t = t.replace(/(^|[^*\w])\*([^*\s][^*\n]*?)\*(?!\*)/g, '$1<em>$2</em>');
    t = t.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    return t;
  }

  /* Minimal, XSS-safe Markdown: all input is HTML-escaped before any tag is produced. */
  function renderMarkdown(src) {
    const lines = String(src).replace(/\r\n?/g, '\n').split('\n');
    const out = [];
    let list = null, para = [], inCode = false, code = [];
    const flushPara = () => { if (para.length) { out.push('<p>' + inline(para.join('\n')).replace(/\n/g, '<br>') + '</p>'); para = []; } };
    const closeList = () => { if (list) { out.push('</' + list + '>'); list = null; } };
    for (const raw of lines) {
      if (/^```/.test(raw.trim())) {
        if (inCode) { out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>'); code = []; inCode = false; }
        else { flushPara(); closeList(); inCode = true; }
        continue;
      }
      if (inCode) { code.push(raw); continue; }
      const line = raw.trimEnd();
      if (!line.trim()) { flushPara(); closeList(); continue; }
      let m;
      if ((m = line.match(/^(#{1,6})\s+(.*)$/))) { flushPara(); closeList(); const lvl = Math.min(m[1].length + 2, 5); out.push('<h' + lvl + '>' + inline(m[2]) + '</h' + lvl + '>'); continue; }
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(line.trim())) { flushPara(); closeList(); out.push('<hr>'); continue; }
      if ((m = line.match(/^\s*[-*\u2022]\s+(.*)$/))) { flushPara(); if (list !== 'ul') { closeList(); out.push('<ul>'); list = 'ul'; } out.push('<li>' + inline(m[1]) + '</li>'); continue; }
      if ((m = line.match(/^\s*\d+[.)]\s+(.*)$/))) { flushPara(); if (list !== 'ol') { closeList(); out.push('<ol>'); list = 'ol'; } out.push('<li>' + inline(m[1]) + '</li>'); continue; }
      if ((m = line.match(/^>\s?(.*)$/))) { flushPara(); closeList(); out.push('<blockquote>' + inline(m[1]) + '</blockquote>'); continue; }
      closeList();
      para.push(line);
    }
    if (inCode) out.push('<pre><code>' + esc(code.join('\n')) + '</code></pre>');
    flushPara(); closeList();
    return out.join('');
  }

  function fmtTime(iso) {
    try {
      return new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    } catch (e) { return ''; }
  }

  function scrollDown(smooth) {
    els.messages.scrollTo({ top: els.messages.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
  }

  function showError(text) { els.error.textContent = text; els.error.classList.remove('d-none'); }
  function hideError() { els.error.classList.add('d-none'); els.error.textContent = ''; }

  function autosize() {
    els.input.style.height = 'auto';
    els.input.style.height = Math.min(els.input.scrollHeight, 180) + 'px';
  }
  function updateCounter() {
    const len = els.input.value.length;
    els.counter.textContent = len > initial.max_length * 0.7 ? len + ' / ' + initial.max_length : '';
  }
  function setBusy(busy) {
    state.sending = busy;
    els.send.disabled = busy;
    els.input.disabled = busy;
  }

  // ---------- sidebar ----------
  function renderSidebar() {
    const q = state.filter.toLowerCase();
    const items = state.conversations.filter((c) => !q || c.title.toLowerCase().includes(q));
    els.list.textContent = '';
    if (!items.length) {
      const empty = document.createElement('div');
      empty.className = 'conv-empty';
      empty.textContent = q ? 'No chats match your search.' : 'Your conversations will appear here.';
      els.list.appendChild(empty);
      return;
    }
    items.forEach((c) => {
      const row = document.createElement('div');
      row.className = 'conv-item' + (state.current && state.current.id === c.id ? ' active' : '');
      const link = document.createElement('a');
      link.className = 'conv-link';
      link.href = c.url;
      link.dataset.id = c.id;
      link.textContent = c.title;
      link.title = c.title;
      if (state.current && state.current.id === c.id) link.setAttribute('aria-current', 'page');
      row.appendChild(link);
      [['rename', 'bi-pencil', 'Rename'], ['delete', 'bi-trash', 'Delete']].forEach(([act, icon, label]) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'btn btn-icon conv-menu';
        b.dataset.act = act;
        b.dataset.id = c.id;
        b.setAttribute('aria-label', label + ' ' + c.title);
        b.innerHTML = '<i class="bi ' + icon + '"></i>';
        row.appendChild(b);
      });
      els.list.appendChild(row);
    });
  }

  function upsertConversation(conv) {
    const i = state.conversations.findIndex((c) => c.id === conv.id);
    if (i >= 0) state.conversations.splice(i, 1);
    state.conversations.unshift(conv);
  }

  // ---------- header / language ----------
  function buildLanguageSelect() {
    els.lang.textContent = '';
    const auto = document.createElement('option');
    auto.value = 'auto';
    auto.textContent = 'Auto-detect';
    els.lang.appendChild(auto);
    initial.languages.forEach((l) => {
      const o = document.createElement('option');
      o.value = l.code;
      o.textContent = l.name === l.native ? l.name : l.name + ' (' + l.native + ')';
      els.lang.appendChild(o);
    });
    els.lang.value = state.setting;
  }

  function updateHeader() {
    const c = state.current;
    els.title.textContent = c ? c.title : 'New chat';
    document.title = (c ? c.title : 'New chat') + ' · MediCare AI';
    els.menu.disabled = !c;
    els.lang.value = state.setting;
    const base = c ? '/history/' + c.id + '/export/?format=' : '#';
    els.exportTxt.href = c ? base + 'txt' : '#';
    els.exportMd.href = c ? base + 'md' : '#';
    els.exportJson.href = c ? base + 'json' : '#';
  }

  function suggestionLang() {
    const code = state.setting === 'auto' ? initial.preferred_language : state.setting;
    return initial.suggestions[code] ? code : 'en';
  }
  function renderSuggestions() {
    els.suggest.textContent = '';
    (initial.suggestions[suggestionLang()] || initial.suggestions.en).slice(0, 4).forEach((q) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'suggest-btn';
      b.setAttribute('dir', 'auto');
      b.textContent = q;
      b.addEventListener('click', () => send(q));
      els.suggest.appendChild(b);
    });
  }

  // ---------- messages ----------
  function actionButton(act, icon, label) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'msg-act' + (act === 'down' ? ' down' : '');
    b.dataset.act = act;
    b.setAttribute('aria-label', label);
    b.title = label;
    b.innerHTML = '<i class="bi ' + icon + '"></i>';
    return b;
  }

  function messageEl(m) {
    const wrap = document.createElement('div');
    wrap.className = 'msg msg-' + m.role + (m.role === 'assistant' && m.is_emergency ? ' is-emergency' : '');
    wrap.dataset.id = m.id;

    const avatar = document.createElement('div');
    avatar.className = 'msg-avatar';
    if (m.role === 'user') avatar.textContent = userInitial;
    else avatar.innerHTML = '<i class="bi bi-heart-pulse-fill"></i>';

    const body = document.createElement('div');
    body.className = 'msg-body';
    const bubble = document.createElement('div');
    bubble.className = 'bubble';
    bubble.setAttribute('dir', 'auto');
    if (m.role === 'assistant') bubble.innerHTML = renderMarkdown(m.content);
    else bubble.textContent = m.content;
    body.appendChild(bubble);

    const meta = document.createElement('div');
    meta.className = 'msg-meta';
    const time = document.createElement('span');
    time.textContent = fmtTime(m.created_at);
    meta.appendChild(time);
    if (m.role === 'assistant') {
      if (m.language && langName[m.language]) {
        const badge = document.createElement('span');
        badge.className = 'badge rounded-pill';
        badge.textContent = langName[m.language];
        meta.appendChild(badge);
      }
      const spacer = document.createElement('span');
      spacer.style.width = '.4rem';
      meta.appendChild(spacer);
      meta.appendChild(actionButton('copy', 'bi-clipboard', 'Copy response'));
      const up = actionButton('up', m.feedback === 1 ? 'bi-hand-thumbs-up-fill' : 'bi-hand-thumbs-up', 'Helpful');
      const down = actionButton('down', m.feedback === -1 ? 'bi-hand-thumbs-down-fill' : 'bi-hand-thumbs-down', 'Not helpful');
      if (m.feedback === 1) up.classList.add('active');
      if (m.feedback === -1) down.classList.add('active');
      meta.append(up, down);
    }
    body.appendChild(meta);
    wrap.append(avatar, body);
    return wrap;
  }

  function renderThread() {
    thread.textContent = '';
    state.messages.forEach((m) => thread.appendChild(messageEl(m)));
    els.welcome.hidden = state.messages.length > 0;
    scrollDown(false);
  }

  function typingEl() {
    const wrap = document.createElement('div');
    wrap.className = 'msg msg-assistant';
    wrap.id = 'typing';
    wrap.innerHTML = '<div class="msg-avatar"><i class="bi bi-heart-pulse-fill"></i></div>' +
      '<div class="msg-body"><div class="bubble" aria-label="MediCare AI is typing"><span class="typing"><span></span><span></span><span></span></span></div></div>';
    return wrap;
  }

  // ---------- conversation navigation ----------
  function resetToNewChat(push) {
    state.current = null;
    state.messages = [];
    state.setting = 'auto';
    if (push) history.pushState({}, '', '/chat/');
    renderThread(); updateHeader(); renderSidebar(); renderSuggestions();
    els.input.focus();
  }

  async function openConversation(id, push) {
    try {
      const data = await MC.api(API + '/conversations/' + id + '/');
      state.current = data.conversation;
      state.messages = data.messages;
      state.setting = data.conversation.language;
      if (push) history.pushState({ id: id }, '', data.conversation.url);
      renderThread(); updateHeader(); renderSidebar(); renderSuggestions();
    } catch (err) {
      MC.toast(err.message, 'danger');
    }
  }

  function closeSidebarOnMobile() {
    const el = $('sidebar');
    const inst = window.bootstrap && bootstrap.Offcanvas.getInstance(el);
    if (inst) inst.hide();
  }

  // ---------- sending ----------
  async function send(text) {
    if (state.sending) return;
    text = (text || '').trim();
    if (!text) return;
    hideError();
    setBusy(true);
    els.welcome.hidden = true;

    const temp = { id: 'tmp', role: 'user', content: text, created_at: new Date().toISOString(), language: '', is_emergency: false, feedback: 0 };
    const tempNode = messageEl(temp);
    thread.appendChild(tempNode);
    const typing = typingEl();
    thread.appendChild(typing);
    els.input.value = '';
    autosize(); updateCounter(); scrollDown(true);

    try {
      const data = await MC.api(API + '/chat/', {
        method: 'POST',
        body: { message: text, conversation_id: state.current ? state.current.id : null, language: state.setting },
      });
      typing.remove();
      tempNode.remove();
      state.messages.push(data.user_message, data.assistant_message);
      thread.appendChild(messageEl(data.user_message));
      thread.appendChild(messageEl(data.assistant_message));
      state.current = data.conversation;
      upsertConversation(data.conversation);
      if (data.created_conversation) history.replaceState({ id: data.conversation.id }, '', data.conversation.url);
      updateHeader(); renderSidebar(); scrollDown(true);
      if (data.ai_unavailable) MC.toast('The AI service is unavailable, so only emergency guidance was shown.', 'warning');
    } catch (err) {
      typing.remove();
      tempNode.remove();
      els.input.value = text; // let the user retry without retyping
      autosize(); updateCounter();
      els.welcome.hidden = state.messages.length > 0;
      showError(err.message || 'Could not send your message.');
    } finally {
      setBusy(false);
      els.input.focus();
    }
  }

  // ---------- rename / delete ----------
  const renameModalEl = $('renameModal'), deleteModalEl = $('deleteModal'), feedbackModalEl = $('feedbackModal');
  const renameModal = new bootstrap.Modal(renameModalEl);
  const deleteModal = new bootstrap.Modal(deleteModalEl);
  const feedbackModal = new bootstrap.Modal(feedbackModalEl);
  let targetId = null;

  function findConv(id) { return state.conversations.find((c) => c.id === id) || (state.current && state.current.id === id ? state.current : null); }

  function askRename(id) {
    const c = findConv(id);
    if (!c) return;
    targetId = id;
    $('renameInput').value = c.title;
    renameModal.show();
  }
  renameModalEl.addEventListener('shown.bs.modal', () => { $('renameInput').focus(); $('renameInput').select(); });
  $('renameForm').addEventListener('submit', async (e) => {
    e.preventDefault();
    const title = $('renameInput').value.trim();
    if (!title || !targetId) return;
    try {
      const data = await MC.api(API + '/conversations/' + targetId + '/', { method: 'PATCH', body: { title: title } });
      const i = state.conversations.findIndex((c) => c.id === targetId);
      if (i >= 0) state.conversations[i] = data.conversation;
      if (state.current && state.current.id === targetId) state.current = data.conversation;
      renameModal.hide(); updateHeader(); renderSidebar();
      MC.toast('Conversation renamed', 'success');
    } catch (err) { MC.toast(err.message, 'danger'); }
  });

  function askDelete(id) {
    const c = findConv(id);
    if (!c) return;
    targetId = id;
    $('deleteTitle').textContent = c.title;
    deleteModal.show();
  }
  $('deleteConfirm').addEventListener('click', async () => {
    if (!targetId) return;
    try {
      await MC.api(API + '/conversations/' + targetId + '/', { method: 'DELETE' });
      state.conversations = state.conversations.filter((c) => c.id !== targetId);
      const wasCurrent = state.current && state.current.id === targetId;
      deleteModal.hide();
      if (wasCurrent) resetToNewChat(true); else renderSidebar();
      MC.toast('Conversation deleted', 'success');
    } catch (err) { MC.toast(err.message, 'danger'); }
  });

  // ---------- feedback ----------
  let feedbackMessageId = null;
  async function sendFeedback(id, rating, comment) {
    try {
      await MC.api(API + '/messages/' + id + '/feedback/', { method: 'POST', body: { rating: rating, comment: comment || '' } });
      const m = state.messages.find((x) => String(x.id) === String(id));
      if (m) m.feedback = rating;
      const node = thread.querySelector('.msg[data-id="' + id + '"]');
      if (node && m) node.replaceWith(messageEl(m));
      if (rating !== 0) MC.toast('Thanks for your feedback', 'success');
    } catch (err) { MC.toast(err.message, 'danger'); }
  }
  $('feedbackForm').addEventListener('submit', (e) => {
    e.preventDefault();
    const id = feedbackMessageId;
    const comment = $('feedbackComment').value.trim();
    feedbackModal.hide();
    $('feedbackComment').value = '';
    if (id) sendFeedback(id, -1, comment);
  });

  // ---------- events ----------
  thread.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-act]');
    if (!btn) return;
    const node = btn.closest('.msg');
    const id = node.dataset.id;
    const m = state.messages.find((x) => String(x.id) === String(id));
    if (!m) return;
    if (btn.dataset.act === 'copy') {
      MC.toast((await MC.copyText(m.content)) ? 'Response copied' : 'Could not copy', 'dark');
    } else if (btn.dataset.act === 'up') {
      sendFeedback(id, m.feedback === 1 ? 0 : 1);
    } else if (btn.dataset.act === 'down') {
      if (m.feedback === -1) { sendFeedback(id, 0); return; }
      feedbackMessageId = id;
      feedbackModal.show();
    }
  });

  els.list.addEventListener('click', (e) => {
    const act = e.target.closest('button[data-act]');
    if (act) { act.dataset.act === 'rename' ? askRename(act.dataset.id) : askDelete(act.dataset.id); return; }
    const link = e.target.closest('a.conv-link');
    if (link && !e.metaKey && !e.ctrlKey && !e.shiftKey) {
      e.preventDefault();
      closeSidebarOnMobile();
      if (!state.current || state.current.id !== link.dataset.id) openConversation(link.dataset.id, true);
    }
  });

  els.search.addEventListener('input', () => { state.filter = els.search.value.trim(); renderSidebar(); });
  els.newChat.addEventListener('click', () => { closeSidebarOnMobile(); resetToNewChat(true); });
  els.rename.addEventListener('click', () => state.current && askRename(state.current.id));
  els.del.addEventListener('click', () => state.current && askDelete(state.current.id));

  els.lang.addEventListener('change', async () => {
    state.setting = els.lang.value;
    renderSuggestions();
    if (state.current) {
      try {
        const data = await MC.api(API + '/conversations/' + state.current.id + '/', { method: 'PATCH', body: { language: state.setting } });
        state.current = data.conversation;
        const i = state.conversations.findIndex((c) => c.id === data.conversation.id);
        if (i >= 0) state.conversations[i] = data.conversation;
      } catch (err) { MC.toast(err.message, 'danger'); }
    }
  });

  els.form.addEventListener('submit', (e) => { e.preventDefault(); send(els.input.value); });
  els.input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(els.input.value); }
  });
  els.input.addEventListener('input', () => { autosize(); updateCounter(); });

  window.addEventListener('popstate', () => {
    const match = window.location.pathname.match(/^\/chat\/([0-9a-f-]{36})\/?$/i);
    if (match) openConversation(match[1], false); else resetToNewChat(false);
  });

  // ---------- init ----------
  buildLanguageSelect();
  renderSidebar();
  renderThread();
  updateHeader();
  renderSuggestions();

  const params = new URLSearchParams(window.location.search);
  const prefill = params.get('q');
  if (prefill && !state.current) {
    history.replaceState({}, '', '/chat/');
    send(prefill.slice(0, initial.max_length));
  } else {
    els.input.focus();
  }
})();
