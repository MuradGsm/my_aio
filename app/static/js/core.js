/* aio.az: ядро. Всё общее живёт в window.App, модули подключаются обычными <script> по порядку (без сборки). */
(() => {
'use strict';
const App = (window.App = { ACT: {}, views: {} });

/* ---------- состояние ---------- */
const S = (App.state = {
  token: null, user: null,
  cats: {}, order: [], cities: [], places: { metro: [], settlement: [] },
  favs: new Set(),
  msgs: [], sid: null, drafts: {}, draftId: null, nid: 0,
  att: [], busy: false, resume: false,
  cv: { open: false, view: null, data: {}, stack: [] },
});

/* ---------- helpers ---------- */
App.$ = (s, r = document) => r.querySelector(s);
App.$$ = (s, r = document) => [...r.querySelectorAll(s)];
App.esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} },
};
App.store = store;
App.isMobile = () => matchMedia('(max-width:900px)').matches;
App.isWide = () => matchMedia('(min-width:1100px)').matches;

/* ---------- язык ---------- */
// t("русский текст {n}", {n: 5}): ключ это русский текст, азербайджанский перевод в i18n.js
let lang = 'ru';
{
  const saved = store.get('lang');
  lang = saved === 'az' || saved === 'ru' ? saved : (navigator.language || '').toLowerCase().startsWith('az') ? 'az' : 'ru';
}
App.lang = () => lang;
App.locale = () => (lang === 'az' ? 'az-AZ' : 'ru-RU');
let nf = new Intl.NumberFormat(App.locale());
App.t = (ru, vars) => {
  const dict = window.AZ || {};
  const s = lang === 'az' && Object.hasOwn(dict, ru) ? dict[ru] : ru;
  return vars ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? '') : s;
};
const t = App.t;
App.money = (n) => nf.format(Number(n));
App.setLang = (l) => {
  lang = l === 'az' ? 'az' : 'ru';
  store.set('lang', lang);
  nf = new Intl.NumberFormat(App.locale());
  document.documentElement.lang = lang;
};
App.applyI18n = (root = document) => {
  for (const el of root.querySelectorAll('[data-i18n]')) el.textContent = t(el.dataset.i18n);
  for (const el of root.querySelectorAll('[data-i18n-ph]')) el.placeholder = t(el.dataset.i18nPh);
  for (const el of root.querySelectorAll('[data-i18n-aria]')) el.setAttribute('aria-label', t(el.dataset.i18nAria));
};

/* ---------- иконки ---------- */
const ICONS = {
  plus: '<path d="M12 5v14M5 12h14"/>', menu: '<path d="M4 7h16M4 12h16M4 17h16"/>', x: '<path d="M18 6 6 18M6 6l12 12"/>',
  up: '<path d="M12 19V5M5 12l7-7 7 7"/>', back: '<path d="M19 12H5M12 19l-7-7 7-7"/>', chevron: '<path d="m9 18 6-6-6-6"/>',
  heart: '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
  message: '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
  phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2Z"/>',
  link: '<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  check: '<path d="M20 6 9 17l-5-5"/>', panel: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M9 3v18"/>',
  edit: '<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  clip: '<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>',
  star: '<path d="m12 2 3.1 6.3 6.9 1-5 4.9 1.2 6.8L12 17.8 5.8 21l1.2-6.8-5-4.9 6.9-1Z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/>',
  car: '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
  home: '<path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z"/>',
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
  bag: '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4ZM3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
  briefcase: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
  landmark: '<path d="M3 22h18M6 18v-7M10 18v-7M14 18v-7M18 18v-7M12 2 3 7v2h18V7Z"/>',
  utensils: '<path d="M3 2v7c0 1.1.9 2 2 2h4a2 2 0 0 0 2-2V2M7 2v20M21 15V2a5 5 0 0 0-5 5v6c0 1.1.9 2 2 2h3Zm0 0v7"/>',
  pin: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
  settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.5 5.1 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.5-6.9A2 2 0 0 0 16.7 4H7.2a2 2 0 0 0-1.7 1.1Z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
};
App.ic = (n, s = 18) => `<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n] || ''}</svg>`;
App.hydrateIcons = (root = document) => { for (const el of root.querySelectorAll('[data-ic]')) el.outerHTML = App.ic(el.dataset.ic); };

