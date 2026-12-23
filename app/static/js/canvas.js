/* Панель справа ("канвас"): каталог с фильтрами, страница объявления, избранное. Всё строится по описанию полей из /categories. */
(() => {
'use strict';
const { $, $$, esc, ic, t, state: S, ACT, views } = App;
const PAGE = 24;
const TAB_LABEL = { 'Вакансия': 'Вакансии', 'Резюме': 'Резюме' };
const RESERVED = ['q', 'city', 'price_min', 'price_max', 'sort'];
const cv = S.cv;

/* ---------- движок панели ---------- */
App.go = (view, data = {}, reset = false) => {
  if (reset || !cv.open) cv.stack = [];
  else cv.stack.push({ view: cv.view, data: cv.data, scroll: $('#cvBody').scrollTop });
  cv.view = view;
  cv.data = data;
  cv.open = true;
  App.renderCv(true);
};
App.renderCv = (top, restore) => {
  $('#app').classList.toggle('cv-on', cv.open);
  if (!cv.open) return syncHash();
  const v = views[cv.view], body = $('#cvBody'), foot = $('#cvFoot');
  const keep = top ? 0 : body.scrollTop;
  $('#cvTitle').textContent = v.title(cv.data);
  body.innerHTML = v.html(cv.data);
  const f = v.foot ? v.foot(cv.data) : '';
  foot.hidden = !f;
  foot.innerHTML = f;
  $('#cvBack').hidden = !cv.stack.length;
  body.scrollTop = restore ?? keep;
  if (v.mount) v.mount(cv.data);
  syncHash();
};
App.closeCv = () => { cv.open = false; cv.stack = []; $('#app').classList.remove('cv-on'); syncHash(); };
ACT.cvClose = App.closeCv;
ACT.back = () => {
  const p = cv.stack.pop();
  if (p) { cv.view = p.view; cv.data = p.data; App.renderCv(false, p.scroll); }
};
// адрес и заголовок вкладки соответствуют открытому объявлению
function syncHash() {
  const open = cv.open && cv.view === 'detail';
  const want = open ? `/listing/${cv.data.id}` : '';
  if (want && location.pathname !== want) history.replaceState(null, '', want);
  else if (!want && location.pathname.startsWith('/listing/')) history.replaceState(null, '', '/');
  document.title = open && cv.data.item ? `${cv.data.item.title} | aio.az` : 'aio.az';
}

/* ---------- избранное ---------- */
const favBtn = (l, cls = 'fav') => `<button class="${cls} ${S.favs.has(l.id) ? 'on' : ''}" data-a="fav" data-id="${l.id}" aria-label="${esc(t(S.favs.has(l.id) ? 'Убрать из избранного' : 'В избранное'))}">${ic('heart', cls === 'fav' ? 16 : 18)}</button>`;
App.syncFavs = () => {
  for (const b of $$('.fav, .fav-foot')) {
    const on = S.favs.has(+b.dataset.id);
    b.classList.toggle('on', on);
    b.setAttribute('aria-label', t(on ? 'Убрать из избранного' : 'В избранное'));
  }
  const n = S.favs.size;
  $('#favCount').textContent = n || '';
  const dot = $('#favBadge');
  dot.hidden = !n;
  dot.textContent = n;
  if (cv.open && cv.view === 'results' && cv.data.kind === 'favs' && cv.data.items) {
    cv.data.items = cv.data.items.filter((x) => S.favs.has(x.id));
    App.renderCv(false);
  }
};
App.loadFavs = async () => {
  try { S.favs = new Set(await App.getJSON('/favorites/ids')); } catch {}
  App.syncFavs();
};
ACT.fav = async (el) => {
  if (!S.token) { App.needLogin(); return; }
  const id = +el.dataset.id, was = S.favs.has(id);
  was ? S.favs.delete(id) : S.favs.add(id);
  App.syncFavs();
  try {
    const res = await App.api(`/favorites/${id}`, { method: was ? 'DELETE' : 'PUT' });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    App.toast(t(was ? 'Убрано из избранного' : 'Добавлено в избранное'));
  } catch (e) {
    was ? S.favs.add(id) : S.favs.delete(id);
    App.syncFavs();
    App.toast(App.netErr(e));
  }
};
// нижнее меню на телефоне
ACT.home = () => App.newChat();
ACT.post = () => { App.newChat(); $('#input').focus(); };
ACT.menu = () => App.setSidebar(true);
ACT.favs = () => { App.go('results', newResults('all', {}, 'favs'), true); if (App.isMobile()) App.setSidebar(false); };

/* ---------- карточки ---------- */
const thumbOf = (url) => url.replace(/(\/photos\/[0-9a-f]{32})\.(\w+)$/, '$1.s.$2');
// у старых фото копии может не быть: тогда показываем оригинал
document.addEventListener('error', (e) => { const full = e.target.dataset && e.target.dataset.full; if (full) { delete e.target.dataset.full; e.target.src = full; } }, true);
const media = (l, size) => { const p = App.photoOf(l); return p ? `<img src="${esc(thumbOf(p))}" data-full="${esc(p)}" alt="" loading="lazy">` : ic(App.catIcon(l.category), size); };
const badges = (l) => {
  const list = App.badges(l);
  return list.length ? `<span class="c-tags">${list.map((x) => `<span class="tag">${esc(x)}</span>`).join('')}</span>` : '';
};
const matchedHTML = (l) => (App.matchedText(l) ? `<span class="c-match">✓ ${esc(App.matchedText(l))}</span>` : '');
const card = (l) => {
  const price = App.priceText(l), meta = [App.cityT(l.city), App.metaText(l)].filter(Boolean).join(' · ');
  return `<div class="card" role="button" tabindex="0" data-a="open" data-id="${l.id}"><div class="media">${media(l, 30)}${favBtn(l)}</div><div class="c-body">${price ? `<span class="c-price">${esc(price)}</span>` : ''}<span class="c-title">${esc(l.title)}</span><span class="c-meta">${esc(meta)}</span>${badges(l)}${matchedHTML(l)}</div></div>`;
};
// лента свежих квартир и машин на первом экране
async function loadFeed() {
  try {
    const [a, b] = await Promise.all(['realty', 'cars'].map((c) => App.getJSON(`/listings?category=${c}&limit=8`)));
    const rows = a.flatMap((x, i) => [x, b[i]]).concat(b.slice(a.length)).filter(Boolean);
    $('#feed').innerHTML = rows.map(card).join('');
  } catch {} // без ленты главная остаётся рабочей
}
loadFeed();
const lrow = (l) => {
  const a = l.attrs || {}, f = (k) => App.fieldOf(l.category, k);
  const sub = [a.company || (l.seller && l.seller.name), App.cityT(l.city)].filter(Boolean).join(' · ');
  const tags = l.category === 'jobs' ? [App.valT(f('job_category'), a.job_category), App.valT(f('employment'), a.employment), ...App.badges(l)]
    : l.category === 'orgs' ? [App.valT(f('org_type'), a.org_type), ...(a.items || []).slice(0, 2)] : [App.metaText(l)];
  const price = App.priceText(l);
  return `<div class="lrow" role="button" tabindex="0" data-a="open" data-id="${l.id}"><b>${esc(l.title)}</b>${price ? `<span class="price">${esc(price)}</span>` : ''}<small>${esc(sub)}</small><div class="tags">${tags.filter(Boolean).map((x) => `<span class="tag">${esc(x)}</span>`).join('')}</div></div>`;
};
App.rowHTML = (l) => `<button class="row" data-a="open" data-id="${l.id}"><span class="tile">${media(l, 20)}</span><span class="row-t"><b>${esc(l.title)}</b><small>${esc([App.cityT(l.city), App.matchedText(l), ...App.badges(l).slice(0, 2), App.metaText(l)].filter(Boolean).join(' · '))}</small></span><span class="row-p">${esc(App.priceText(l))}</span></button>`;

/* ---------- каталог ---------- */
function newResults(category, flat = {}, kind = 'catalog') {
  const f = { q: '', city: '', price_min: '', price_max: '', sort: 'newest', attrs: {} };
  for (const [k, v] of Object.entries(flat)) {
    if (k === 'sort') f.sort = v || 'newest';
    else if (RESERVED.includes(k)) f[k] = v == null ? '' : v;
    else f.attrs[k] = v;
  }
  const tab = tabField(category);
  if (tab && !f.attrs[tab.key]) f.attrs[tab.key] = tab.default_search;
  return { kind, category, f, items: null, loading: false, done: false, error: '', panel: false, req: 0 };
}
App.newResults = newResults;
App.openMine = () => App.go('results', newResults('all', {}, 'mine'), true);
App.openResults = (category, flat) => { App.go('results', newResults(category, flat), true); if (App.isMobile()) App.setSidebar(false); };

function query(d, offset) {
  const p = new URLSearchParams();
  if (d.category && d.category !== 'all') p.set('category', d.category);
  for (const k of RESERVED) if (d.f[k] !== '' && d.f[k] != null && !(k === 'sort' && d.f.sort === 'newest')) p.set(k, d.f[k]);
  for (const [k, v] of Object.entries(d.f.attrs)) if (v !== '' && v != null) p.set(k, v);
  p.set('limit', PAGE);
  if (offset) p.set('offset', offset);
  return p.toString();
}
// средняя зарплата над списком вакансий: только когда названа профессия или сфера
async function loadSalary(d) {
  d.salary = null;
  const { q, city, attrs } = d.f;
  if (d.category !== 'jobs' || attrs.offer_type !== 'Вакансия' || !(q || attrs.job_category)) return;
  const p = new URLSearchParams(Object.entries({ q, city, job_category: attrs.job_category }).filter(([, v]) => v));
  const mine = d.req;
  try {
    const s = await App.getJSON(`/listings/salary?${p}`);
    if (mine === d.req && s.n) { d.salary = s; if (cv.data === d) paintList(d); }
  } catch {}
}
const salaryHTML = (s) => (s ? `<div class="note">${ic('briefcase', 18)}<span>${esc(t('Типичная зарплата: {m} AZN, чаще от {a} до {b}. По вакансиям: {n}.', { m: App.money(s.median), a: App.money(s.p25), b: App.money(s.p75), n: s.n }))}${s.any_city ? ` ${esc(t('Учтён весь Азербайджан.'))}` : ''}</span></div>` : '');
// подписка на текущий поиск вакансий
const subscribeHTML = (d) => (d.category === 'jobs' && !d.kind?.match(/favs|mine/) && d.f.attrs.offer_type === 'Вакансия'
  ? `<div class="more-wrap"><button class="btn sm" data-a="subscribe">${esc(t('Подписаться на такие вакансии'))}</button></div>` : '');
ACT.subscribe = async (el) => {
  if (!S.token) { App.needLogin(); return; }
  const d = cv.data;
  const params = Object.fromEntries(new URLSearchParams(query(d, 0)));
  for (const k of ['category', 'limit', 'sort']) delete params[k];
  el.disabled = true;
  try {
    const res = await App.api('/subscriptions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(params) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось сохранить.')));
    App.toast(t('Вы подписаны. Управление в разделе «Отклики».'));
  } catch (e) { App.toast(App.netErr(e)); el.disabled = false; }
};
async function load(d, reset) {
  if (d.loading && !reset) return;
  const mine = ++d.req;
  d.loading = true;
  d.error = '';
  if (reset) { d.items = null; d.done = false; d.map = null; }
  if (cv.data === d) paintList(d);
  if (reset) loadSalary(d);
  try {
    if (d.view === 'map') {
      const data = await App.getJSON(`/listings/points?${query(d, 0)}`, t('Не удалось загрузить каталог.'));
      if (mine !== d.req) return;
      d.map = data;
      d.items = [];
      return;
    }
    const offset = reset ? 0 : d.items.length;
    const url = d.kind === 'favs' ? `/favorites?limit=${PAGE}&offset=${offset}` : d.kind === 'mine' ? '/listings/my' : `/listings?${query(d, offset)}`;
    const rows = await App.getJSON(url, t('Не удалось загрузить каталог.'));
    if (mine !== d.req) return;
    d.items = reset ? rows : [...d.items, ...rows];
    d.done = d.kind === 'mine' || rows.length < PAGE; // «мои» приходят целиком
  } catch (e) {
    if (mine !== d.req) return;
    d.error = App.netErr(e);
    d.items ||= [];
  } finally {
    if (mine === d.req) { d.loading = false; if (cv.data === d) paintList(d); }
  }
}
const chipKey = (d) => (App.CAT_UI[d.category] || {}).chip;
// вкладки без «Все»: поле с default_search (вакансии и резюме не смешиваются)
function tabField(category) { return App.fieldsOf(category).find((f) => f.default_search); }
function paintList(d) {
  const box = $('#rlist');
  if (!box) return;
  box.innerHTML = listHTML(d);
  if (d.view === 'map' && d.map) App.mountResults($('#rmap'), d.map.points, d.f.attrs.bbox);
}
function listHTML(d) {
  if (d.items == null) return `<p class="loading">${esc(t('Загружаю объявления…'))}</p>`;
  const err = d.error ? `<div class="err-note">${esc(d.error)} <button class="linkbtn" data-a="rmore">${esc(t('Повторить'))}</button></div>` : '';
  if (d.view === 'map') {
    if (!d.map) return err;
    return `${err}<div class="cnt">${esc(t('На карте: {n} из {total}', { n: d.map.points.length, total: d.map.total }))}</div><div id="rmap" class="map map-lg"></div><div class="more-wrap"><button class="btn" data-a="rarea">${esc(t('Искать в этой области'))}</button></div>`;
  }
  if (!d.items.length) {
    if (subscribeHTML(d)) return `${err}<p class="empty-note">${esc(t('Ничего не найдено. Можно подписаться и получить письмо, когда появится.'))}</p>${subscribeHTML(d)}<div class="more-wrap"><button class="btn sm" data-a="rreset">${esc(t('Сбросить фильтры'))}</button></div>`;
    const reset = d.kind === 'favs' || d.kind === 'mine' ? '' : `<div class="more-wrap"><button class="btn sm" data-a="rreset">${esc(t('Сбросить фильтры'))}</button></div>`;
    return err + `<p class="empty-note">${esc(d.kind === 'favs' ? t('В избранном пока пусто. Нажмите ♡ на карточке объявления.') : d.kind === 'mine' ? t('У вас пока нет объявлений. Опишите в чате, что хотите разместить.') : t('Ничего не найдено. Смягчите условия: например, уберите ограничение по цене или городу.'))}</p>${reset}`;
  }
  const layout = d.category === 'all' ? 'grid' : (App.CAT_UI[d.category] || {}).layout;
  let body;
  if (d.kind === 'mine') body = `<div class="mine-list">${d.items.map(App.mineRow).join('')}</div>`;
  else if (layout === 'list') body = `<div>${d.items.map(lrow).join('')}</div>`;
  else if (d.category === 'places' && !d.f.attrs.place_type) {
    const f = App.fieldOf('places', 'place_type');
    body = f.values.map((v) => {
      const g = d.items.filter((l) => (l.attrs || {}).place_type === v);
      return g.length ? `<div class="sec-h">${esc(App.valT(f, v))}</div><div class="grid" style="margin-bottom:22px">${g.map(card).join('')}</div>` : '';
    }).join('');
  } else body = `<div class="grid">${d.items.map(card).join('')}</div>`;
  const more = d.done ? '' : `<div class="more-wrap"><button class="btn" data-a="rmore" ${d.loading ? 'disabled' : ''}>${esc(t(d.loading ? 'Загружаю…' : 'Показать ещё'))}</button></div>`;
  return `${err}${salaryHTML(d.salary)}${subscribeHTML(d)}<div class="cnt">${esc(t('Показано: {n}', { n: d.items.length }))}</div>${body}${more}`;
}

