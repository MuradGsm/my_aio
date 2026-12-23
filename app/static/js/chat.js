/* Чат с агентом: сообщения хранятся данными (S.msgs) и рисуются заново при смене языка. */
(() => {
'use strict';
const { $, $$, esc, ic, t, state: S, ACT } = App;
const MAX_ATT = 6, IMG = ['image/jpeg', 'image/png', 'image/webp'];

/* ---------- карточка оценки цены ---------- */
const fmt = (n) => Math.round(n).toLocaleString('ru-RU').replace(/\u00a0/g, ' ');
const PRICE_VERDICT = { below: 'Ниже рынка', near: 'Около рынка', above: 'Выше рынка' };
function priceHTML(d) {
  // шкала от минимума до максимума; цена пользователя может выходить за края, тогда шкала расширяется
  const lo = Math.min(d.low, d.my_price ?? d.low), hi = Math.max(d.high, d.my_price ?? d.high);
  const pos = (v) => (hi > lo ? Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100)) : 50).toFixed(1);
  const band = `left:${pos(d.p25)}%;width:${(pos(d.p75) - pos(d.p25)).toFixed(1)}%`;
  const mine = d.my_price != null ? `<i class="pc-mine" style="left:${pos(d.my_price)}%" title="${esc(t('Ваша цена'))}"></i>` : '';
  const verdict = d.verdict
    ? `<div class="pc-verdict pc-${esc(d.verdict)}"><b>${esc(t(PRICE_VERDICT[d.verdict]))}</b><span>${d.diff_pct === 0 ? esc(t('как медиана')) : `${d.diff_pct > 0 ? '+' : '−'}${Math.abs(d.diff_pct)}% ${esc(t('к медиане'))}`}</span></div>`
    : '';
  const rough = d.scope === 'exact' ? '' : `<p class="pc-note">${esc(t('Приблизительно: точных совпадений мало.'))}</p>`;
  return `<div class="pc" role="group" aria-label="${esc(t('Оценка цены'))}">
    <div class="pc-head"><span>${esc(t('Рыночная цена'))}</span><b>${fmt(d.median)} ₼</b></div>
    ${verdict}
    <div class="pc-bar" aria-hidden="true"><i class="pc-band" style="${band}"></i><i class="pc-med" style="left:${pos(d.median)}%"></i>${mine}</div>
    <div class="pc-scale"><span>${fmt(lo)}</span><span>${fmt(hi)} ₼</span></div>
    ${d.unit_median != null ? `<p class="pc-sub">${esc(t('За'))} ${esc(t(d.unit))}: ${fmt(d.unit_median)} ₼ (${fmt(d.unit_p25)} – ${fmt(d.unit_p75)})</p>` : ''}
    <p class="pc-sub">${esc(t('Обычно'))} ${fmt(d.p25)} – ${fmt(d.p75)} ₼ · ${esc(t('объявлений'))}: ${d.n}</p>
    ${rough}
  </div>`;
}