/* ---------- разделы: оформление (названия, поля и цены приходят с /categories) ---------- */
// порядок, иконка, раскладка списка и пример запроса для кнопок на старте
App.CAT_UI = {
  cars: { icon: 'car', layout: 'grid', chip: 'body', ex: ['Кроссовер до 30 000 AZN в Баку', 'Bakıda 30 000 AZN-ə qədər krossover'] },
  realty: { icon: 'home', layout: 'grid', chip: 'prop_type', ex: ['2-комнатная квартира в Баку', 'Bakıda 2 otaqlı mənzil'] },
  services: { icon: 'scissors', layout: 'grid', chip: 'service_type', ex: ['Электрик в Баку', 'Bakıda elektrik'] },
  goods: { icon: 'bag', layout: 'grid', chip: 'kind', ex: ['iPhone 15 до 2000 AZN', '2000 AZN-ə qədər iPhone 15'] },
  jobs: { icon: 'briefcase', layout: 'list', chip: 'offer_type', ex: ['Ищу работу бухгалтером', 'Mühasib işi axtarıram'] },
  orgs: { icon: 'landmark', layout: 'list', chip: 'org_type', ex: ['Какие банки есть?', 'Hansı banklar var?'] },
  food: { icon: 'utensils', layout: 'grid', chip: 'venue_type', ex: ['Кофейня в Баку', 'Bakıda qəhvəxana'] },
  places: { icon: 'pin', layout: 'grid', chip: 'place_type', ex: ['Еду в Губу, где отдохнуть?', 'Quba-ya gedirəm, harada istirahət edim?'] },
};
App.ORDER = ['cars', 'realty', 'services', 'goods', 'jobs', 'orgs', 'food', 'places'];
App.cat = (slug) => S.cats[slug];
App.catIcon = (slug) => (App.CAT_UI[slug] || {}).icon || 'bag';
App.catTitle = (slug) => { const c = S.cats[slug]; return c ? (lang === 'az' && c.title_az) || c.title : ''; };
App.fieldsOf = (slug) => (S.cats[slug] ? S.cats[slug].fields : []);
App.fieldOf = (slug, key) => App.fieldsOf(slug).find((f) => f.key === key);
App.priceTypes = (slug) => (S.cats[slug] && S.cats[slug].price_types) || ['fixed', 'negotiable'];

/* ---------- значения полей ---------- */
App.labelF = (f) => (lang === 'az' && f.label_az) || f.label;
App.groupF = (f) => (lang === 'az' && f.group_az) || f.group;
App.valT = (f, v) => {
  if (!f || lang !== 'az' || !f.values_az) return v;
  const i = f.values.indexOf(v);
  return i < 0 ? v : f.values_az[i];
};
App.cityT = (c) => {
  if (lang !== 'az') return c;
  const x = S.cities.find((y) => y.ru === c);
  return x ? x.az : c;
};
// метро и посёлок: название на языке интерфейса и выпадающий список
App.LOC = [['metro', 'Метро'], ['settlement', 'Посёлок']];
App.placeT = (kind, v) => {
  const x = lang === 'az' && S.places[kind].find((y) => y.ru === v);
  return x ? x.az : v;
};
App.placeOptions = (kind, cur, empty) => `<option value="">${App.esc(App.t(empty))}</option>${S.places[kind].map((p) => `<option value="${App.esc(p.ru)}" ${cur === p.ru ? 'selected' : ''}>${App.esc(App.placeT(kind, p.ru))}</option>`).join('')}`;
// условное поле (show_if) действует, только если управляющее поле имеет нужное значение
App.active = (f, data) => Object.entries(f.show_if || {}).every(([k, allowed]) => allowed.includes(data[k]));
App.attrText = (f, v) => {
  if (v == null || v === '') return '';
  if (!f) return String(v);
  if (f.type === 'bool') return v ? t('Да') : t('Нет');
  if (f.type === 'multi') return v.map((x) => App.valT(f, x)).join(', ');
  if (f.type === 'list') return v.join(', ');
  if (f.type === 'enum') return App.valT(f, v);
  if (f.type === 'int' || f.type === 'float') return App.money(v);
  return String(v);
};

