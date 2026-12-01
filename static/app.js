/* Job Search CRM - page behaviour
   1. Helpers               5. Quick Log + Undo         9. To-Dos board
   2. Inline editing        6. Interactions table      10. Pending rules
   3. Log-an-interaction    7. Table search & filters  11. Sidebar & backup
   4. Add forms             8. Pipeline board
*/

/* 1. Helpers ------------------------------------------------------------ */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const todayISO = () => new Date().toISOString().slice(0, 10);

function toast(msg) {
  const t = $('#toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.remove('show'), 1800);
}

async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  let j = {};
  try { j = await r.json(); } catch (e) { /* not JSON: fall through to the error below */ }
  if (!r.ok || !j.ok) throw new Error(j.error || 'Something went wrong. Is the CRM still running?');
  return j;
}

function esc(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }
function grow(el) { el.style.height = 'auto'; el.style.height = el.scrollHeight + 'px'; }

/* 2. Inline editing: any .ed field saves itself when changed -------------- */
$$('textarea.ed').forEach(grow);
document.addEventListener('input', e => { if (e.target.matches('textarea.ed')) grow(e.target); });

document.addEventListener('change', async e => {
  const el = e.target;
  if (!el.matches('.ed')) return;
  const value = el.type === 'checkbox' ? (el.checked ? 1 : 0) : el.value;
  try {
    await post(`/api/${el.dataset.t}/${el.dataset.id}`, { field: el.dataset.f, value });
    el.classList.add('saved');
    setTimeout(() => el.classList.remove('saved'), 900);
    // keep colour-coded fields in sync with their new value
    if (el.classList.contains('status-select')) el.dataset.status = value;
    if (el.classList.contains('resp-select')) el.dataset.response = value;
    if (el.classList.contains('dir-select')) el.dataset.dir = value;
    if (el.type === 'date') el.classList.toggle('overdue', !!value && value < todayISO());
    if ('reload' in el.dataset) location.reload();
    toast('Saved');
  } catch (err) { toast('⚠ ' + err.message); }
});

// Enter saves and leaves a one-line field (and a to-do title)
document.addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  if (e.target.matches('input.ed')) e.target.blur();
  if (e.target.matches('textarea.todo-title')) { e.preventDefault(); e.target.blur(); }
});

/* 3. "+ Log" buttons open the Log-an-interaction dialog ------------------ */
document.addEventListener('click', e => {
  const b = e.target.closest('[data-log]');
  if (!b) return;
  const dialog = $('#log-dialog'), f = $('form', dialog);
  f.reset();
  f.company_id.value = b.dataset.company || '';
  f.person_id.value = b.dataset.person || '';
  f.date.value = todayISO();
  $('#log-who').textContent = b.dataset.log;
  dialog.showModal();
  f.summary.focus();
});
$('#log-form').addEventListener('submit', async e => {
  e.preventDefault();
  try { await post('/api/new/interactions', Object.fromEntries(new FormData(e.target))); location.reload(); }
  catch (err) { toast('⚠ ' + err.message); }
});
$('#log-cancel').addEventListener('click', () => $('#log-dialog').close());

/* 4. "+ Add" forms (data-create="companies" / "people" / "todos") --------- */
$$('form[data-create]').forEach(f => f.addEventListener('submit', async e => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(f));
  if (f.dataset.cat) data.category = f.dataset.cat;
  try { await post('/api/new/' + f.dataset.create, data); location.reload(); }
  catch (err) { toast('⚠ ' + err.message); }
}));

/* 5. Quick Log + Undo ---------------------------------------------------- */
const quickForm = $('#quick-form');
if (quickForm) {
  const box = $('#quick-result'), btn = $('#quick-go');
  quickForm.text.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) quickForm.requestSubmit(); });
  quickForm.addEventListener('submit', async e => {
    e.preventDefault();
    btn.disabled = true;
    box.innerHTML = '<div class="quick-res"><span class="spinner"></span>Claude is reading your note… (about 10–20 seconds)</div>';
    try {
      const j = await post('/api/quick', { text: quickForm.text.value });
      const items = j.changes.length ? j.changes.map(c => `<li>${esc(c)}</li>`).join('') : '<li class="muted">Nothing to change.</li>';
      box.innerHTML = `<div class="quick-res"><h4><span>✓ ${esc(j.summary || 'Logged')}</span>
        <button class="btn ghost small" data-undo="${j.id}">Undo</button></h4><ul class="qu-changes">${items}</ul></div>`;
      quickForm.reset();
    } catch (err) {
      box.innerHTML = `<div class="quick-res err">⚠ ${esc(err.message)}</div>`;
    } finally { btn.disabled = false; }
  });
}
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-undo]');
  if (!b) return;
  b.disabled = true;
  try {
    const j = await post(`/api/quick/${b.dataset.undo}/undo`, {});
    const lines = j.undone.concat(j.skipped).map(c => `<li>${esc(c)}</li>`).join('') || '<li>Nothing to undo.</li>';
    b.closest('.quick-res, .qu-item')?.insertAdjacentHTML('beforeend', `<ul class="qu-changes ok">${lines}</ul>`);
    b.replaceWith(Object.assign(document.createElement('span'), { className: 'pill', textContent: 'Undone' }));
    toast('Undone');
  } catch (err) { toast('⚠ ' + err.message); b.disabled = false; }
});

