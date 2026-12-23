/* Кабинет пользователя: мои объявления, сообщения (опрос раз в 15 с, без WebSocket), история диалогов, жалоба. */
(() => {
'use strict';
const { $, $$, esc, ic, t, state: S, ACT, views } = App;
const cv = S.cv;
const ago = (iso) => {
  const d = new Date(iso), now = new Date();
  const time = d.toLocaleTimeString(App.locale(), { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === now.toDateString() ? time : `${d.toLocaleDateString(App.locale(), { day: 'numeric', month: 'short' })}, ${time}`;
};
const confirmAsk = (m) => window.confirm(m);

/* ---------- мои объявления ---------- */
const SOLDABLE = ['cars', 'realty', 'goods'];
const statusName = (l) => ({ active: t(SOLDABLE.includes(l.category) ? 'В продаже' : 'Активно'), sold: SOLDABLE.includes(l.category) ? t('Продано') : t('Неактуально'), hidden: t('Скрыто'), blocked: t('Заблокировано модератором') }[l.status] || l.status);
App.mineRow = (l) => {
  const price = App.priceText(l), cls = l.status === 'active' ? 'ok' : l.status === 'blocked' ? 'warn' : '';
  const b = (a, label, extra = '', s = '') => `<button class="btn sm ${extra}" data-a="${a}" ${s ? `data-s="${s}"` : ''} data-id="${l.id}">${esc(label)}</button>`;
  const btns = l.status === 'blocked' ? '' : l.status === 'active'
    ? b('mstatus', t(SOLDABLE.includes(l.category) ? 'Отметить проданным' : 'Отметить неактуальным'), '', 'sold') + b('mstatus', t('Скрыть'), '', 'hidden')
    : b('mstatus', t(SOLDABLE.includes(l.category) ? 'Вернуть в продажу' : 'Опубликовать снова'), '', 'active');
  const until = l.expires_at ? `<span class="tag ${l.expired ? 'warn' : ''}">${esc(l.expired ? t('Срок истёк') : t('Активно до {d}', { d: new Date(l.expires_at).toLocaleDateString(App.locale()) }))}</span>` : '';
  const renew = l.expires_at && l.status !== 'blocked' ? b('mrenew', t('Продлить на 30 дней'), l.expired ? 'primary' : '') : '';
  return `<div class="mrow"><div class="mrow-main" role="button" tabindex="0" data-a="open" data-id="${l.id}"><b>${esc(l.title)}</b>${price ? `<span class="price">${esc(price)}</span>` : ''}<small>${esc([App.catTitle(l.category), App.cityT(l.city)].filter(Boolean).join(' · '))}</small><div class="tags"><span class="tag ${cls}">${esc(statusName(l))}</span>${until}</div></div>
    <div class="btns">${b('medit', t('Редактировать'))}${renew}${btns}${b('mdel', t('Удалить'), 'danger')}</div></div>`;
};
const mineData = () => (cv.open && cv.view === 'results' && cv.data.kind === 'mine' ? cv.data : null);
ACT.mine = () => { App.openMine(); if (App.isMobile()) App.setSidebar(false); };
ACT.mrenew = async (el) => {
  const d = mineData(), l = d && d.items.find((x) => x.id === +el.dataset.id);
  if (!l) return;
  el.disabled = true;
  try {
    const res = await App.api(`/listings/${l.id}/renew`, { method: 'POST' });
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось сохранить.')));
    Object.assign(l, await res.json());
    App.toast(t('Объявление продлено'));
  } catch (e) { App.toast(App.netErr(e)); }
  if (mineData() === d) App.renderCv(false);
};
ACT.mstatus = async (el) => {
  const d = mineData(), l = d && d.items.find((x) => x.id === +el.dataset.id);
  if (!l) return;
  el.disabled = true;
  try {
    const res = await App.api(`/listings/${l.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: el.dataset.s }) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось сохранить.')));
    Object.assign(l, await res.json());
  } catch (e) { App.toast(App.netErr(e)); }
  if (mineData() === d) App.renderCv(false);
};
ACT.mdel = async (el) => {
  const d = mineData(), l = d && d.items.find((x) => x.id === +el.dataset.id);
  if (!l || !confirmAsk(t('Удалить «{title}»? Отменить это нельзя.', { title: l.title }))) return;
  el.disabled = true;
  try {
    const res = await App.api(`/listings/${l.id}`, { method: 'DELETE' });
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось удалить.')));
    d.items = d.items.filter((x) => x.id !== l.id);
    S.favs.delete(l.id);
    App.syncFavs();
  } catch (e) { App.toast(App.netErr(e)); }
  if (mineData() === d) App.renderCv(false);
};
ACT.medit = (el) => {
  const l = (mineData() || {}).items && mineData().items.find((x) => x.id === +el.dataset.id);
  if (l) App.editDraft(l);
};
ACT.dedit = () => App.editDraft(cv.data.item);

/* ---------- сообщения ---------- */
let pollT = null, threadT = null;
App.setUnread = (n) => {
  S.unread = n;
  const c = $('#msgCount'), dot = $('#msgBadge');
  if (c) c.textContent = n || '';
  if (dot) { dot.hidden = !n; dot.textContent = n > 9 ? '9+' : n; }
};
App.refreshUnread = async () => {
  if (!S.token) return;
  try { App.setUnread((await App.getJSON('/conversations/unread')).count); } catch {}
};
App.startPoll = () => {
  App.stopPoll();
  if (!S.token) return;
  App.refreshUnread();
  pollT = setInterval(() => { if (!document.hidden && S.token) App.refreshUnread(); }, 15000);
};
App.stopPoll = () => { clearInterval(pollT); clearInterval(threadT); pollT = threadT = null; App.setUnread(0); };

const convRow = (c) => {
  const who = c.role === 'buyer' ? t('Продавец: {name}', { name: c.with_name }) : t('Покупатель: {name}', { name: c.with_name });
  const last = c.last ? `${c.last.mine ? t('Вы: ') : ''}${c.last.body}` : '';
  const tile = c.photo && c.photo.startsWith('/media/') ? `<img src="${esc(c.photo)}" alt="">` : ic('message', 20);
  return `<button class="row crow ${c.unread ? 'unread' : ''}" data-a="thread" data-id="${c.id}"><span class="tile">${tile}</span><span class="row-t"><b>${esc(c.listing_title)}</b><small>${esc(who)}${c.listing_status === null ? ` · ${esc(t('Объявление удалено'))}` : ''}</small><small class="last">${esc(last.slice(0, 90))}</small></span><span class="row-p">${c.unread ? `<span class="count on">${c.unread}</span>` : `<small>${esc(ago(c.last_message_at))}</small>`}</span></button>`;
};
views.inbox = {
  title: () => t('Сообщения'),
  html(d) {
    if (d.error) return `<p class="empty-note">${esc(d.error)}</p><div class="more-wrap"><button class="btn" data-a="inbox">${esc(t('Повторить'))}</button></div>`;
    if (!d.items) return `<p class="loading">${esc(t('Загружаю…'))}</p>`;
    return d.items.length ? `<div class="rows">${d.items.map(convRow).join('')}</div>` : `<p class="empty-note">${esc(t('Переписок пока нет. Откройте объявление и нажмите «Написать».'))}</p>`;
  },
  mount(d) { if (!d.items && !d.error) loadInbox(d); },
};
async function loadInbox(d) {
  try { d.items = await App.getJSON('/conversations?limit=100', t('Не удалось загрузить сообщения.')); }
  catch (e) { d.error = App.netErr(e); }
  App.refreshUnread();
  if (cv.data === d) App.renderCv(false);
}
ACT.inbox = () => { App.go('inbox', { items: null, error: '' }, true); if (App.isMobile()) App.setSidebar(false); };
ACT.thread = (el) => App.go('thread', { id: +el.dataset.id, conv: null, msgs: [], error: '' }, !cv.open || cv.view !== 'inbox');

const bubble = (m) => `<div class="tmsg ${m.mine ? 'mine' : ''}"><div class="tb">${esc(m.body)}</div><small>${esc(ago(m.created_at))}${m.mine && m.read ? ' ✓✓' : ''}</small></div>`;
views.thread = {
  title: (d) => (d.conv ? d.conv.listing_title : t('Сообщения')),
  html(d) {
    if (d.error) return `<p class="empty-note">${esc(d.error)}</p>`;
    if (!d.conv) return `<p class="loading">${esc(t('Загружаю…'))}</p>`;
    const c = d.conv, who = c.role === 'buyer' ? t('Продавец: {name}', { name: c.with_name }) : t('Покупатель: {name}', { name: c.with_name });
    const open = c.listing_id && c.listing_status !== null ? `<button class="linkbtn" data-a="open" data-id="${c.listing_id}">${esc(t('Открыть объявление'))}</button>` : `<small class="hint">${esc(t('Объявление удалено'))}</small>`;
    return `<div class="thead"><small>${esc(who)}</small>${open}</div><div class="tmsgs" id="tmsgs">${d.msgs.map(bubble).join('')}</div>`;
  },
  foot(d) {
    if (!d.conv) return '';
    if (!d.conv.can_send) return `<p class="hint grow">${esc(t('В эту переписку писать нельзя.'))}</p>`;
    return `<form class="tform" data-form="tsend"><textarea id="tinput" rows="1" maxlength="2000" placeholder="${esc(t('Сообщение'))}" aria-label="${esc(t('Сообщение'))}"></textarea><button class="send" type="submit" aria-label="${esc(t('Отправить'))}">${ic('up')}</button></form>`;
  },
  mount(d) {
    if (!d.conv && !d.error) loadThread(d);
    else toBottom();
    clearInterval(threadT);
    threadT = setInterval(() => pollThread(d), 8000);
  },
};
const toBottom = () => { const b = $('#cvBody'); if (b && $('#tmsgs')) b.scrollTop = b.scrollHeight; };
function paintThread(d) {
  const box = $('#tmsgs'), body = $('#cvBody');
  if (!box) return;
  const stick = body.scrollHeight - body.scrollTop - body.clientHeight < 120;
  box.innerHTML = d.msgs.map(bubble).join('');
  if (stick) body.scrollTop = body.scrollHeight;
}
async function loadThread(d) {
  try {
    const r = await App.getJSON(`/conversations/${d.id}`, t('Не удалось загрузить сообщения.'));
    d.conv = r.conversation; d.msgs = r.messages;
  } catch (e) { d.error = /404|не найден/i.test(e.message) ? t('Переписка не найдена.') : App.netErr(e); }
  App.refreshUnread();
  // список входящих за спиной устарел (непрочитанные, последнее сообщение): при возврате загрузим заново
  const inbox = cv.stack.find((x) => x.view === 'inbox');
  if (inbox) inbox.data.items = null;
  if (cv.data === d) { App.renderCv(false); toBottom(); }
}
async function pollThread(d) {
  if (!(cv.open && cv.view === 'thread' && cv.data === d)) { clearInterval(threadT); return; }
  if (document.hidden || !d.conv) return;
  try {
    const last = d.msgs.length ? d.msgs[d.msgs.length - 1].id : 0;
    const r = await App.getJSON(`/conversations/${d.id}?after=${last}`);
    const fresh = r.messages.filter((m) => !d.msgs.some((x) => x.id === m.id));
    if (fresh.length) { d.msgs.push(...fresh); paintThread(d); App.refreshUnread(); }
  } catch {}
}
App.pollThreadNow = () => (cv.view === 'thread' ? pollThread(cv.data) : Promise.resolve());
ACT.tsend = async () => {
  const d = cv.data, input = $('#tinput'), body = input.value.trim();
  if (!body || input.disabled) return;
  input.disabled = true;
  try {
    const res = await App.api(`/conversations/${d.id}/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ body }) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    d.msgs.push(await res.json());
    input.value = '';
    paintThread(d);
    toBottom();
  } catch (e) { App.toast(App.netErr(e)); }
  input.disabled = false;
  input.focus();
};

// первое сообщение продавцу
views.compose = {
  title: () => t('Написать продавцу'),
  html: (d) => `<form class="sellform" data-form="msend"><p class="hint">${esc(d.title)}</p><label class="fld"><span>${esc(t('Сообщение'))}</span><textarea id="mtext" maxlength="2000" rows="5">${esc(t('Здравствуйте! Объявление ещё актуально?'))}</textarea></label><p class="form-err" id="merr" role="alert"></p></form>`,
  foot: () => `<button class="btn primary grow" data-a="msend">${esc(t('Отправить'))}</button>`,
};
ACT.write = (el) => {
  if (!S.token) { App.needLogin(); return; }
  const l = cv.data.item;
  if (l && l.owner_id === S.user.id) return;
  App.go('compose', { id: +el.dataset.id, title: l ? l.title : '' });
};
ACT.msend = async () => {
  const d = cv.data, text = $('#mtext').value.trim(), btn = $('[data-a="msend"]'), err = $('#merr');
  if (!text) return;
  btn.disabled = true;
  err.textContent = '';
  try {
    const res = await App.api('/conversations', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ listing_id: d.id, body: text }) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    const { conversation_id } = await res.json();
    App.toast(t('Сообщение отправлено'));
    App.go('thread', { id: conversation_id, conv: null, msgs: [], error: '' }, true);
  } catch (e) { err.textContent = App.netErr(e); btn.disabled = false; }
};

/* ---------- жалоба ---------- */
const rdlg = $('#report'), rform = $('#report-form'), rmsg = $('#report-msg');
let reportId = null;
ACT.report = (el) => {
  if (!S.token) { App.needLogin(); return; }
  reportId = +el.dataset.id;
  rform.reset();
  rmsg.textContent = '';
  rmsg.className = 'msg-line';
  rdlg.showModal();
};
$('#report-close').onclick = () => rdlg.close();
rform.onsubmit = async (e) => {
  e.preventDefault();
  const btn = $('#report-submit');
  btn.disabled = true;
  rmsg.className = 'msg-line';
  rmsg.textContent = '';
  try {
    const res = await App.api(`/listings/${reportId}/report`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ reason: rform.elements.reason.value, comment: rform.elements.comment.value.trim() }) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    rmsg.className = 'msg-line ok';
    rmsg.textContent = t('Жалоба отправлена. Спасибо.');
    setTimeout(() => rdlg.open && rdlg.close(), 1400);
  } catch (e2) { rmsg.textContent = App.netErr(e2); }
  finally { btn.disabled = false; }
};

/* ---------- история диалогов ---------- */
S.recent = [];
App.renderRecent = () => {
  const box = $('#recent');
  box.hidden = !S.token || !S.recent.length;
  box.innerHTML = S.recent.length
    ? `<div class="sb-label">${esc(t('Недавние'))}</div>${S.recent.map((c) => `<div class="nav-item recent ${c.id === S.sid ? 'active' : ''}" role="button" tabindex="0" data-a="openchat" data-id="${c.id}"><span class="grow ell">${esc(c.title || t('Без названия'))}</span><button class="rdel" data-a="delchat" data-id="${c.id}" aria-label="${esc(t('Удалить диалог'))}">${ic('x', 13)}</button></div>`).join('')}`
    : '';
};
App.loadRecent = async () => {
  if (!S.token) { S.recent = []; return App.renderRecent(); }
  try { S.recent = await App.getJSON('/chats?limit=12'); } catch { S.recent = []; }
  App.renderRecent();
};
// собираем сообщения из сохранённых обменов; каталоги подгружаем заново, черновик только показываем
App.restoreChat = async (chat) => {
  const msgs = [], drafts = {}, jobs = [];
  const lastSell = [...chat.turns].reverse().flatMap((x) => [...x.actions].reverse()).find((a) => a.type === 'sell_form');
  let catalogs = chat.turns.flatMap((x) => x.actions).filter((a) => a.type === 'catalog').slice(-5);
  for (const turn of chat.turns) {
    msgs.push({ role: 'user', text: turn.user, att: [] });
    const ai = { role: 'ai', text: turn.reply, blocks: [] };
    for (const a of turn.actions) {
      if (a.type === 'catalog' && catalogs.includes(a)) {
        const block = { type: 'rows', category: a.category || 'cars', filters: a.filters || {}, items: [] };
        ai.blocks.push(block);
        const p = new URLSearchParams({ category: block.category, limit: '4' });
        for (const [k, v] of Object.entries(block.filters)) if (v !== '' && v != null && !(k === 'sort' && v === 'newest')) p.set(k, v);
        jobs.push(App.api(`/listings?${p}`).then((r) => (r.ok ? r.json() : [])).then((items) => { block.items = items; }).catch(() => {}));
        if (a.suggestions) ai.blocks.push({ type: 'suggest', category: block.category, options: a.suggestions });
      } else if (a.type === 'sell_form' && a === lastSell) {
        const d = { id: ++S.nid, category: a.category || 'cars', data: { ...a.data, photos: a.data.photos || [] }, state: 'old', error: '', busy: false, removed: new Set() };
        drafts[d.id] = d;
        ai.blocks.push({ type: 'draft', id: d.id });
      }
    }
    msgs.push(ai);
  }
  await Promise.all(jobs);
  for (const m of msgs) if (m.blocks) m.blocks = m.blocks.filter((b) => b.type !== 'rows' || b.items.length);
  Object.assign(S, { msgs, drafts, draftId: null, sid: chat.id, resume: false });
};
ACT.openchat = async (el) => {
  if (S.busy) return;
  try {
    const chat = await App.getJSON(`/chats/${el.dataset.id}`, t('Не удалось открыть диалог.'));
    App.closeCv();
    await App.restoreChat(chat);
    App.renderMsgs(true);
    App.renderRecent();
    if (App.isMobile()) App.setSidebar(false);
  } catch (e) { App.toast(App.netErr(e)); }
};
ACT.delchat = async (el) => {
  const id = el.dataset.id;
  if (!confirmAsk(t('Удалить этот диалог? Отменить это нельзя.'))) return;
  try {
    const res = await App.api(`/chats/${id}`, { method: 'DELETE' });
    if (!res.ok && res.status !== 404) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    if (id === S.sid) App.newChat();
    App.loadRecent();
  } catch (e) { App.toast(App.netErr(e)); }
};

// поле ответа: Enter отправляет, Shift+Enter переносит строку; высота растёт вместе с текстом
document.addEventListener('keydown', (e) => {
  if (e.target.id === 'tinput' && e.key === 'Enter' && !e.shiftKey && !e.isComposing && !matchMedia('(pointer:coarse)').matches) { e.preventDefault(); ACT.tsend(); }
});
document.addEventListener('input', (e) => { if (e.target.id === 'tinput') { e.target.style.height = 'auto'; e.target.style.height = Math.min(e.target.scrollHeight, 120) + 'px'; } });
})();