/* ---------- цена и подписи карточек ---------- */
const UNIT = { 'За ночь': ' / ночь', 'За вход': ' / вход', 'За человека': ' / чел.', 'За услугу': '', 'За час': ' / час', 'За день': ' / день', 'За м²': ' / м²', 'За км': ' / км', 'За месяц': ' / мес' };
App.priceText = (l) => {
  const a = l.attrs || {};
  if (l.price_type === 'negotiable') return t('Договорная');
  if (l.price == null) return a.free ? t('Бесплатно') : '';
  const cur = l.currency || 'AZN';
  const p = `${App.money(l.price)} ${cur}`;
  if (l.category === 'jobs') {
    if (!a.salary_to) return t('от {p}', { p }) + t(' /мес'); // цена в разделе это нижняя граница
    return (Number(a.salary_to) === Number(l.price) ? p : `${App.money(l.price)}–${App.money(a.salary_to)} ${cur}`) + t(' /мес');
  }
  if (l.category === 'services') return t('от {p}', { p }) + (UNIT[a.price_unit] ? t(UNIT[a.price_unit]) : '');
  if (l.category === 'realty') return p + (a.deal === 'Аренда' ? t(' /мес') : a.deal === 'Посуточно' ? t(' /сутки') : '');
  if (l.category === 'places') return p + (UNIT[a.price_unit] ? t(UNIT[a.price_unit]) : '');
  return p;
};
// вторая строка карточки: самое важное по разделу
App.metaText = (l) => {
  const a = l.attrs || {};
  const F = (k) => App.fieldOf(l.category, k);
  const v = (k) => (a[k] == null || a[k] === '' ? '' : App.attrText(F(k), a[k]));
  if (!S.cats[l.category]) return '';
  const parts = {
    cars: [a.engine ? `${a.engine} ${t('л')}` : '', v('gb'), a.km != null ? t('{n} км', { n: App.money(a.km) }) : ''],
    realty: [v('deal'), v('repair')],
    goods: [v('condition'), a.brand],
    services: [v('service_type'), v('provider_type')],
    jobs: [a.company, v('job_category'), v('employment')],
    orgs: [v('org_type'), a.branches ? t('Отделений: {n}', { n: a.branches }) : ''],
    food: [v('venue_type'), a.cuisine && a.cuisine.length ? App.valT(F('cuisine'), a.cuisine[0]) : '', a.avg_check ? t('чек ~{n} AZN', { n: a.avg_check }) : ''],
    places: [v('place_type'), a.stars ? '★'.repeat(a.stars) : '', a.season ? v('season') : ''],
  }[l.category] || [];
  return parts.filter(Boolean).join(' · ');
};
// цена за м² (у участка за сотку) в валюте объявления; посуточную за метр не считаем
App.unitPrice = (l) => {
  const a = l.attrs || {}, size = a.area || a.sot;
  if (l.category !== 'realty' || l.price == null || !size || a.deal === 'Посуточно') return '';
  return `${App.money(Math.round(l.price / size))} ${l.currency || 'AZN'}/${a.area ? t('м²') : t('сот.')}`;
};
// пожелания покупателя: значения как в app/core/wishes.py
const WISH_AZ = { 'тихо': 'sakit', 'для семьи': 'ailə üçün', 'школа': 'məktəb', 'детский сад': 'uşaq bağçası', 'парк': 'park', 'море': 'dəniz', 'парковка': 'parkinq', 'студентам': 'tələbələr üçün', 'гибкий график': 'çevik qrafik', 'ежедневная оплата': 'gündəlik ödəniş' };
App.wishT = (w) => (lang === 'az' && WISH_AZ[w]) || w;
// что из пожеланий упомянуто в самом объявлении
App.matchedText = (l) => ((l.matched || []).length ? `${t('Упомянуто')}: ${l.matched.map(App.wishT).join(', ')}` : '');
// метки на карточке каталога
App.badges = (l) => {
  const a = l.attrs || {};
  const metro = l.metro ? `${t('м.')} ${App.placeT('metro', l.metro)}` : '';
  if (l.category === 'jobs') {
    const f = (k) => App.fieldOf('jobs', k);
    return [
      l.company_verified ? `✓ ${t('Проверенная компания')}` : '',
      a.urgent === true ? t('Срочно') : '',
      a.experience ? (a.experience === 'Без опыта' ? App.valT(f('experience'), a.experience) : t('Опыт: {v}', { v: App.valT(f('experience'), a.experience) })) : '',
      (a.benefits || []).includes('Официальное оформление') ? App.valT(f('benefits'), 'Официальное оформление') : '',
      metro || (l.settlement ? App.placeT('settlement', l.settlement) : ''),
    ].filter(Boolean);
  }
  if (l.category === 'services') {
    const label = (k) => (a[k] === true ? App.labelF(App.fieldOf('services', k) || { label: k }) : '');
    return [
      label('urgent'), label('visit'), label('online'), label('warranty'),
      metro || (l.settlement ? App.placeT('settlement', l.settlement) : ''),
    ].filter(Boolean);
  }
  if (l.category === 'cars') {
    return ['urgent', 'damaged', 'painted', 'credit', 'barter']
      .map((k) => (a[k] === true ? App.labelF(App.fieldOf('cars', k) || { label: k }) : ''))
      .filter(Boolean);
  }
  if (l.category !== 'realty') return [];
  return [
    App.unitPrice(l),
    l.complex ? l.complex.name : '',
    metro,
    a.floor != null ? `${t('этаж')} ${a.floor}${a.floors_total ? `/${a.floors_total}` : ''}` : '',
    a.documents === 'Купчая (выписка)' ? t('Купчая') : '',
    a.mortgage === true ? t('Ипотека') : '',
    a.seller_type ? App.attrText(App.fieldOf('realty', 'seller_type'), a.seller_type) : '',
  ].filter(Boolean);
};
// фото по ссылкам с нашего сервера, чужие не подставляем
App.photoOf = (l) => ((l.photos || []).find((u) => typeof u === 'string' && u.startsWith('/media/'))) || null;
App.listingsOf = (arr) => arr || [];