/* 6. Interactions table: delete (hide) / restore / show deleted ---------- */
document.addEventListener('click', async e => {
  const b = e.target.closest('.ix-del, .ix-restore');
  if (!b) return;
  const del = b.matches('.ix-del');
  if (del && !confirm('Delete this entry? It will be hidden everywhere (you can bring it back with "Show deleted").')) return;
  try {
    await post(`/api/interactions/${b.dataset.iid}`, { field: 'deleted', value: del ? 1 : 0 });
    b.closest('tr').classList.toggle('deleted', del);
    toast(del ? 'Entry deleted' : 'Entry restored');
  } catch (err) { toast('⚠ ' + err.message); }
});
$('#show-deleted')?.addEventListener('change', e => e.target.closest('.ix-card').classList.toggle('show-deleted', e.target.checked));

/* 7. Table search & filters (Companies, Network, Pending, Activity) ------ */
const search = $('#search');
const filters = { status: '', response: '*' };
function applyFilters() {
  const term = (search?.value || '').toLowerCase();
  let shown = 0;
  $$('tbody tr[data-row]').forEach(tr => {
    const text = (tr.textContent + ' ' + $$('input,textarea,select', tr).map(i => i.value).join(' ')).toLowerCase();
    const st = $('.status-select', tr), rs = $('.resp-select', tr);
    const ok = (!term || text.includes(term))
      && (!filters.status || (st && st.value === filters.status))
      && (filters.response === '*' || (rs && rs.value === filters.response));
    tr.style.display = ok ? '' : 'none';
    if (ok) shown++;
  });
  if ($('#count')) $('#count').textContent = shown;
}
search?.addEventListener('input', applyFilters);
$$('.filter[data-status]').forEach(b => b.addEventListener('click', () => {
  $$('.filter[data-status]').forEach(x => x.classList.toggle('on', x === b));
  filters.status = b.dataset.status; applyFilters();
}));
$$('.filter[data-response]').forEach(b => b.addEventListener('click', () => {
  $$('.filter[data-response]').forEach(x => x.classList.toggle('on', x === b));
  filters.response = b.dataset.response; applyFilters();
}));
// open pre-filtered, e.g. /companies?status=To+Research (the "To Research" tab)
const wantStatus = new URLSearchParams(location.search).get('status');
if (wantStatus) $(`.filter[data-status="${CSS.escape(wantStatus)}"]`)?.click();

/* 8. Pipeline board: drag to change stage, hide/show columns, search ----- */
const board = $('#board');
if (board) {
  const count = (col, delta) => { const c = $('.col-count', col); c.textContent = parseInt(c.textContent, 10) + delta; };
  let dragged = null;
  board.addEventListener('dragstart', e => {
    dragged = e.target.closest('.chip');
    if (!dragged) return;
    dragged.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', dragged.dataset.id);
  });
  board.addEventListener('dragend', () => {
    dragged?.classList.remove('dragging');
    dragged = null;
    $$('.drop-target', board).forEach(c => c.classList.remove('drop-target'));
  });
  $$('.col', board).forEach(col => {
    col.addEventListener('dragover', e => { if (dragged) { e.preventDefault(); col.classList.add('drop-target'); } });
    col.addEventListener('dragleave', e => { if (!col.contains(e.relatedTarget)) col.classList.remove('drop-target'); });
    col.addEventListener('drop', async e => {
      e.preventDefault();
      col.classList.remove('drop-target');
      const chip = dragged, from = chip?.closest('.col');
      if (!chip || from === col) return;
      $('.col-cards', col).prepend(chip); count(from, -1); count(col, +1);      // move it straight away
      try {
        await post(`/api/companies/${chip.dataset.id}`, { field: 'status', value: col.dataset.status });
        toast(`${chip.dataset.name} → ${col.dataset.status}`);
      } catch (err) {                                                          // put it back if the save failed
        $('.col-cards', from).prepend(chip); count(from, +1); count(col, -1);
        toast('⚠ Not saved: ' + err.message);
      }
    });
  });

  // Hide / Show per column, remembered on this browser (Closed starts hidden)
  const KEY = 'crm-board-hidden';
  let hidden;
  try { hidden = JSON.parse(localStorage.getItem(KEY)); } catch (e) { hidden = null; }
  if (!Array.isArray(hidden)) hidden = ['Closed'];
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(hidden)); } catch (e) { /* private window */ } };
  const paint = () => $$('.col', board).forEach(col => {
    const off = hidden.includes(col.dataset.status);
    col.classList.toggle('collapsed', off);
    $('.col-toggle', col).textContent = off ? 'Show' : 'Hide';
  });
  paint();
  $$('.col-toggle', board).forEach(b => b.addEventListener('click', () => {
    const st = b.closest('.col').dataset.status;
    hidden = hidden.includes(st) ? hidden.filter(x => x !== st) : hidden.concat(st);
    save(); paint();
  }));
  $$('[data-cols]').forEach(b => b.addEventListener('click', () => {
    hidden = b.dataset.cols === 'hide' ? $$('.col', board).map(c => c.dataset.status) : [];
    save(); paint();
  }));
  // search: hidden columns "peek" open while they contain a match
  $('#board-search')?.addEventListener('input', e => {
    const t = e.target.value.toLowerCase();
    $$('.chip', board).forEach(c => { c.style.display = !t || c.textContent.toLowerCase().includes(t) ? '' : 'none'; });
    $$('.col', board).forEach(col => col.classList.toggle('peek', !!t && $$('.chip', col).some(c => c.style.display !== 'none')));
  });
}