/* ---------- рендер ---------- */
function blockHTML(b, mi, bi) {
  if (b.type === 'rows') {
    const shown = b.items.slice(0, 4);
    const more = b.single ? '' : `<button class="row more" data-a="orows" data-m="${mi}" data-b="${bi}"><span>${esc(t('Показать все'))}</span>${ic('chevron')}</button>`;
    return `<div class="rows">${shown.map(App.rowHTML).join('')}${more}</div>`;
  }
  if (b.type === 'suggest') return `<div class="quick">${b.options.map((o, oi) => `<button class="pill" data-a="osuggest" data-m="${mi}" data-b="${bi}" data-o="${oi}">${esc(App.lang() === 'az' ? o.label_az : o.label)} · ${o.n}</button>`).join('')}</div>`;
  if (b.type === 'draft') return App.draftHTML(S.drafts[b.id]);
  if (b.type === 'price') return priceHTML(b.d);
  if (b.type === 'login') return `<div class="btns"><button class="btn primary" data-a="login">${esc(t('Войти'))}</button></div>`;
  if (b.type === 'quick') return `<div class="quick">${b.items.map((q) => `<button class="pill" data-a="${q.a || 'say'}" data-q="${esc(q.q || '')}">${esc(t(q.label))}</button>`).join('')}</div>`;
  return '';
}
function msgHTML(m, i) {
  if (m.role === 'user') {
    const photos = m.att && m.att.length ? `<div class="photos">${m.att.map((u) => `<img src="${esc(u)}" alt="${esc(t('Фото'))}">`).join('')}</div>` : '';
    return `<div class="msg user" id="m${i}">${photos}${m.text ? `<div class="bubble">${esc(m.text)}</div>` : ''}</div>`;
  }
  const typing = m.typing && !m.text ? '<div class="typing" aria-label="…"><i></i><i></i><i></i></div>' : '';
  const status = m.typing && !m.text && m.status ? `<p class="hint">${esc(m.status)}</p>` : '';
  return `<div class="msg ai" id="m${i}"><img class="logo" src="/static/img/logo.svg" alt="" width="28" height="28"><div class="ai-body">${typing}${status}<p ${m.isErr ? 'class="err-note"' : ''}>${esc(m.text)}</p>${(m.blocks || []).map((b, bi) => blockHTML(b, i, bi)).join('')}</div></div>`;
}
const nearBottom = (th) => th.scrollHeight - th.scrollTop - th.clientHeight < 140;
App.renderMsgs = (forceScroll) => {
  const th = $('#thread'), stick = forceScroll || nearBottom(th);
  $('#msgs').innerHTML = S.msgs.map(msgHTML).join('');
  $('#main').classList.toggle('is-empty', !S.msgs.length);
  if (stick) th.scrollTop = th.scrollHeight;
};
// быстрый путь для токенов: меняем только текст последнего ответа
function patchText(m) {
  const i = S.msgs.indexOf(m), p = $(`#m${i} .ai-body > p`);
  if (!p) return App.renderMsgs();
  const th = $('#thread'), stick = nearBottom(th);
  p.textContent = m.text;
  if (stick) th.scrollTop = th.scrollHeight;
}
App.renderSuggest = () => {
  const lang = App.lang() === 'az' ? 1 : 0;
  $('#suggest').innerHTML = App.order().map((s) => `<button class="pill" data-a="say" data-q="${esc(App.CAT_UI[s].ex[lang])}">${ic(App.catIcon(s), 16)}${esc(App.catTitle(s))}</button>`).join('')
    + `<button class="pill" data-a="sell">${ic('plus', 16)}${esc(t('Разместить'))}</button>`;
};
App.order = () => App.ORDER.filter((s) => S.cats[s]);

/* ---------- вложения ---------- */
App.renderAtt = () => {
  const a = $('#att');
  a.hidden = !S.att.length;
  a.innerHTML = S.att.map((x, i) => `<div><img src="${esc(x.url)}" alt="${esc(x.name)}"><button type="button" data-a="rmatt" data-i="${i}" aria-label="${esc(t('Убрать фото'))}">${ic('x', 12)}</button></div>`).join('');
};
App.addFiles = (files) => {
  const ok = [...files].filter((f) => IMG.includes(f.type));
  if (ok.length < files.length) App.toast(t('Подходят только JPG, PNG и WebP.'));
  const room = MAX_ATT - S.att.length;
  if (ok.length > room) App.toast(t('Можно не больше {n} фото за раз.', { n: MAX_ATT }));
  for (const f of ok.slice(0, room)) S.att.push({ file: f, url: URL.createObjectURL(f), name: f.name });
  App.renderAtt();
  App.updateSend();
};
ACT.rmatt = (el) => { const [x] = S.att.splice(+el.dataset.i, 1); URL.revokeObjectURL(x.url); App.renderAtt(); App.updateSend(); };
ACT.attach = () => {
  if (!S.token) { App.needLogin(); return; }
  $('#file').click();
};
App.updateSend = () => { $('#send').disabled = !($('#input').value.trim() || S.att.length) || S.busy; };
App.autosize = () => { const i = $('#input'); i.style.height = 'auto'; i.style.height = Math.min(i.scrollHeight, 160) + 'px'; };