/* ---------- сеть ---------- */
App.api = async (url, opts = {}) => {
  const sent = S.token;
  const headers = { ...opts.headers, ...(sent && { Authorization: `Bearer ${sent}` }) };
  const res = await fetch(url, { ...opts, headers });
  if (res.status === 401 && sent && sent === S.token) App.setSession(null);
  return res;
};
App.errText = async (res, fallback) => {
  try {
    const { detail } = await res.json();
    if (typeof detail === 'string' && detail) return detail;
    if (Array.isArray(detail) && detail.length)
      return detail.map((e) => (typeof e === 'string' ? e : String(e.msg || '').replace(/^Value error, /, ''))).filter(Boolean).join('\n') || fallback;
  } catch {}
  return fallback;
};
App.netErr = (e) => (e instanceof TypeError ? t('Нет связи с сервером. Проверьте, что он запущен.') : e.message);
App.getJSON = async (url, fallback) => {
  const res = await App.api(url);
  if (!res.ok) throw new Error(await App.errText(res, fallback || t('Не удалось загрузить.')));
  return res.json();
};
App.sse = async function* (res) {
  const reader = res.body.getReader(), dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      let event = 'message', data = '';
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) data += line.slice(5).trim();
      }
      if (data) yield { event, data: JSON.parse(data) };
    }
  }
};

/* ---------- уведомление ---------- */
let toastT;
App.toast = (m) => {
  const el = App.$('#toast');
  el.textContent = m;
  el.classList.add('show');
  clearTimeout(toastT);
  toastT = setTimeout(() => el.classList.remove('show'), 2600);
};
})();