/* 9. To-Dos board: tabs, tick done, remove, drag between columns --------- */
const todoBoard = $('.todo-board');
if (todoBoard) {
  $$('.tab').forEach(b => b.addEventListener('click', () => {
    $$('.tab').forEach(x => x.classList.toggle('on', x === b));
    $('#tab-active').hidden = b.dataset.tab !== 'active';
    $('#tab-done').hidden = b.dataset.tab !== 'done';
  }));
  const recount = () => {
    let total = 0;
    $$('.todo-col', todoBoard).forEach(col => {
      const n = $$('.todo-item', col).length;
      total += n;
      $('.todo-count', col).textContent = n;
      $('.todo-empty', col).hidden = n > 0;
    });
    $('#active-count').textContent = total;
    $('#active-badge').textContent = total;
  };
  todoBoard.addEventListener('click', async e => {
    const btn = e.target.closest('.todo-check, .todo-x');
    if (!btn) return;
    const item = btn.closest('.todo-item'), done = btn.matches('.todo-check');
    try {
      await post(`/api/todos/${item.dataset.id}`, done ? { field: 'done', value: 1 } : { field: 'archived', value: 1 });
      item.remove(); recount();
      toast(done ? 'Done ✓ (see the Done tab)' : 'Removed (still kept in the history)');
    } catch (err) { toast('⚠ ' + err.message); }
  });
  let dragItem = null;
  todoBoard.addEventListener('dragstart', e => {
    dragItem = e.target.closest('.todo-item');
    if (!dragItem) return;
    dragItem.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', dragItem.dataset.id);
  });
  todoBoard.addEventListener('dragend', () => {
    dragItem?.classList.remove('dragging');
    dragItem = null;
    $$('.drop-target', todoBoard).forEach(c => c.classList.remove('drop-target'));
  });
  $$('.todo-col', todoBoard).forEach(col => {
    col.addEventListener('dragover', e => { if (dragItem) { e.preventDefault(); col.classList.add('drop-target'); } });
    col.addEventListener('dragleave', e => { if (!col.contains(e.relatedTarget)) col.classList.remove('drop-target'); });
    col.addEventListener('drop', async e => {
      e.preventDefault();
      col.classList.remove('drop-target');
      const it = dragItem, from = it?.closest('.todo-col');
      if (!it || from === col) return;
      $('.todo-items', col).insertBefore(it, $('.todo-empty', col)); recount();
      try {
        await post(`/api/todos/${it.dataset.id}`, { field: 'category', value: col.dataset.cat });
        toast('Moved to ' + col.dataset.cat);
      } catch (err) {
        $('.todo-items', from).insertBefore(it, $('.todo-empty', from)); recount();
        toast('⚠ ' + err.message);
      }
    });
  });
}
// reopen a finished to-do from the Done tab
document.addEventListener('click', async e => {
  const b = e.target.closest('.todo-check[data-reopen]');
  if (!b) return;
  try { await post(`/api/todos/${b.dataset.id}`, { field: 'done', value: 0 }); location.reload(); }
  catch (err) { toast('⚠ ' + err.message); }
});

/* 10. Pending page: follow-up / auto-close rules ------------------------- */
$('#rules-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  try { await post('/api/settings', Object.fromEntries(new FormData(e.target))); toast('Rules saved'); location.reload(); }
  catch (err) { toast('⚠ ' + err.message); }
});

/* 11. Sidebar collapse & backup ----------------------------------------- */
$('#side-collapse')?.addEventListener('click', () => {
  const on = document.body.classList.toggle('side-collapsed');
  try { localStorage.setItem('crm-side-collapsed', on ? '1' : '0'); } catch (e) { /* private window */ }
});
$('#backup-btn')?.addEventListener('click', async () => {
  try { const j = await post('/api/backup', {}); toast('Backed up → backups/' + j.file); }
  catch (err) { toast('⚠ ' + err.message); }
});