// поля, которые показываем в панели фильтров
function filterFields(d) {
  const skip = chipKey(d);
  return App.fieldsOf(d.category).filter((f) => {
    if (f.no_filter || f.type === 'url' || f.type === 'list' || f.key === skip) return false;
    return Object.entries(f.show_if || {}).every(([k, allowed]) => allowed.includes(d.f.attrs[k]));
  });
}
function filterCount(d) {
  const f = d.f;
  return [f.city, f.price_min, f.price_max].filter(Boolean).length + Object.entries(f.attrs).filter(([k, v]) => v !== '' && v != null && k !== chipKey(d)).length;
}
function sortOptions(d) {
  const o = [['newest', t('сначала новые')]];
  if (App.priceTypes(d.category).includes('fixed')) o.push(['price_asc', t('сначала дешёвые')], ['price_desc', t('сначала дорогие')]);
  if (App.cat(d.category) && App.cat(d.category).unit_price) o.push(['unit_price_asc', t('за м²: дешевле')], ['unit_price_desc', t('за м²: дороже')]);
  for (const f of App.fieldsOf(d.category)) if (f.sortable) o.push([`${f.key}_asc`, `${App.labelF(f)} ↑`], [`${f.key}_desc`, `${App.labelF(f)} ↓`]);
  return o;
}
function control(f, d) {
  const a = d.f.attrs, label = esc(App.labelF(f));
  const ctrl = App.fieldsOf(d.category).some((x) => x.show_if && f.key in x.show_if) ? ' data-ctrl' : '';
  if (f.type === 'enum') {
    const opts = f.values.map((v) => `<option value="${esc(v)}" ${a[f.key] === v ? 'selected' : ''}>${esc(App.valT(f, v))}</option>`).join('');
    return `<label class="fld"><span>${label}</span><select data-f="${f.key}"${ctrl}><option value="">${esc(t('Любой'))}</option>${opts}</select></label>`;
  }
  if (f.type === 'bool') {
    const v = a[f.key];
    return `<label class="fld"><span>${label}</span><select data-f="${f.key}"><option value="">${esc(t('Неважно'))}</option><option value="true" ${v === 'true' ? 'selected' : ''}>${esc(t('Да'))}</option><option value="false" ${v === 'false' ? 'selected' : ''}>${esc(t('Нет'))}</option></select></label>`;
  }
  if (f.type === 'multi') {
    const on = String(a[f.key] || '').split(',').filter(Boolean);
    return `<div class="fld wide"><span>${label}</span><div class="chk-row">${f.values.map((v) => `<label class="chk"><input type="checkbox" data-f="${f.key}" data-multi value="${esc(v)}" ${on.includes(v) ? 'checked' : ''}><span>${esc(App.valT(f, v))}</span></label>`).join('')}</div></div>`;
  }
  if (f.type === 'int' || f.type === 'float') {
    return `<div class="fld"><span>${label}</span><div class="range"><input type="number" inputmode="decimal" step="any" data-f="${f.key}_min" placeholder="${esc(t('от'))}" value="${esc(a[`${f.key}_min`] ?? '')}" aria-label="${label}: ${esc(t('от'))}"><input type="number" inputmode="decimal" step="any" data-f="${f.key}_max" placeholder="${esc(t('до'))}" value="${esc(a[`${f.key}_max`] ?? '')}" aria-label="${label}: ${esc(t('до'))}"></div></div>`;
  }
  return `<label class="fld"><span>${label}</span><input type="text" data-f="${f.key}" value="${esc(a[f.key] ?? '')}"></label>`;
}
function panelHTML(d) {
  const cities = S.cities.map((c) => `<option value="${esc(c.ru)}" ${d.f.city === c.ru ? 'selected' : ''}>${esc(App.cityT(c.ru))}</option>`).join('');
  const hasPrice = App.priceTypes(d.category).includes('fixed');
  const cat = App.cat(d.category), pl = cat && cat.price_label ? cat.price_label[App.lang()] : t('Цена');
  const common = `<div class="fgrid"><label class="fld"><span>${esc(t('Город'))}</span><select data-f="city"><option value="">${esc(t('Любой'))}</option>${cities}</select></label>
    <label class="fld"><span>${esc(t('Сортировка'))}</span><select data-f="sort">${sortOptions(d).map(([v, l]) => `<option value="${v}" ${d.f.sort === v ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
    ${hasPrice ? `<div class="fld wide"><span>${esc(pl)}, AZN</span><div class="range"><input type="number" inputmode="decimal" min="0" data-f="price_min" placeholder="${esc(t('от'))}" value="${esc(d.f.price_min)}" aria-label="${esc(pl)}: ${esc(t('от'))}"><input type="number" inputmode="decimal" min="0" data-f="price_max" placeholder="${esc(t('до'))}" value="${esc(d.f.price_max)}" aria-label="${esc(pl)}: ${esc(t('до'))}"></div></div>` : ''}</div>`;
  const loc = cat && cat.location ? `<div class="fgrid">${App.LOC.map(([k, name]) => `<label class="fld"><span>${esc(t(name))}</span><select data-f="${k}">${App.placeOptions(k, d.f.attrs[k], 'Любой')}</select></label>`).join('')}${cat.complexes ? complexSelect(d) : ''}</div>` : '';
  let groups = '', last = null;
  for (const f of filterFields(d)) {
    const g = App.groupF(f);
    if (g !== last) { groups += `${last ? '</div>' : ''}<div class="sec-h">${esc(g)}</div><div class="fgrid">`; last = g; }
    groups += control(f, d);
  }
  groups += last ? '</div>' : '';
  return `<div class="fpanel" id="fpanel">${common}${loc}${groups}<div class="fpanel-actions"><button class="btn primary grow" data-a="rapply">${esc(t('Показать'))}</button><button class="btn" data-a="rreset">${esc(t('Сбросить'))}</button></div></div>`;
}
function chipsHTML(d) {
  const key = chipKey(d), f = key && App.fieldOf(d.category, key);
  if (!f) return '';
  const cur = d.f.attrs[key] || '';
  const tabs = !!f.default_search;
  const all = tabs ? '' : `<button class="chip ${cur ? '' : 'on'}" data-a="rchip" data-v="">${esc(t('Все'))}</button>`;
  const label = (v) => (tabs ? t(TAB_LABEL[v] || v) : App.valT(f, v));
  return `<div class="chips">${all}${f.values.map((v) => `<button class="chip ${cur === v ? 'on' : ''}" data-a="rchip" data-v="${esc(v)}" aria-pressed="${cur === v}">${esc(label(v))}</button>`).join('')}</div>`;
}
// карта есть там, где у объявлений бывает точка: скрыта, только если выбран тип без точки (резюме, частный мастер)
function hasMap(d) {
  const cat = App.cat(d.category);
  return !!cat && cat.location && Object.entries(cat.exact_location || {}).every(([k, ok]) => !d.f.attrs[k] || ok.includes(d.f.attrs[k]));
}
function viewSwitch(d) {
  if (!hasMap(d)) return '';
  const b = (v, label) => `<button class="chip ${(d.view || 'list') === v ? 'on' : ''}" data-a="rview" data-v="${v}" aria-pressed="${(d.view || 'list') === v}">${esc(t(label))}</button>`;
  return `<div class="chips view-switch">${b('list', 'Список')}${b('map', 'Карта')}</div>`;
}
function complexSelect(d) {
  const all = S.places.complexes || [];
  if (!all.length) return '';
  const cur = String(d.f.attrs.complex || '').toLowerCase(); // агент мог передать название в другом регистре
  const opts = all.filter((c) => !d.f.city || c.city === d.f.city || c.name.toLowerCase() === cur)
    .map((c) => `<option value="${esc(c.name)}" ${c.name.toLowerCase() === cur ? 'selected' : ''}>${esc(c.name)}</option>`).join('');
  return `<label class="fld wide"><span>${esc(t('Жилой комплекс'))}</span><select data-f="complex"><option value="">${esc(t('Любой'))}</option>${opts}</select></label>`;
}
views.results = {
  title: (d) => (d.kind === 'favs' ? t('Избранное') : d.kind === 'mine' ? t('Мои объявления') : d.category === 'all' ? t('Объявления') : App.catTitle(d.category)),
  html(d) {
    if (d.kind === 'favs' || d.kind === 'mine') return '<div id="rlist"></div>';
    const n = filterCount(d);
    return `<form class="searchbar" data-form="rsearch" role="search"><input type="search" id="rq" value="${esc(d.f.q)}" placeholder="${esc(t('Поиск по названию и описанию'))}" aria-label="${esc(t('Поиск'))}" maxlength="100"><button class="btn sm fbtn" type="button" data-a="rpanel" aria-expanded="${d.panel}">${ic('sliders', 15)}${esc(n ? t('Фильтры ({n})', { n }) : t('Фильтры'))}</button></form>
      ${chipsHTML(d)}${d.f.attrs.wishes ? `<div class="chips"><button class="chip on" data-a="rwish" title="${esc(t('Убрать'))}">${esc(t('Пожелания'))}: ${esc(d.f.attrs.wishes.split(',').map(App.wishT).join(', '))} ×</button></div>` : ''}${d.f.attrs.bbox ? `<div class="chips"><button class="chip on" data-a="rnoarea" title="${esc(t('Убрать'))}">${esc(t('Область на карте'))} ×</button></div>` : ''}${d.category === 'jobs' && d.f.attrs.company ? `<div class="chips"><button class="chip on" data-a="rnocompany" title="${esc(t('Убрать'))}">${esc(t('Компания: {v}', { v: d.f.attrs.company }))} ×</button></div>` : ''}${viewSwitch(d)}${d.panel ? panelHTML(d) : ''}<div id="rlist"></div>`;
  },
  mount(d) { if (d.items == null && !d.loading) load(d, true); else paintList(d); },
};
// собираем значения из панели в d.f
function readPanel(d) {
  const f = d.f, q = $('#rq');
  if (q) f.q = q.value.trim();
  if (!$('#fpanel')) return;
  const multi = {};
  for (const el of $$('#fpanel [data-f]')) {
    const k = el.dataset.f;
    if (el.dataset.multi !== undefined) { if (el.checked) (multi[k] ||= []).push(el.value); else multi[k] ||= []; continue; }
    const v = el.value.trim();
    if (RESERVED.includes(k)) f[k] = k === 'sort' ? v || 'newest' : v;
    else if (v === '') delete f.attrs[k];
    else f.attrs[k] = v;
  }
  for (const [k, arr] of Object.entries(multi)) arr.length ? (f.attrs[k] = arr.join(',')) : delete f.attrs[k];
}
const reload = (d) => { App.renderCv(false); load(d, true); };
ACT.rsearch = () => { const d = cv.data; readPanel(d); reload(d); };
ACT.rapply = ACT.rsearch;
ACT.rpanel = () => { const d = cv.data; readPanel(d); d.panel = !d.panel; App.renderCv(false); };
ACT.rreset = () => { const d = cv.data, k = chipKey(d), keep = d.f.attrs[k]; d.f = newResults(d.category).f; if (keep) d.f.attrs[k] = keep; reload(d); };
ACT.rchip = (el) => {
  const d = cv.data, k = chipKey(d);
  readPanel(d);
  el.dataset.v ? (d.f.attrs[k] = el.dataset.v) : delete d.f.attrs[k];
  // поля, которые перестали подходить к выбранному типу, сбрасываем
  const live = new Set(filterFields(d).flatMap((f) => (f.type === 'int' || f.type === 'float' ? [`${f.key}_min`, `${f.key}_max`] : [f.key])));
  for (const [key] of App.LOC) live.add(key);
  for (const key of ['wishes', 'complex', 'bbox']) live.add(key);
  for (const key of Object.keys(d.f.attrs)) if (key !== k && !live.has(key)) delete d.f.attrs[key];
  if (!hasMap(d)) { d.view = 'list'; delete d.f.attrs.bbox; }
  reload(d);
};
ACT.rnocompany = () => { const d = cv.data; readPanel(d); delete d.f.attrs.company; const el = $('#fpanel [data-f="company"]'); if (el) el.value = ''; reload(d); };
ACT.rwish = () => { const d = cv.data; readPanel(d); delete d.f.attrs.wishes; reload(d); };
ACT.rview = (el) => { const d = cv.data; readPanel(d); d.view = el.dataset.v; reload(d); };
ACT.rarea = () => { const d = cv.data, area = App.mapArea(); if (!area) return; readPanel(d); d.f.attrs.bbox = area; reload(d); };
ACT.rnoarea = () => { const d = cv.data; readPanel(d); delete d.f.attrs.bbox; reload(d); };
ACT.rctl = () => { const d = cv.data; readPanel(d); App.renderCv(false); };
ACT.rmore = () => { const d = cv.data; if (d.items) load(d, false); else load(d, true); };

/* ---------- страница объявления ---------- */
const fmtDate = (iso) => new Date(iso).toLocaleDateString(App.locale(), { year: 'numeric', month: 'long', day: 'numeric' });
const safeUrl = (u) => (typeof u === 'string' && /^https?:\/\/[^\s]+$/i.test(u) ? u : '');
App.openDetail = (id) => App.go('detail', { id: +id, item: null, error: '', photo: 0 });
ACT.open = (el) => App.openDetail(el.dataset.id);

// своя точка объявления, иначе точка жилого комплекса
const mapPoint = (l) => (l.lat != null ? l : l.complex && l.complex.lat != null ? l.complex : null);
function specsHTML(l) {
  const a = l.attrs || {}, rows = [];
  for (const f of App.fieldsOf(l.category)) {
    if (f.type === 'url' || f.type === 'list' || (f.no_filter && f.in_title) || !(f.key in a)) continue;
    if (f.key === 'salary_to' && l.price != null) continue; // уже в зарплате наверху
    const v = App.attrText(f, a[f.key]);
    if (v !== '') rows.push([App.labelF(f), v]);
  }
  if (App.unitPrice(l)) rows.push([t('Цена за единицу площади'), App.unitPrice(l)]);
  for (const [k, name] of App.LOC) if (l[k]) rows.push([t(name), App.placeT(k, l[k])]);
  if (l.complex) rows.push([t('Жилой комплекс'), [l.complex.name, l.complex.developer, l.complex.year].filter(Boolean).join(', ')]);
  if (l.landmark) rows.push([t('Ориентир'), l.landmark]);
  rows.push([t('Размещено'), fmtDate(l.created_at)]);
  return `<dl class="specs">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
}
// другие вакансии с тем же названием компании (название не проверено: это шаг «Доверие»)
const companyOf = (l) => (l.category === 'jobs' && (l.attrs || {}).offer_type === 'Вакансия' && l.attrs.company) || '';
const companyFilters = (l) => ({ offer_type: 'Вакансия', company: companyOf(l) });
function companyHTML(l, more) {
  if (!more || !more.length) return '';
  return `<div><div class="sec-h">${esc(t('Ещё вакансии: {v}', { v: companyOf(l) }))}</div>${more.slice(0, 3).map(App.rowHTML).join('')}<div class="more-wrap"><button class="btn sm" data-a="company">${esc(t('Все вакансии компании'))}</button></div></div>`;
}
ACT.company = () => App.openResults('jobs', companyFilters(cv.data.item));
const linkLabel = (c) => t(c === 'jobs' ? 'Откликнуться' : c === 'food' ? 'Открыть меню' : 'Открыть сайт');
const priceWarn = (w, car) => (w ? `<div class="note warn-note" role="alert">${ic('shield', 18)}<span>${esc(t(car ? 'Цена на {p}% ниже похожих объявлений. Не переводите предоплату, пока не увидите машину и документы.' : 'Цена на {p}% ниже похожих объявлений. Не переводите предоплату, пока не увидите объект и документы.', { p: w.percent }))}</span></div>` : '');
const jobNotes = (l) => {
  if (l.category !== 'jobs') return '';
  const note = (cls, text, attr = '') => `<div class="note ${cls}" ${attr}>${ic('shield', 18)}<span>${esc(text)}</span></div>`;
  const vacancy = (l.attrs || {}).offer_type === 'Вакансия';
  return (l.expired ? note('warn-note', t('Срок объявления истёк. Оно не показывается в поиске.')) : '')
    + (l.money_request ? note('warn-note', t('В объявлении просят деньги. Настоящий работодатель не берёт плату за трудоустройство: не переводите ничего.'), 'role="alert"')
      : vacancy ? note('', t('Не платите за трудоустройство, обучение или оформление до начала работы.')) : '');
};
// для квартир и машин: что проверить и похожие варианты
const CHECKS = {
  realty: 'Перед оплатой: посмотрите квартиру лично, проверьте выписку (çıxarış) и личность собственника. Не платите задаток до осмотра.',
  cars: 'Перед оплатой: проверьте VIN и документы, осмотрите машину в сервисе. Не переводите задаток, не увидев машину.',
};
const buyerHTML = (l, more) => (CHECKS[l.category] ? `<p class="note">${esc(t(CHECKS[l.category]))}</p>${more && more.length ? `<div><div class="sec-h">${esc(t('Похожие'))}</div>${more.slice(0, 3).map(App.rowHTML).join('')}</div>` : ''}` : '');
function detailHTML(l, warn, more) {
  const a = l.attrs || {}, C = l.category, photos = (l.photos || []).filter((u) => u.startsWith('/media/')), url = safeUrl(a.link);
  const noMedia = !photos.length && (C === 'jobs' || C === 'orgs');
  const main = photos.length ? `<img id="dmain" src="${esc(photos[0])}" alt="${esc(l.title)}">` : ic(App.catIcon(C), 44);
  const thumbs = photos.length > 1 ? `<div class="d-thumbs on">${photos.map((p, i) => `<button class="${i ? '' : 'on'}" data-a="thumb" data-i="${i}" aria-label="${esc(t('Фото {n}', { n: i + 1 }))}"><img src="${esc(p)}" alt=""></button>`).join('')}</div>` : '';
  const price = App.priceText(l);
  const tag = App.metaText(l).split(' · ')[0];
  let extra = '';
  const list = (k, title) => { const f = App.fieldOf(C, k); return a[k] && a[k].length ? `<div><div class="sec-h">${esc(title)}</div><div class="quick">${a[k].map((i) => `<span class="tag">${esc(i)}</span>`).join('')}</div></div>` : ''; };
  extra += list('items', t(C === 'orgs' ? 'Услуги' : 'Прайс'));
  if (a.near && a.near.length) extra += `<div><div class="sec-h">${esc(t('Что рядом'))}</div>${a.near.map((n) => { const i = n.lastIndexOf(','); return `<div class="menu-row"><span>${esc(i > 0 ? n.slice(0, i) : n)}</span><span>${esc(i > 0 ? n.slice(i + 1).trim() : '')}</span></div>`; }).join('')}</div>`;
  if (url) extra += `<div><div class="sec-h">${esc(t(C === 'jobs' ? 'Вакансия на сайте работодателя' : 'Описание на сайте'))}</div><a class="linkbox" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${ic('link', 16)}<span>${esc(url.replace(/^https?:\/\//, ''))}</span></a></div>`;
  if (C === 'jobs') extra += `<div class="note">${ic('shield', 18)}<span>${esc(t('aio.az только связывает. Откликнитесь по ссылке работодателя или свяжитесь с ним.'))}</span></div>`;
  const who = C === 'jobs' ? (a.offer_type === 'Резюме' ? t('Соискатель') : t('Работодатель')) : C === 'services' ? t('Исполнитель') : ['cars', 'realty', 'goods'].includes(C) ? t('Продавец') : t('Разместил(а)');
  const name = (l.seller && l.seller.name) || '';
  const seller = name ? `<div class="seller"><span class="avatar">${esc(name.trim()[0].toUpperCase())}</span><div><b>${esc(name)}</b><small>${esc(who)}</small></div></div>` : '';
  const status = l.status && l.status !== 'active' ? `<span class="tag warn">${esc(t(l.status === 'sold' ? 'Продано' : l.status === 'hidden' ? 'Скрыто' : 'Заблокировано модератором'))}</span>` : '';
  const jobTags = C === 'jobs' ? badges(l) : '';
  return `<div class="d">${noMedia ? '' : `<div class="d-media">${main}</div>${thumbs}`}
    <div>${price ? `<div class="d-price">${esc(price)}</div>` : ''}<div class="d-title">${esc(l.title)}</div><div class="d-sub"><span>${ic('pin', 14)}${esc(App.cityT(l.city))}</span>${tag ? `<span class="tag">${esc(tag)}</span>` : ''}${status}</div>${jobTags}</div>
    ${(l.price_history || []).length ? `<p class="note">${esc(t('Прежние цены: {v}', { v: l.price_history.map((h) => `${App.money(h.price)} ${h.currency}`).join(' → ') }))}</p>` : ''}${priceWarn(warn, C === 'cars')}${jobNotes(l)}${specsHTML(l)}${mapPoint(l) ? '<div id="dmap" class="map"></div>' : ''}${l.description ? `<p class="desc">${esc(l.description)}</p>` : ''}${extra}${companyHTML(l, more)}${buyerHTML(l, more)}${seller}${S.user && l.owner_id === S.user.id ? '' : `<button class="linkbtn" data-a="report" data-id="${l.id}">${esc(t('Пожаловаться'))}</button>`}</div>`;
}
views.detail = {
  title: (d) => (d.item ? App.catTitle(d.item.category) : ''),
  html(d) {
    if (d.error) return `<p class="empty-note">${esc(d.error)}</p><div class="more-wrap"><button class="btn" data-a="dretry">${esc(t('Повторить'))}</button></div>`;
    return d.item ? detailHTML(d.item, d.warn, d.more) : `<p class="loading">${esc(t('Загружаю объявление…'))}</p>`;
  },
  foot(d) {
    const l = d.item;
    if (!l) return '';
    const url = safeUrl((l.attrs || {}).link);
    if (S.user && l.owner_id === S.user.id) return `<button class="btn primary grow" data-a="dedit" data-id="${l.id}">${ic('edit', 16)}${esc(t('Редактировать'))}</button>`;
    if (l.expired) return favBtn(l, 'icon-btn fav-foot');
    const main = url ? `<a class="btn primary grow" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${ic('link', 16)}${esc(linkLabel(l.category))}</a>` : '';
    const phone = l.seller ? `<button class="btn ${url ? '' : 'primary grow'}" data-a="phone" data-id="${l.id}">${ic('phone', 16)}${esc(t('Показать номер'))}</button>` : '';
    const write = l.seller ? `<button class="btn" data-a="write" data-id="${l.id}">${ic('message', 16)}${esc(t('Написать'))}</button>` : '';
    const vacancy = l.category === 'jobs' && (l.attrs || {}).offer_type === 'Вакансия';
    const apply = vacancy && l.owner_id && !(S.user && l.owner_id === S.user.id)
      ? `<button class="btn primary grow" data-a="apply">${esc(t('Откликнуться'))}</button>` : '';
    return `${apply}${main}${phone}${write}${favBtn(l, 'icon-btn fav-foot')}`;
  },
  mount(d) {
    if (!d.item && !d.error && !d.loading) loadDetail(d);
    else if (d.item && mapPoint(d.item)) App.mountMap($('#dmap'), mapPoint(d.item));
  },
};
async function loadDetail(d) {
  d.loading = true;
  try {
    d.item = await App.getJSON(`/listings/${d.id}`, t('Не удалось загрузить объявление.'));
  } catch (e) {
    d.error = /404|не найден/i.test(e.message) ? t('Объявление не найдено или снято с публикации.') : App.netErr(e);
  }
  d.loading = false;
  if (d.item && ['realty', 'cars'].includes(d.item.category)) { // не задерживает страницу: предупреждение появится следом
    App.getJSON(`/listings/${d.id}/price-check`).then((c) => { if (c.low) { d.warn = c; if (cv.data === d) App.renderCv(false); } }).catch(() => {});
  }
  if (d.item && CHECKS[d.item.category]) {
    const i = d.item, a = i.attrs || {};
    const p = new URLSearchParams(Object.entries({ category: i.category, limit: 4, deal: a.deal, make: a.make,
      price_min: i.price && Math.round(i.price * 0.7), price_max: i.price && Math.round(i.price * 1.3) }).filter(([, v]) => v));
    if (i.currency !== 'AZN') { p.delete('price_min'); p.delete('price_max'); }
    App.getJSON(`/listings?${p}`).then((rows) => { d.more = rows.filter((x) => x.id !== i.id); if (cv.data === d) App.renderCv(false); }).catch(() => {});
  }
  if (d.item && companyOf(d.item)) {
    const p = new URLSearchParams({ category: 'jobs', limit: 4, ...companyFilters(d.item) });
    App.getJSON(`/listings?${p}`).then((rows) => { d.more = rows.filter((x) => x.id !== d.item.id); if (cv.data === d) App.renderCv(false); }).catch(() => {});
  }
  if (cv.data === d) App.renderCv(false);
}
ACT.dretry = () => { const d = cv.data; d.error = ''; d.item = null; App.renderCv(false); };
ACT.thumb = (el) => {
  const l = cv.data.item, i = +el.dataset.i, photos = l.photos.filter((u) => u.startsWith('/media/'));
  $('#dmain').src = photos[i];
  for (const b of $$('.d-thumbs button')) b.classList.toggle('on', b === el);
};
ACT.phone = async (el) => {
  if (el.dataset.done) return;
  el.disabled = true;
  try {
    const res = await App.api(`/listings/${el.dataset.id}/phone`);
    if (res.status === 404) { el.textContent = t('Номер не указан'); return; }
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    const { phone } = await res.json();
    el.innerHTML = `${ic('phone', 16)}${esc(phone)}`;
    el.dataset.done = '1';
    try { navigator.clipboard.writeText(phone).then(() => App.toast(t('Номер скопирован')), () => {}); } catch {}
  } catch (e) {
    App.toast(e.message);
    el.textContent = t('Не получилось. Повторить');
  } finally { el.disabled = false; }
};

// раздел из боковой панели
ACT.cat = (el) => App.openResults(el.dataset.cat, {});
})();