/* ---------- действия агента ---------- */
async function onAction(m, a) {
  if (a.type === 'catalog') {
    const cat = a.category || 'cars', p = new URLSearchParams({ category: cat, limit: '4' });
    for (const [k, v] of Object.entries(a.filters || {})) if (v !== '' && v != null && !(k === 'sort' && v === 'newest')) p.set(k, v);
    try {
      const res = await App.api(`/listings?${p}`);
      const items = res.ok ? await res.json() : [];
      if (items.length) m.blocks.push({ type: 'rows', category: cat, filters: a.filters || {}, items });
      else if (a.suggestions) m.blocks.push({ type: 'suggest', category: cat, options: a.suggestions });
    } catch {}
    if (App.isWide()) App.openResults(cat, a.filters || {});
  } else if (a.type === 'price') {
    m.blocks.push({ type: 'price', d: a });
  } else if (a.type === 'sell_form') {
    const d = App.applySellForm(a);
    if (!m.blocks.some((b) => b.type === 'draft' && b.id === d.id)) m.blocks.push({ type: 'draft', id: d.id });
    if (S.cv.open && S.cv.view === 'sell') App.closeCv();
  } else if (a.type === 'login') {
    S.resume = true;
    if (!m.blocks.some((b) => b.type === 'login')) m.blocks.push({ type: 'login' });
  } else if (a.type === 'favorites') {
    if (S.token) {
      try {
        const res = await App.api('/favorites?limit=4&offset=0');
        const items = res.ok ? await res.json() : [];
        if (items.length) {
          m.blocks.push({ type: 'rows', kind: 'favs', category: 'all', filters: {}, items });
        }
      } catch {}
    }
    if (App.isWide()) ACT.favs();
  }
  App.renderMsgs();
}
ACT.osuggest = (el) => {
  const b = S.msgs[+el.dataset.m].blocks[+el.dataset.b];
  App.openResults(b.category, b.options[+el.dataset.o].filters);
};
ACT.orows = (el) => {
  const b = S.msgs[+el.dataset.m].blocks[+el.dataset.b];
  if (b.kind === 'favs') {
    ACT.favs();
    return;
  }
  App.openResults(b.category, b.filters);
};

/* ---------- отправка ---------- */
App.ask = async (raw) => {
  const text = String(raw || '').trim();
  if ((!text && !S.att.length) || S.busy) return;
  S.busy = true;
  App.updateSend();
  const pending = S.att.slice();
  let photos = [];
  if (pending.length) {
    if (!S.token) { S.busy = false; App.updateSend(); App.needLogin(); return; }
    try { photos = await App.uploadFiles(pending.map((x) => x.file)); }
    catch (e) { App.toast(App.netErr(e)); S.busy = false; App.updateSend(); return; }
  }
  for (const x of pending) URL.revokeObjectURL(x.url);
  S.att = [];
  App.renderAtt();
  const input = $('#input');
  input.value = '';
  App.autosize();
  const msg = text || t('Фото');
  S.msgs.push({ role: 'user', text: text, att: photos });
  const ai = { role: 'ai', text: '', blocks: [], typing: true };
  S.msgs.push(ai);
  App.renderMsgs(true);
  try {
    const res = await App.api('/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg, session_id: S.sid, photos, lang: App.lang() }),
    });
    if (res.status === 403) S.sid = null; // диалог чужой (например, вышли из аккаунта): следующее сообщение начнёт новый
    if (!res.ok) throw new Error(await App.errText(res, t('Сервер не принял сообщение. Повторите попытку.')));
    for await (const { event, data } of App.sse(res)) {
      if (event === 'session') S.sid = data.session_id;
      else if (event === 'status') { ai.status = data.text; if (!ai.text) App.renderMsgs(); }
      else if (event === 'token') {
        const first = !ai.text;
        ai.text += data.text;
        first ? App.renderMsgs() : patchText(ai);
      } else if (event === 'action') await onAction(ai, data);
      else if (event === 'error') throw new Error(data.message);
    }
  } catch (e) {
    const text2 = App.netErr(e);
    if (!ai.text && !ai.blocks.length) { ai.text = text2; ai.isErr = true; }
    else S.msgs.push({ role: 'ai', text: text2, blocks: [], isErr: true });
  } finally {
    ai.typing = false;
    S.busy = false;
    if (!ai.text && !ai.blocks.length) S.msgs.splice(S.msgs.indexOf(ai), 1);
    App.renderMsgs();
    App.updateSend();
    if (S.token) App.loadRecent();
    if (!App.isMobile()) input.focus();
  }
};
ACT.say = (el) => { if (App.isMobile()) App.setSidebar(false); App.ask(el.dataset.q); };
ACT.sell = () => {
  if (App.isMobile()) App.setSidebar(false);
  const i = $('#input');
  i.value = t('Хочу разместить ');
  i.focus();
  App.autosize();
  App.updateSend();
};

/* ---------- новый диалог ---------- */
App.newChat = () => {
  if (S.busy) return;
  Object.assign(S, { msgs: [], sid: null, drafts: {}, draftId: null, resume: false });
  for (const x of S.att) URL.revokeObjectURL(x.url);
  S.att = [];
  App.renderAtt();
  App.closeCv();
  App.renderMsgs(true);
  App.renderRecent();
  App.updateSend();
  if (App.isMobile()) App.setSidebar(false);
  else $('#input').focus();
};
ACT.new = App.newChat;
})();