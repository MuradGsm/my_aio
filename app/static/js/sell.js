/* Продажа: черновик от агента (sell_form), его карточка в чате, форма правки и публикация. Форма строится по полям раздела. */
(() => {
'use strict';
const { $, $$, esc, ic, t, state: S, ACT, views } = App;

/* ---------- фото ---------- */
App.uploadFiles = async (files) => {
  const fd = new FormData();
  for (const f of files) fd.append('files', f);
  const res = await App.api('/upload/photos', { method: 'POST', body: fd });
  if (!res.ok) throw new Error(await App.errText(res, t('Не удалось загрузить фото.')));
  return (await res.json()).urls;
};

/* ---------- черновик ---------- */
// агент присылает все известные данные заново; ручные правки и снятые фото сохраняем
App.applySellForm = (action) => {
  const cat = action.category || 'cars';
  let d = S.draftId && S.drafts[S.draftId];
  if (d && d.state === 'live' && d.category === cat) {
    const photos = [...new Set([...(d.data.photos || []), ...(action.data.photos || [])])].filter((u) => !d.removed.has(u));
    d.data = { ...d.data, ...action.data, photos };
  } else {
    if (d && d.state === 'live') d.state = 'replaced';
    d = { id: ++S.nid, category: cat, data: { ...action.data, photos: action.data.photos || [] }, state: 'live', error: '', busy: false, removed: new Set() };
    S.drafts[d.id] = d;
    S.draftId = d.id;
  }
  return d;
};
const priceLabel = (cat) => (cat.price_label && cat.price_label[App.lang()]) || t('Цена');
// допустимый тип цены для данных черновика
function priceKind(cat, data) {
  const allowed = cat.price_types || ['fixed', 'negotiable'];
  if (!allowed.includes('fixed')) return allowed[0];
  if (data.price_type && allowed.includes(data.price_type) && data.price_type !== 'fixed') return data.price_type;
  if (data.price == null || data.price === '') return allowed.includes('none') ? 'none' : 'fixed';
  return 'fixed';
}
function missing(d) {
  const cat = App.cat(d.category), out = [];
  for (const f of cat.fields) if (f.required && App.active(f, d.data) && (d.data[f.key] == null || d.data[f.key] === '' || d.data[f.key].length === 0)) out.push(App.labelF(f));
  if (priceKind(cat, d.data) === 'fixed' && !(Number(d.data.price) > 0)) out.push(priceLabel(cat));
  if (!d.data.city) out.push(t('Город'));
  return out;
}
const priceShown = (cat, data) => {
  const k = priceKind(cat, data);
  if (k === 'negotiable') return t('Договорная');
  if (k === 'none') return null;
  return data.price ? `${App.money(data.price)} ${data.currency || 'AZN'}` : '';
};

// метро и посёлок только для Баку; пустая строка убирает значение при правке
// выбранный комплекс, если он из города объявления
const cityComplex = (data) => (S.places.complexes || []).find((c) => c.id === data.complex_id && c.city === data.city);
// точка и ориентир: у резюме их нет
const exact = (cat, data) => cat.location && App.active({ show_if: cat.exact_location }, data);
function locationBody(cat, data) {
  if (!cat.location) return {};
  const baku = data.city === 'Баку';
  const point = exact(cat, data);
  return { metro: (baku && data.metro) || '', settlement: (baku && data.settlement) || '', landmark: (point && data.landmark) || '', lat: point ? data.lat ?? null : null, lon: point ? data.lon ?? null : null, complex_id: cat.complexes && cityComplex(data) ? data.complex_id : null };
}

/* ---------- карточка в чате ---------- */
App.draftHTML = (d) => {
  const cat = App.cat(d.category);
  if (!cat) return '';
  const live = d.state === 'live';
  const status = d.state === 'done' ? `<span class="tag ok">${esc(t('Опубликовано'))}</span>` : d.state === 'old' ? `<span class="tag">${esc(t('Из прошлого диалога'))}</span>` : live ? `<span class="tag warn">${esc(t('Черновик'))}</span>` : `<span class="tag">${esc(t('Заменён новым'))}</span>`;
  const kv = (label, v) => `<div class="kv"><span>${esc(label)}</span><b class="${v ? '' : 'miss'}">${esc(v || t('Не указано'))}</b></div>`;
  let rows = '';
  for (const f of cat.fields) {
    if (!App.active(f, d.data)) continue;
    const v = d.data[f.key], has = v != null && v !== '' && !(Array.isArray(v) && !v.length);
    if (has || f.required) rows += kv(App.labelF(f), has ? App.attrText(f, v) : '');
  }
  const p = priceShown(cat, d.data);
  if (p !== null) rows += kv(priceLabel(cat), p);
  rows += kv(t('Город'), d.data.city ? App.cityT(d.data.city) : '');
  for (const [k, name] of App.LOC) if (d.data[k]) rows += kv(t(name), App.placeT(k, d.data[k]));
  if (cat.complexes && cityComplex(d.data)) rows += kv(t('Жилой комплекс'), cityComplex(d.data).name);
  if (d.data.landmark && exact(cat, d.data)) rows += kv(t('Ориентир'), d.data.landmark);
  if (d.data.lat != null && exact(cat, d.data)) rows += kv(t('Точка на карте'), t('Да'));
  if (d.data.description) rows += kv(t('Описание'), d.data.description);
  const n = (d.data.photos || []).length;
  rows += `<div class="kv"><span>${esc(t('Фото'))}</span><b class="${n ? '' : 'miss'}">${esc(n ? String(n) : t('Добавьте кнопкой скрепки'))}</b></div>`;
  const gaps = live ? missing(d) : [];
  const actions = live ? `<p class="hint">${esc(gaps.length ? t('Не хватает: {list}. Напишите в чат или нажмите «Изменить».', { list: gaps.join(', ') }) : t('Проверьте данные. Допишите в чате или нажмите «Изменить».'))}</p>${d.error ? `<p class="form-err" role="alert">${esc(d.error)}</p>` : ''}
    <div class="btns"><button class="btn primary" data-a="publish" data-id="${d.id}" ${d.busy ? 'disabled' : ''}>${esc(t(d.busy ? 'Публикую…' : 'Опубликовать'))}</button><button class="btn" data-a="sedit" data-id="${d.id}">${esc(t('Изменить'))}</button></div>` : '';
  return `<div class="draft ${live || d.state === 'done' || d.state === 'old' ? '' : 'dim'}"><div class="d-head"><h3>${esc(App.catTitle(d.category))}</h3>${status}</div><div>${rows}</div>${actions}</div>`;
};
const repaint = () => { App.renderMsgs(); if (S.cv.open && S.cv.view === 'sell') App.renderCv(false); };

/* ---------- публикация ---------- */
ACT.publish = async (el) => {
  const d = S.drafts[el.dataset.id];
  if (!d || d.state !== 'live' || d.busy) return;
  if (!S.token) { App.openAuth('login'); return; }
  const cat = App.cat(d.category), gaps = missing(d);
  if (gaps.length) { d.error = t('Не хватает: {list}', { list: gaps.join(', ') }); return repaint(); }
  const kind = priceKind(cat, d.data), attrs = {};
  for (const f of cat.fields) {
    const v = d.data[f.key];
    if (App.active(f, d.data) && v != null && v !== '' && !(Array.isArray(v) && !v.length)) attrs[f.key] = v;
  }
  const body = {
    category: d.category, description: d.data.description || '', currency: d.data.currency || 'AZN',
    city: d.data.city, ...locationBody(cat, d.data), attrs, photos: d.data.photos || [], price_type: kind,
    ...(kind === 'fixed' && { price: Number(d.data.price) }),
  };
  d.busy = true; d.error = '';
  repaint();
  try {
    const res = await App.api('/listings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (res.status === 401) throw new Error(t('Войдите, чтобы опубликовать.'));
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось опубликовать.')));
    const item = await res.json();
    d.state = 'done'; d.busy = false;
    if (S.draftId === d.id) S.draftId = null;
    S.sid = null; // фото сессии прикрепились к этому объявлению; следующий черновик начнём с чистого листа
    S.msgs.push({ role: 'ai', text: t('Опубликовано: {title}', { title: item.title }), blocks: [
      { type: 'rows', category: item.category, filters: {}, items: [item], single: true },
      { type: 'quick', items: [{ label: 'Разместить ещё', a: 'sell' }] },
    ] });
    repaint();
    App.toast(t('Объявление опубликовано'));
  } catch (e) {
    d.busy = false;
    d.error = App.netErr(e);
    repaint();
  }
};

/* ---------- форма правки ---------- */
const isCtrl = (cat, f) => f.key in (cat.exact_location || {}) || cat.fields.some((x) => x.show_if && f.key in x.show_if);
function ctl(f, v, cat) {
  const label = `${esc(App.labelF(f))}${f.required ? '<span class="req" aria-hidden="true">*</span>' : ''}`;
  const c = isCtrl(cat, f) ? ' data-ctrl' : '', req = f.required ? ' required' : '';
  if (f.type === 'enum') return `<label class="fld"><span>${label}</span><select data-sf="${f.key}"${c}${req}><option value="">${esc(t('Не выбрано'))}</option>${f.values.map((x) => `<option value="${esc(x)}" ${v === x ? 'selected' : ''}>${esc(App.valT(f, x))}</option>`).join('')}</select></label>`;
  if (f.type === 'bool') return `<label class="fld"><span>${label}</span><select data-sf="${f.key}"><option value="">${esc(t('Не указано'))}</option><option value="true" ${v === true ? 'selected' : ''}>${esc(t('Да'))}</option><option value="false" ${v === false ? 'selected' : ''}>${esc(t('Нет'))}</option></select></label>`;
  if (f.type === 'multi') return `<div class="fld wide"><span>${label}</span><div class="chk-row">${f.values.map((x) => `<label class="chk"><input type="checkbox" data-sf="${f.key}" data-multi value="${esc(x)}" ${(v || []).includes(x) ? 'checked' : ''}><span>${esc(App.valT(f, x))}</span></label>`).join('')}</div></div>`;
  if (f.type === 'list') return `<label class="fld wide"><span>${label} · ${esc(t('по одному в строке'))}</span><textarea data-sf="${f.key}" rows="3">${esc((v || []).join('\n'))}</textarea></label>`;
  if (f.type === 'int' || f.type === 'float') return `<label class="fld"><span>${label}</span><input type="number" inputmode="decimal" data-sf="${f.key}" ${f.min != null ? `min="${f.min}"` : ''} ${f.max != null ? `max="${f.max}"` : ''} step="${f.type === 'int' ? 1 : 'any'}" value="${esc(v ?? '')}"${req}></label>`;
  return `<label class="fld ${f.type === 'url' || f.no_filter ? 'wide' : ''}"><span>${label}</span><input type="${f.type === 'url' ? 'url' : 'text'}" data-sf="${f.key}" maxlength="${f.max_len || (f.type === 'url' ? 300 : 60)}" value="${esc(v ?? '')}"${req}${f.type === 'url' ? ' placeholder="https://"' : ''}></label>`;
}
function formHTML(d) {
  const cat = App.cat(d.category), data = d.data, kinds = cat.price_types || ['fixed', 'negotiable'];
  let body = '', last = null;
  for (const f of cat.fields) {
    if (!App.active(f, data)) continue;
    const g = App.groupF(f);
    if (g !== last) { body += `${last ? '</div>' : ''}<div class="sec-h">${esc(g)}</div><div class="fgrid">`; last = g; }
    body += ctl(f, data[f.key], cat);
  }
  body += last ? '</div>' : '';
  const kind = priceKind(cat, data);
  const kindName = { fixed: t('Указать цену'), negotiable: t('Договорная'), none: t('Без цены') };
  const price = `<div class="sec-h">${esc(kinds.includes('fixed') ? priceLabel(cat) : t('Цена'))}</div><div class="fgrid">
    ${kinds.length > 1 ? `<label class="fld wide"><span>${esc(t('Тип цены'))}</span><select data-sf="price_type" data-ctrl-price>${kinds.map((k) => `<option value="${k}" ${kind === k ? 'selected' : ''}>${esc(kindName[k])}</option>`).join('')}</select></label>` : ''}
    ${kind === 'fixed' ? `<label class="fld"><span>${esc(t('Цена'))}<span class="req" aria-hidden="true">*</span></span><input type="number" inputmode="decimal" min="0" step="any" data-sf="price" value="${esc(data.price ?? '')}"></label>
    <label class="fld"><span>${esc(t('Валюта'))}</span><select data-sf="currency">${['AZN', 'USD', 'EUR'].map((c) => `<option ${(data.currency || 'AZN') === c ? 'selected' : ''}>${c}</option>`).join('')}</select></label>` : ''}</div>`;
  const cities = `<label class="fld"><span>${esc(t('Город'))}<span class="req" aria-hidden="true">*</span></span><select data-sf="city" required${cat.location ? ' data-ctrl' : ''}><option value="">${esc(t('Не выбрано'))}</option>${S.cities.map((c) => `<option value="${esc(c.ru)}" ${data.city === c.ru ? 'selected' : ''}>${esc(App.cityT(c.ru))}</option>`).join('')}</select></label>`;
  const landmark = !exact(cat, data) ? '' : `<label class="fld wide"><span>${esc(t('Ориентир'))}</span><input type="text" data-sf="landmark" maxlength="100" value="${esc(data.landmark || '')}"></label>`;
  const places = !cat.location ? '' : `${data.city === 'Баку' ? App.LOC.map(([k, name]) => `<label class="fld"><span>${esc(t(name))}</span><select data-sf="${k}">${App.placeOptions(k, data[k], 'Не выбрано')}</select></label>`).join('') : ''}${landmark}`;
  const inCity = !cat.complexes ? [] : (S.places.complexes || []).filter((c) => c.city === data.city);
  const complex = !inCity.length ? '' : `<label class="fld wide"><span>${esc(t('Жилой комплекс'))}</span><select data-sf="complex_id"><option value="">${esc(t('Не выбрано'))}</option>${inCity.map((c) => `<option value="${c.id}" ${data.complex_id === c.id ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></label>`;
  const mapBox = !exact(cat, data) ? '' : `<div class="fld"><span>${esc(t('Точка на карте'))} · ${esc(t('необязательно, увидят все'))}</span><div id="smap" class="map"></div>
    <button type="button" class="linkbtn" data-a="sunpin" ${data.lat != null ? '' : 'hidden'}>${esc(t('Убрать точку'))}</button></div>`;
  const photos = (data.photos || []).map((u, i) => `<div><img src="${esc(u)}" alt="${esc(t('Фото {n}', { n: i + 1 }))}"><button type="button" class="x" data-a="sprm" data-i="${i}" aria-label="${esc(t('Убрать фото'))}">${ic('x', 12)}</button></div>`).join('');
  return `<form class="sellform" id="sform" data-form="ssave" novalidate>${body}${price}
    <div class="sec-h">${esc(t('Общее'))}</div><div class="fgrid">${cities}${complex}${places}</div>
    ${mapBox}
    <label class="fld"><span>${esc(t('Описание'))}</span><textarea data-sf="description" maxlength="2000" rows="4">${esc(data.description || '')}</textarea></label>
    <div class="fld"><span>${esc(t('Фото'))}</span><div class="pthumbs">${photos}${(data.photos || []).length < 10 ? `<button type="button" class="add" data-a="sadd" aria-label="${esc(t('Прикрепить фото'))}">${ic('plus', 20)}</button>` : ''}</div>
    <input type="file" id="sfile" accept="image/jpeg,image/png,image/webp" multiple hidden></div>
    <p class="form-err" id="sform-err" role="alert"></p></form>`;
}
views.sell = {
  title: () => t('Редактирование'),
  html: (c) => (S.drafts[c.id] ? formHTML(S.drafts[c.id]) : ''),
  mount: (c) => {
    const d = S.drafts[c.id];
    if (!d) return;
    const { lat, lon } = d.data;
    App.mountMap($('#smap'), lat != null ? { lat, lon } : null, (a, b) => {
      d.data.lat = a; d.data.lon = b;
      $('[data-a="sunpin"]').hidden = false;
    });
  },
  foot: (c) => (S.drafts[c.id] ? `<button class="btn primary grow" data-a="ssave" data-id="${c.id}">${esc(t('Сохранить'))}</button><button class="btn" data-a="sdone">${esc(t('Отмена'))}</button>` : ''),
};
// читаем форму в данные черновика
function collect(d) {
  const next = { ...d.data }, multi = {};
  for (const el of $$('#sform [data-sf]')) {
    const k = el.dataset.sf, f = App.fieldOf(d.category, k);
    if (el.dataset.multi !== undefined) { (multi[k] ||= []); if (el.checked) multi[k].push(el.value); continue; }
    const v = el.value.trim();
    if (v === '') { delete next[k]; continue; }
    if (k === 'price' || k === 'complex_id' || (f && (f.type === 'int' || f.type === 'float'))) next[k] = Number(v);
    else if (f && f.type === 'bool') next[k] = v === 'true';
    else if (f && f.type === 'list') next[k] = [...new Set(v.split('\n').map((x) => x.trim()).filter(Boolean))];
    else next[k] = v;
  }
  for (const [k, arr] of Object.entries(multi)) arr.length ? (next[k] = arr) : delete next[k];
  return next;
}
ACT.sedit = (el) => App.go('sell', { id: +el.dataset.id }, true);
ACT.sdone = () => App.closeCv();
// правка опубликованного объявления: данные те же, что у черновика, уходят PATCH-ом
App.editDraft = (l) => {
  const key = `e${l.id}`;
  const data = { ...l.attrs, price_type: l.price_type, currency: l.currency, city: l.city, metro: l.metro || '', settlement: l.settlement || '', landmark: l.landmark || '', ...(l.lat != null && { lat: l.lat, lon: l.lon }), ...(l.complex && { complex_id: l.complex.id }), description: l.description || '', photos: [...(l.photos || [])] };
  if (l.price != null) data.price = Number(l.price);
  S.drafts[key] = { id: key, category: l.category, data, orig: { ...l.attrs }, state: 'edit', listingId: l.id, error: '', busy: false, removed: new Set() };
  App.go('sell', { id: key }, true);
};
async function saveEdit(d) {
  const err = $('#sform-err'), btn = $('[data-a="ssave"]');
  d.data = collect(d);
  const gaps = missing(d);
  if (gaps.length) { err.textContent = t('Не хватает: {list}', { list: gaps.join(', ') }); return; }
  const cat = App.cat(d.category), kind = priceKind(cat, d.data), attrs = {};
  for (const f of cat.fields) {
    const v = d.data[f.key];
    if (App.active(f, d.data) && v != null && v !== '' && !(Array.isArray(v) && !v.length)) attrs[f.key] = v;
    else if (f.key in d.orig) attrs[f.key] = f.type === 'multi' || f.type === 'list' ? [] : ''; // пустое значение убирает поле
  }
  const body = { attrs, description: d.data.description || '', city: d.data.city, ...locationBody(cat, d.data), currency: d.data.currency || 'AZN', photos: d.data.photos || [], price_type: kind, ...(kind === 'fixed' && { price: Number(d.data.price) }) };
  btn.disabled = true;
  err.textContent = '';
  try {
    const res = await App.api(`/listings/${d.listingId}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не удалось сохранить.')));
    delete S.drafts[d.id];
    App.toast(t('Сохранено'));
    App.openMine();
  } catch (e) { err.textContent = App.netErr(e); btn.disabled = false; }
}
App.draftMissing = missing;
ACT.ssave = () => {
  const d = S.drafts[S.cv.data.id];
  if (!d) return;
  if (d.state === 'edit') return saveEdit(d);
  d.data = collect(d);
  d.error = '';
  App.closeCv();
  App.renderMsgs();
  App.toast(t('Сохранено'));
};
// смена управляющего поля или типа цены перерисовывает форму, введённое сохраняем
ACT.sctl = () => { const d = S.drafts[S.cv.data.id]; d.data = collect(d); App.renderCv(false); };
ACT.sprm = (el) => {
  const d = S.drafts[S.cv.data.id], i = +el.dataset.i;
  d.data = collect(d);
  const [gone] = d.data.photos.splice(i, 1);
  d.removed.add(gone);
  App.renderCv(false);
};
ACT.sunpin = () => {
  const d = S.drafts[S.cv.data.id];
  d.data = collect(d);
  delete d.data.lat; delete d.data.lon;
  App.renderCv(false);
};
ACT.sadd = () => {
  if (!S.token) { App.openAuth('login'); return; }
  $('#sfile').click();
};
App.onSellFile = async (input) => {
  const d = S.drafts[S.cv.data.id], err = $('#sform-err');
  d.data = collect(d);
  const room = 10 - (d.data.photos || []).length, files = [...input.files].slice(0, Math.max(room, 0));
  input.value = '';
  if (!files.length) return;
  try {
    const urls = await App.uploadFiles(files);
    d.data.photos = [...(d.data.photos || []), ...urls];
    App.renderCv(false);
  } catch (e) { err.textContent = App.netErr(e); }
};
})();