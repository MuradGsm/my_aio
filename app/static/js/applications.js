// Отклики на вакансии: форма отклика и кабинет (подключается после account.js)
(() => {
const { $, esc, t, views, ACT } = App;
const S = App.state, cv = S.cv;
const STATUS = { new: 'Новый', viewed: 'Просмотрен', invited: 'Приглашение', rejected: 'Отказ' };
const json = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
async function send(url, options) {
  const res = await App.api(url, options);
  if (!res.ok) throw new Error(await App.errText(res, t('Не удалось сохранить.')));
  return res.status === 204 ? null : res.json();
}
const redraw = (d) => { if (cv.data === d) App.renderCv(false); };

// ---------- форма отклика ----------
ACT.apply = async () => {
  if (!S.token) { App.needLogin(); return; }
  const d = { vacancy: cv.data.item, resumes: null };
  App.go('apply', d);
  try {
    const rows = await send('/listings/my');
    d.resumes = rows.filter((l) => l.category === 'jobs' && l.attrs.offer_type === 'Резюме' && l.status === 'active' && !l.expired);
  } catch (e) { d.error = App.netErr(e); }
  redraw(d);
};
ACT.applysend = async (el) => {
  const d = cv.data;
  el.disabled = true;
  try {
    await send('/applications', json('POST', { vacancy_id: d.vacancy.id, resume_id: Number($('#aresume').value), message: $('#amsg').value }));
    d.sent = true;
  } catch (e) { App.toast(App.netErr(e)); el.disabled = false; return; }
  redraw(d);
};
views.apply = {
  title: () => t('Отклик'),
  html(d) {
    const head = `<div class="sec-h">${esc(d.vacancy.title)}</div>`;
    if (d.error) return `<div class="d">${head}<div class="err-note">${esc(d.error)}</div></div>`;
    if (d.sent) return `<div class="d">${head}<p class="empty-note">${esc(t('Отклик отправлен. Статус виден в разделе «Отклики».'))}</p></div>`;
    if (!d.resumes) return `<p class="loading">${esc(t('Загружаю…'))}</p>`;
    if (!d.resumes.length) return `<div class="d">${head}<p class="empty-note">${esc(t('У вас нет активного резюме. Опишите его в чате и разместите, потом вернитесь к вакансии.'))}</p></div>`;
    return `<div class="d">${head}<label class="fld wide"><span>${esc(t('Резюме'))}</span><select id="aresume">${d.resumes.map((r) => `<option value="${r.id}">${esc(r.title)}</option>`).join('')}</select></label>
      <label class="fld wide"><span>${esc(t('Сопроводительное письмо'))}</span><textarea id="amsg" rows="5" maxlength="1000"></textarea></label>
      <p class="note">${esc(t('Работодатель увидит ваше резюме, имя и телефон.'))}</p><button class="btn primary" data-a="applysend">${esc(t('Отправить отклик'))}</button></div>`;
  },
};

// ---------- кабинет ----------
async function loadApps(d) {
  d.items = null; d.error = '';
  redraw(d);
  const tab = d.tab;
  try {
    const rows = await send(tab === 'subs' ? '/subscriptions' : `/applications/${tab}`);
    if (tab === d.tab) d.items = rows;
  } catch (e) { d.error = App.netErr(e); d.items = []; }
  redraw(d);
}
ACT.apps = () => { const d = { tab: 'incoming' }; App.go('apps', d, true); loadApps(d); if (App.isMobile()) App.setSidebar(false); };
ACT.atab = (el) => { cv.data.tab = el.dataset.v; loadApps(cv.data); };
ACT.astatus = async (el) => {
  const d = cv.data, a = d.items.find((x) => x.id === +el.dataset.id);
  try { Object.assign(a, await send(`/applications/${a.id}`, json('PATCH', { status: el.dataset.s }))); } catch (e) { App.toast(App.netErr(e)); }
  redraw(d);
};
ACT.awithdraw = async (el) => {
  const d = cv.data;
  try { await send(`/applications/${el.dataset.id}`, { method: 'DELETE' }); d.items = d.items.filter((x) => x.id !== +el.dataset.id); } catch (e) { App.toast(App.netErr(e)); }
  redraw(d);
};
function resumeHTML(r) {
  if (!r) return `<small>${esc(t('Резюме недоступно'))}</small>`;
  const f = (k) => App.fieldOf('jobs', k);
  const facts = [r.title, App.cityT(r.city), r.price != null ? t('от {p}', { p: `${App.money(r.price)} ${r.currency}` }) : '',
    r.attrs.experience ? App.valT(f('experience'), r.attrs.experience) : '',
    r.attrs.education ? App.valT(f('education'), r.attrs.education) : '',
    (r.attrs.languages || []).map((v) => App.valT(f('languages'), v)).join(', '),
    r.attrs.age ? String(r.attrs.age) : '', r.attrs.skills || ''].filter(Boolean);
  return `<small>${esc(facts.join(' · '))}</small>${r.description ? `<p class="desc">${esc(r.description)}</p>` : ''}`;
}
function row(a, incoming) {
  const b = (act, label, extra = '') => `<button class="btn sm" data-a="${act}" data-id="${a.id}" ${extra}>${esc(t(label))}</button>`;
  const phone = incoming && a.phone ? `<a class="btn sm" href="tel:${esc(a.phone.replace(/[^\d+]/g, ''))}">${esc(a.phone)}</a>` : '';
  const btns = incoming
    ? [a.status === 'new' ? b('astatus', 'Отметить просмотренным', 'data-s="viewed"') : '', a.status !== 'invited' ? b('astatus', 'Пригласить', 'data-s="invited"') : '', a.status !== 'rejected' ? b('astatus', 'Отказать', 'data-s="rejected"') : '', phone].join('')
    : b('awithdraw', 'Отозвать отклик');
  return `<div class="mrow"><div><b>${esc(a.vacancy.title)}</b>${incoming ? `<div>${esc(a.name || t('Без имени'))}</div>${resumeHTML(a.resume)}` : ''}${a.message ? `<p class="desc">${esc(a.message)}</p>` : ''}
    <div class="tags"><span class="tag ${a.status === 'invited' ? 'ok' : ''}">${esc(t(STATUS[a.status]))}</span>${a.vacancy.open ? '' : `<span class="tag">${esc(t('Вакансия закрыта'))}</span>`}</div></div>
    <div class="btns"><button class="btn sm" data-a="open" data-id="${a.vacancy.id}">${esc(t('Вакансия'))}</button>${btns}</div></div>`;
}
function subRow(s) {
  const p = s.params, f = (k) => App.fieldOf('jobs', k);
  const parts = [p.q, p.city && App.cityT(p.city), p.job_category && App.valT(f('job_category'), p.job_category), p.price_min && t('от {p}', { p: `${p.price_min} AZN` }),
    p.experience && App.valT(f('experience'), p.experience), p.metro && App.placeT('metro', p.metro), p.company].filter(Boolean);
  const more = Object.keys(p).filter((k) => !['q', 'city', 'job_category', 'price_min', 'experience', 'metro', 'company', 'offer_type'].includes(k)).length;
  if (more) parts.push(t('ещё условий: {n}', { n: more }));
  return `<div class="mrow"><div><b>${esc(parts.join(' · ') || t('Все вакансии'))}</b></div><div class="btns"><button class="btn sm danger" data-a="aunsub" data-id="${s.id}">${esc(t('Отписаться'))}</button></div></div>`;
}
ACT.aunsub = async (el) => {
  const d = cv.data;
  try { await send(`/subscriptions/${el.dataset.id}`, { method: 'DELETE' }); d.items = d.items.filter((x) => x.id !== +el.dataset.id); } catch (e) { App.toast(App.netErr(e)); }
  redraw(d);
};
views.apps = {
  title: () => t('Отклики'),
  html(d) {
    const tabs = [['incoming', 'На мои вакансии'], ['mine', 'Мои отклики'], ['subs', 'Подписки']].map(([v, label]) => `<button class="chip ${d.tab === v ? 'on' : ''}" data-a="atab" data-v="${v}">${esc(t(label))}</button>`).join('');
    let body = `<p class="loading">${esc(t('Загружаю…'))}</p>`;
    if (d.error) body = `<div class="err-note">${esc(d.error)}</div>`;
    else if (d.items) body = d.items.length ? `<div class="mine-list">${d.items.map((a) => (d.tab === 'subs' ? subRow(a) : row(a, d.tab === 'incoming'))).join('')}</div>` : `<p class="empty-note">${esc(t(d.tab === 'subs' ? 'Подписок пока нет.' : 'Откликов пока нет.'))}</p>`;
    return `<div class="chips">${tabs}</div>${body}`;
  },
};
})();
