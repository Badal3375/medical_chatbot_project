/* History page: rename and delete conversations. */
(function () {
  'use strict';
  const api = window.MC.api;
  const renameModalEl = document.getElementById('renameModal');
  const deleteModalEl = document.getElementById('deleteModal');
  const renameModal = new bootstrap.Modal(renameModalEl);
  const deleteModal = new bootstrap.Modal(deleteModalEl);
  const input = document.getElementById('renameInput');
  let activeId = null;

  document.addEventListener('click', function (e) {
    const rename = e.target.closest('.js-rename');
    const del = e.target.closest('.js-delete');
    if (rename) {
      activeId = rename.dataset.id;
      input.value = rename.dataset.title;
      renameModal.show();
      renameModalEl.addEventListener('shown.bs.modal', () => { input.focus(); input.select(); }, { once: true });
    } else if (del) {
      activeId = del.dataset.id;
      document.getElementById('deleteTitle').textContent = del.dataset.title;
      deleteModal.show();
    }
  });

  document.getElementById('renameForm').addEventListener('submit', async function (e) {
    e.preventDefault();
    const title = input.value.trim();
    if (!title) return;
    try {
      await api('/api/v1/conversations/' + activeId + '/', { method: 'PATCH', body: { title: title } });
      window.location.reload();
    } catch (err) { window.MC.toast(err.message, 'danger'); }
  });

  document.getElementById('deleteConfirm').addEventListener('click', async function () {
    try {
      await api('/api/v1/conversations/' + activeId + '/', { method: 'DELETE' });
      window.location.reload();
    } catch (err) { window.MC.toast(err.message, 'danger'); }
  });
})();
