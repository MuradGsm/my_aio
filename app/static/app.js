const $ = (s) => document.querySelector(s);
const h = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
};

// ---------- язык ----------
const LANG_KEY = "lang";
let lang = "ru";
try {
  const saved = localStorage.getItem(LANG_KEY);
  lang = saved === "az" || saved === "ru" ? saved : (navigator.language || "").toLowerCase().startsWith("az") ? "az" : "ru";
} catch {}
const locale = () => (lang === "az" ? "az-AZ" : "ru-RU");
// t("русский текст {n}", { n: 5 }): ключ — русский текст, азербайджанский перевод в i18n.js
function t(ru, vars) {
  const s = lang === "az" && Object.hasOwn(AZ, ru) ? AZ[ru] : ru;
  return vars ? s.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "") : s;
}
// Значения в базе русские. Перевод только при показе.
const CITY_AZ = { "Баку": "Bakı", "Сумгаит": "Sumqayıt", "Гянджа": "Gəncə", "Мингечевир": "Mingəçevir" };
const cityT = (c) => (lang === "az" && CITY_AZ[c]) || c;
const labelF = (f) => (lang === "az" && f.label_az) || f.label;
const groupF = (f) => (lang === "az" && f.group_az) || f.group;
function valT(f, v) {
  if (lang !== "az" || !f.values_az) return v;
  const i = f.values.indexOf(v);
  return i < 0 ? v : f.values_az[i];
}
const fieldOf = (key) => FIELDS.find((x) => x.key === key);
const attrT = (key, v) => { const f = fieldOf(key); return f ? valT(f, v) : v; };
const fmtDate = (iso, opts = { year: "numeric", month: "numeric", day: "numeric" }) => new Date(iso).toLocaleString(locale(), opts);

const log = $("#log"), input = $("#input"), send = $("#send"), starters = $("#starters");
let nf = new Intl.NumberFormat(locale());
let view = null; // функция, которая заново рисует правую панель (при смене языка)

const greetEl = () => {
  const d = h("div", "msg bot", t("Расскажите, какую машину ищете или что хотите продать."));
  d.dataset.i18n = "Расскажите, какую машину ищете или что хотите продать.";
  return d;
};
const emptyStateEl = () => {
  const box = h("div", "empty"), title = h("h2", "", t("Здесь появится каталог")), p = h("p", "", t("Опишите машину в чате: марку, бюджет или тип кузова. Подходящие объявления откроются на этой панели."));
  title.dataset.i18n = "Здесь появится каталог";
  p.dataset.i18n = "Опишите машину в чате: марку, бюджет или тип кузова. Подходящие объявления откроются на этой панели.";
  box.append(title, p);
  return box;
};

const CITIES = ["Баку", "Сумгаит", "Гянджа", "Мингечевир"];
const CURRENCIES = ["AZN", "USD", "EUR"];
let FIELDS = [], schemaReq = null;

function loadSchema() {
  schemaReq ??= fetch("/categories/cars")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((c) => { FIELDS = c.fields; })
    .catch((e) => { schemaReq = null; throw e; });
  return schemaReq;
}

const isNum = (f) => f.type === "int" || f.type === "float";
const LABELS = { city: "Город", price_min: "Цена от", price_max: "Цена до", sort: "Сортировка" }; // ключи для t()
const SORTS = {
  newest: "сначала новые", price_asc: "сначала дешёвые", price_desc: "сначала дорогие",
  year_desc: "сначала новее по году", year_asc: "сначала старше по году",
  km_asc: "меньше пробег", km_desc: "больше пробег",
};
function labelOf(k) {
  if (LABELS[k]) return t(LABELS[k]);
  const m = k.match(/^(.+)_(min|max)$/);
  const f = fieldOf(m ? m[1] : k);
  if (!f) return k;
  return m ? `${labelF(f)} ${m[2] === "min" ? t("от") : t("до")}` : labelF(f);
}
const fmtVal = (k, v) =>
  k === "sort" ? t(SORTS[v] || v)
  : k.startsWith("price") ? `${nf.format(v)} AZN`
  : k.startsWith("km_") ? t("{n} км", { n: nf.format(v) })
  : String(v) === "true" ? t("да")
  : String(v) === "false" ? t("нет")
  : k === "city" ? cityT(String(v))
  : String(v).split(",").map((x) => attrT(k, x)).join(", ");
const fmtAttr = (f, v) =>
  f.type === "bool" ? (String(v) === "true" ? t("Да") : t("Нет"))
  : f.type === "multi" ? v.map((x) => valT(f, x)).join(", ")
  : f.key === "km" ? nf.format(v)
  : valT(f, String(v));
const badgesOf = (a) => FIELDS
  .filter((f) => f.type === "bool" && f.group === "Сделка" && String(a[f.key]) === "true")
  .map(labelF);
function badgesEl(a) {
  const box = h("div", "badges");
  box.append(...badgesOf(a).map((t) => h("span", "badge", t)));
  return box;
}
// ---------- избранное ----------
const favs = new Set();
const FAV_TEXT = { on: "В избранном", off: "В избранное" };

function paintFav(b) {
  const on = favs.has(Number(b.dataset.id));
  b.setAttribute("aria-pressed", String(on));
  const label = t(on ? "Убрать из избранного" : "В избранное");
  b.setAttribute("aria-label", label);
  b.textContent = b.dataset.text ? `${on ? "♥" : "♡"} ${t(on ? FAV_TEXT.on : FAV_TEXT.off)}` : on ? "♥" : "♡";
}
const syncFavs = () => document.querySelectorAll(".fav").forEach(paintFav);

function favBtn(id, withText = false) {
  const b = h("button", withText ? "fav-text ghost-dark fav" : "fav");
  b.type = "button";
  b.dataset.id = id;
  if (withText) b.dataset.text = "1";
  paintFav(b);
  b.onclick = (e) => { e.preventDefault(); toggleFav(id); };
  return b;
}

async function toggleFav(id) {
  if (!token) return openLogin();
  const was = favs.has(id);
  if (was) favs.delete(id); else favs.add(id); // сразу, без ожидания ответа
  syncFavs();
  try {
    const res = await api(`/favorites/${id}`, { method: was ? "DELETE" : "PUT" });
    if (res.status === 401) return openLogin();
    if (!res.ok) throw new Error(res.status);
  } catch {
    if (!token) return;
    if (was) favs.add(id); else favs.delete(id);
    syncFavs();
  }
}

async function loadFavs() {
  if (!token) return;
  const sent = token;
  try {
    const res = await api("/favorites/ids");
    if (!res.ok || token !== sent) return;
    favs.clear();
    for (const id of await res.json()) favs.add(id);
    syncFavs();
  } catch {}
}

function clearRoute() {
  if (location.hash) history.replaceState(null, "", location.pathname + location.search);
}

let sessionId = null, busy = false, catalogReq = 0;
const compare = new Map();
let lastFilters = {}, inCompare = false;

const scrollDown = () => { log.scrollTop = log.scrollHeight; };

function addMsg(cls, text = "") {
  const el = h("div", `msg ${cls}`, text);
  log.append(el);
  scrollDown();
  return el;
}

async function errText(res, fallback) {
  try {
    const { detail } = await res.json();
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail) && detail.length)
      return detail.map((e) => (typeof e === "string" ? e : e.msg.replace(/^Value error, /, ""))).join("\n");
  } catch {}
  return fallback;
}

async function* sse(res) {
  const reader = res.body.getReader(), dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const block = buf.slice(0, i);
      buf = buf.slice(i + 2);
      let event = "message", data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (data) yield { event, data: JSON.parse(data) };
    }
  }
}

function chipsEl(filters) {
  const chips = h("div", "chips");
  for (const [k, v] of Object.entries(filters)) {
    const c = h("span", "chip");
    c.append(`${labelOf(k)}: `, h("b", "", fmtVal(k, v)));
    chips.append(c);
  }
  return chips;
}

function card(x) {
  const a = x.attrs || {};
  const ph = h("div", "ph");
  const src = (x.photos || [])[0];
  if (src && src.startsWith("/media/")) {
    const img = new Image();
    img.alt = x.title;
    img.loading = "lazy";
    img.src = src;
    img.onerror = () => img.remove();
    ph.append(img);
  }
  const body = h("div", "cb");
  body.append(
    h("div", "price", `${nf.format(Number(x.price))} ${x.currency}`),
    h("h3", "", x.title),
    h("p", "spec", [a.year && t("{n} год", { n: a.year }), a.km != null && t("{n} км", { n: nf.format(a.km) })].filter(Boolean).join(", ")),
    h("p", "spec", [attrT("gb", a.gb), attrT("fuel", a.fuel), attrT("body", a.body)].filter((v) => v != null && v !== "").join(", ")),
    h("p", "city", cityT(x.city)),
  );
  if (x.status === "sold") body.append(h("p", "sold-tag", t("Продано")));
  if (badgesOf(a).length) body.append(badgesEl(a));
  const link = h("a", "open");
  link.href = `#/listing/${x.id}`;
  link.append(ph, body);
  const btn = h("button", "cmp-btn", t("Сравнить"));
  btn.type = "button";
  btn.dataset.id = x.id;
  btn.onclick = () => toggleCompare(x);
  const foot = h("div", "cb");
  foot.style.paddingTop = "0";
  btn.style.marginTop = "0";
  foot.append(btn);
  const el = h("article", "card");
  el.append(link, foot, favBtn(x.id));
  return el;
}

function filtersEl(filters) {
  const form = h("form"), grid = h("div", "f-grid");
  const wrap = (label, wide) => {
    const w = h(wide ? "div" : "label", wide ? "f wide" : "f");
    w.append(h("span", "", label));
    grid.append(w);
    return w;
  };
  const input = (name, type, placeholder) => {
    const e = h("input");
    e.name = name;
    e.type = type;
    if (type === "number") { e.step = "any"; e.min = "0"; }
    if (placeholder) e.placeholder = placeholder;
    e.value = filters[name] ?? "";
    return e;
  };
  const select = (name, options) => {
    const e = h("select");
    e.name = name;
    for (const [v, t] of options) {
      const o = h("option", "", t);
      o.value = v;
      e.append(o);
    }
    e.value = String(filters[name] ?? options[0][0]);
    return e;
  };
  const range = (key, label) => {
    const w = h("div", "f"), r = h("div", "f-range");
    r.append(input(`${key}_min`, "number", t("от")), input(`${key}_max`, "number", t("до")));
    w.append(h("span", "", label), r);
    grid.append(w);
  };
  const any = (values, f) => [["", t("Любой")], ...values.map((v) => [v, f ? valT(f, v) : cityT(v)])];
  wrap(t("Сортировка")).append(select("sort", Object.entries(SORTS).map(([v, ru]) => [v, t(ru)])));
  wrap(t("Город")).append(select("city", any(CITIES)));
  range("price", t("Цена, AZN"));
  for (const f of FIELDS) {
    if (f.key === "vin") continue;
    if (isNum(f)) range(f.key, labelF(f));
    else if (f.type === "str") wrap(labelF(f)).append(input(f.key, "text"));
    else if (f.type === "enum") wrap(labelF(f)).append(select(f.key, any(f.values, f)));
    else if (f.type === "bool") wrap(labelF(f)).append(select(f.key, [["", t("Неважно")], ["true", t("Да")], ["false", t("Нет")]]));
    else {
      const w = wrap(labelF(f), true), list = h("div", "checks");
      const on = String(filters[f.key] ?? "").split(",");
      for (const v of f.values) {
        const l = h("label", "check"), c = h("input");
        c.type = "checkbox";
        c.name = f.key;
        c.value = v;
        c.checked = on.includes(v);
        l.append(c, valT(f, v));
        list.append(l);
      }
      w.append(list);
    }
  }
  const apply = h("button", "primary", t("Показать")), reset = h("button", "ghost-dark", t("Сбросить"));
  reset.type = "button";
  reset.onclick = () => loadCatalog({});
  const btns = h("div", "f-btns");
  btns.append(apply, reset);
  form.append(grid, btns);
  form.onsubmit = (e) => {
    e.preventDefault();
    const next = {};
    for (const [k, raw] of new FormData(form)) {
      const v = raw.trim();
      if (!v || (k === "sort" && v === "newest")) continue;
      next[k] = next[k] ? `${next[k]},${v}` : v;
    }
    loadCatalog(next);
  };
  const box = h("details", "filters");
  const n = Object.keys(filters).length;
  box.append(h("summary", "", n ? t("Фильтры ({n})", { n }) : t("Фильтры")), form);
  return box;
}

const PAGE = 24;

async function loadCatalog(filters) {
  const box = $("#sandbox");
  const my = ++catalogReq;
  view = () => loadCatalog(filters);
  clearRoute();
  lastFilters = filters;
  inCompare = false;
  box.replaceChildren(chipsEl(filters), h("div", "note", t("Загружаю объявления…")));
  const fetchPage = async (offset) => {
    const q = new URLSearchParams({ ...filters, category: "cars", limit: String(PAGE), offset: String(offset) });
    const res = await api(`/listings?${q}`);
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить каталог.")));
    return res.json();
  };
  try {
    await loadSchema();
    const items = await fetchPage(0);
    if (my !== catalogReq) return;
    const head = [filtersEl(filters), chipsEl(filters)];
    if (!items.length) {
      box.replaceChildren(...head, h("div", "note", t("Ничего не найдено. Смягчите условия: например, уберите ограничение по цене или городу.")));
      return;
    }
    const grid = h("div", "grid"), count = h("p", "count");
    const more = h("button", "ghost-dark more", t("Показать ещё"));
    let shown = 0;
    const add = (page) => {
      grid.append(...page.map(card));
      shown += page.length;
      more.hidden = page.length < PAGE;
      count.textContent = more.hidden ? t("Найдено: {n}", { n: shown }) : t("Показано: {n}", { n: shown });
      syncButtons();
    };
    more.onclick = async () => {
      more.disabled = true;
      try {
        const page = await fetchPage(shown);
        if (my !== catalogReq) return;
        add(page);
        more.textContent = t("Показать ещё");
      } catch {
        more.textContent = t("Не загрузилось. Повторить");
      }
      more.disabled = false;
    };
    box.replaceChildren(...head, count, grid, more);
    add(items);
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = () => loadCatalog(filters);
    const reset = h("button", "ghost-dark", t("Сбросить фильтры"));
    reset.onclick = () => loadCatalog({});
    const row = h("div", "f-btns");
    row.append(retry, reset);
    box.replaceChildren(chipsEl(filters), h("div", "note", e instanceof TypeError ? t("Не удалось загрузить каталог.") : e.message), row);
  }
}

function galleryEl(x) {
  const urls = (x.photos || []).filter((u) => u.startsWith("/media/"));
  if (!urls.length) return null;
  const box = h("div", "gallery"), main = h("img", "main"), strip = h("div", "strip");
  const show = (i) => {
    main.src = urls[i];
    main.alt = t("{title}, фото {n}", { title: x.title, n: i + 1 });
    [...strip.children].forEach((b, n) => b.setAttribute("aria-current", String(n === i)));
  };
  urls.forEach((u, i) => {
    const b = h("button"), img = new Image();
    b.type = "button";
    b.setAttribute("aria-label", t("Фото {n}", { n: i + 1 }));
    img.src = u;
    img.alt = "";
    b.append(img);
    b.onclick = () => show(i);
    strip.append(b);
  });
  box.append(main);
  if (urls.length > 1) box.append(strip);
  show(0);
  return box;
}

function sellerEl(x) {
  const box = h("div", "seller");
  if (!x.seller) {
    box.append(h("span", "note", t("Контакты не указаны.")));
    return box;
  }
  const btn = h("button", "primary", t("Показать номер"));
  btn.type = "button";
  btn.onclick = async () => {
    btn.disabled = true;
    try {
      const res = await api(`/listings/${x.id}/phone`);
      if (res.status === 404) return btn.replaceWith(h("span", "", t("Номер не указан")));
      if (!res.ok) throw new Error(res.status);
      const { phone } = await res.json();
      const a = h("a", "", phone);
      a.href = `tel:${phone.replace(/[^+\d]/g, "")}`;
      btn.replaceWith(a);
    } catch {
      btn.disabled = false;
      btn.textContent = t("Не получилось. Повторить");
    }
  };
  box.append(h("b", "", x.seller.name), btn);
  return box;
}

// Форма «Написать продавцу» на странице объявления
function writeEl(x) {
  const box = h("div", "write");
  const open = h("button", "ghost-dark", t("Написать продавцу"));
  open.type = "button";
  open.onclick = () => {
    if (!token) return openLogin();
    open.hidden = true;
    const form = h("form", "compose-inline"), ta = h("textarea"), err = h("p", "auth-err"), go = h("button", "primary", t("Отправить"));
    ta.rows = 3;
    ta.maxLength = 2000;
    ta.required = true;
    ta.placeholder = t("Здравствуйте! Объявление ещё актуально?");
    err.setAttribute("role", "alert");
    form.append(ta, err, go);
    form.onsubmit = async (e) => {
      e.preventDefault();
      const body = ta.value.trim();
      if (!body) return;
      go.disabled = true;
      err.textContent = "";
      try {
        const res = await api("/conversations", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ listing_id: x.id, body }),
        });
        if (res.status === 401) return openLogin();
        if (!res.ok) { err.textContent = await errText(res, t("Не получилось. Повторите попытку.")); return; }
        openThread((await res.json()).conversation_id);
      } catch {
        err.textContent = t("Нет связи с сервером.");
      } finally {
        go.disabled = false;
      }
    };
    box.append(form);
    ta.focus();
  };
  box.append(open);
  return box;
}

async function openListing(id) {
  const box = $("#sandbox");
  const my = ++catalogReq;
  view = () => openListing(id);
  inCompare = false;
  setPane("sandbox");
  const back = h("button", "ghost-dark", t("← К объявлениям"));
  back.onclick = () => loadCatalog(lastFilters);
  box.replaceChildren(back, h("div", "note", t("Загружаю объявление…")));
  try {
    const [res] = await Promise.all([api(`/listings/${id}`), loadSchema()]);
    if (my !== catalogReq) return;
    if (res.status === 404) return box.replaceChildren(back, h("div", "note", t("Объявление не найдено или снято с публикации.")));
    if (!res.ok) throw new Error(res.status);
    const x = await res.json();
    if (my !== catalogReq) return;
    const a = x.attrs || {}, el = h("article", "detail");
    const gallery = galleryEl(x);
    if (gallery) el.append(gallery);
    el.append(
      h("div", "price", `${nf.format(Number(x.price))} ${x.currency}`),
      h("h1", "", x.title),
      h("div", "city", [cityT(x.city), fmtDate(x.created_at)].join(" · ")),
    );
    el.append(favBtn(x.id, true));
    if (x.status === "sold") el.append(h("p", "note", t("Продано")));
    if (badgesOf(a).length) el.append(badgesEl(a));
    const groups = new Map();
    for (const f of FIELDS) {
      if (f.type === "multi" || f.group === "Сделка" || a[f.key] == null || a[f.key] === "") continue;
      if (!groups.has(f.group)) groups.set(f.group, []);
      groups.get(f.group).push(f);
    }
    for (const [name, fields] of groups) {
      const dl = h("dl", "props");
      for (const f of fields) dl.append(h("dt", "", labelF(f)), h("dd", "", fmtAttr(f, a[f.key])));
      el.append(h("h2", "", groupF(fields[0])), dl);
    }
    for (const f of FIELDS) {
      if (f.type !== "multi" || !a[f.key]?.length) continue;
      const tags = h("div", "tags");
      tags.append(...a[f.key].map((v) => h("span", "chip", valT(f, v))));
      el.append(h("h2", "", labelF(f)), tags);
    }
    if (x.description) el.append(h("h2", "", t("Описание")), h("p", "desc", x.description));
    el.append(h("h2", "", t("Продавец")), sellerEl(x));
    if (x.seller && x.status === "active" && x.owner_id !== me?.id) el.append(writeEl(x));
    const rep = h("button", "report-link", t("Пожаловаться"));
    rep.type = "button";
    rep.onclick = () => openReport(x.id);
    el.append(rep);
    box.replaceChildren(back, el);
    box.scrollTop = 0;
  } catch {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = () => openListing(id);
    box.replaceChildren(back, h("div", "note", t("Не удалось загрузить объявление.")), retry);
  }
}

const rep = $("#report"), repForm = $("#report-form");
let reportId = null;

function openReport(id) {
  if (!token) return openLogin();
  reportId = id;
  repForm.reset();
  $("#report-msg").textContent = "";
  $("#report-submit").hidden = false;
  rep.showModal();
}
$("#report-close").onclick = () => rep.close();
repForm.onsubmit = async (e) => {
  e.preventDefault();
  const submit = $("#report-submit"), msg = $("#report-msg");
  submit.disabled = true;
  msg.textContent = "";
  try {
    const res = await api(`/listings/${reportId}/report`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: repForm.reason.value, comment: repForm.comment.value }),
    });
    if (!res.ok) { msg.textContent = await errText(res, t("Не получилось. Повторите попытку.")); return; }
    msg.textContent = t("Жалоба отправлена. Спасибо.");
    submit.hidden = true;
  } catch {
    msg.textContent = t("Нет связи с сервером.");
  } finally {
    submit.disabled = false;
  }
};

const REASONS = Object.fromEntries([...repForm.reason.options].map((o) => [o.value, o.dataset.i18n])); // админка: по-русски

async function openAdmin() {
  const box = $("#sandbox");
  const my = ++catalogReq;
  clearRoute();
  inCompare = false;
  setPane("sandbox");
  box.replaceChildren(h("div", "note", "Загружаю…"));
  try {
    const res = await api("/admin/overview");
    if (!res.ok) throw new Error(await errText(res, "Не удалось загрузить админку."));
    const data = await res.json();
    if (my !== catalogReq) return;
    const root = h("div", "admin");
    const act = (row, text, path, question, cls = "") => {
      const b = h("button", `ghost-dark ${cls}`, text);
      b.type = "button";
      b.onclick = async () => {
        if (question && !confirm(question)) return;
        b.disabled = true;
        try {
          const r = await api(`/admin/${path}`, { method: "POST" });
          if (r.ok) return openAdmin();
          alert(await errText(r, "Не получилось."));
        } catch {
          alert("Нет связи с сервером.");
        }
        b.disabled = false;
      };
      row.querySelector(".acts").append(b);
    };
    const listingRow = (x, head) => {
      const row = h("div", "mrow");
      if (head) row.append(h("b", "", head));
      row.append(h("p", "", `#${x.id} ${x.title}, ${nf.format(Number(x.price))} ${x.currency}, ${x.city}`));
      if (x.description) row.append(h("p", "desc", x.description));
      if (x.photos.length) {
        const s = h("div", "strip");
        for (const u of x.photos) {
          const img = new Image();
          img.src = u;
          img.alt = "";
          s.append(img);
        }
        row.append(s);
      }
      row.append(h("p", "spec", x.owner ? `Продавец: ${x.owner.name} (${x.owner.email})${x.owner.is_banned ? ", забанен" : ""}` : "Без владельца"), h("div", "acts"));
      return row;
    };
    root.append(h("h3", "", `Жалобы: ${data.reports.length}`));
    for (const r of data.reports) {
      const x = r.listing, row = listingRow(x, REASONS[r.reason] || r.reason);
      if (r.comment) row.querySelector("b").after(h("p", "", r.comment));
      act(row, "Отклонить жалобу", `reports/${r.id}/dismiss`);
      act(row, "Заблокировать объявление", `listings/${x.id}/block`, `Заблокировать «${x.title}»?`, "danger");
      if (x.owner && !x.owner.is_admin && !x.owner.is_banned)
        act(row, "Забанить продавца", `users/${x.owner.id}/ban`, `Забанить ${x.owner.email}? Все его объявления пропадут из каталога.`, "danger");
      root.append(row);
    }
    root.append(h("h3", "", `Заблокированные объявления: ${data.blocked.length}`));
    for (const x of data.blocked) {
      const row = listingRow(x);
      act(row, "Разблокировать", `listings/${x.id}/unblock`);
      root.append(row);
    }
    root.append(h("h3", "", `Забаненные пользователи: ${data.banned.length}`));
    for (const u of data.banned) {
      const row = h("div", "mrow");
      row.append(h("p", "", `${u.name} (${u.email})`), h("div", "acts"));
      act(row, "Разбанить", `users/${u.id}/unban`);
      root.append(row);
    }
    box.replaceChildren(h("h2", "ctitle", "Модерация"), root);
  } catch (e) {
    if (my !== catalogReq) return;
    box.replaceChildren(h("div", "note", e instanceof TypeError ? "Нет связи с сервером." : e.message));
  }
}
$("#admin").onclick = openAdmin;

function route() {
  const r = location.hash.match(/^#\/reset\/([\w-]+)$/);
  if (r) {
    clearRoute(); // токен не оставляем в адресной строке
    return openPw(r[1]);
  }
  const m = location.hash.match(/^#\/listing\/(\d+)$/);
  if (m) openListing(m[1]);
}
window.addEventListener("hashchange", () => {
  if (location.hash) route(); else loadCatalog(lastFilters);
});

async function showAction(a) {
  if (a.type === "login") return showLoginPrompt();
  if (a.type === "sell_form") {
    try { await loadSchema(); } catch { return void addMsg("bot err", t("Не удалось загрузить форму. Повторите попытку.")); }
    return openSell(a.data);
  }
  inCompare = false;
  if (a.type === "catalog") loadCatalog(a.filters || {});
  if (a.type === "favorites") openFavorites(false);
  if (document.body.dataset.pane === "chat") $("#tab-sandbox").dataset.new = "";
}

const ROWS = [ // название строки — ключ для t()
  ["Цена", (x) => Number(x.price), (v, x) => `${nf.format(v)} ${x.currency}`, "min"],
  ["Год", (x) => x.attrs.year, null, "max"],
  ["Пробег", (x) => x.attrs.km, (v) => t("{n} км", { n: nf.format(v) }), "min"],
  ["Коробка", (x) => x.attrs.gb, (v) => attrT("gb", v)],
  ["Топливо", (x) => x.attrs.fuel, (v) => attrT("fuel", v)],
  ["Кузов", (x) => x.attrs.body, (v) => attrT("body", v)],
  ["Город", (x) => x.city, (v) => cityT(v)],
];

function syncButtons() {
  for (const b of document.querySelectorAll(".cmp-btn")) {
    const on = compare.has(Number(b.dataset.id));
    b.setAttribute("aria-pressed", String(on));
    b.textContent = t(on ? "В сравнении" : "Сравнить");
    b.disabled = !on && compare.size >= 3;
  }
}

function renderBar() {
  const bar = $("#cmpbar");
  bar.hidden = compare.size === 0;
  bar.replaceChildren();
  for (const x of compare.values()) {
    const c = h("span", "cmpitem", x.title);
    const rm = h("button", "x", "×");
    rm.type = "button";
    rm.setAttribute("aria-label", t("Убрать {title}", { title: x.title }));
    rm.onclick = () => toggleCompare(x);
    c.append(rm);
    bar.append(c);
  }
  const clear = h("button", "ghost-dark", t("Очистить"));
  clear.onclick = () => {
    compare.clear();
    renderBar();
    if (inCompare) loadCatalog(lastFilters); else syncButtons();
  };
  const go = h("button", "primary", t("Сравнить ({n})", { n: compare.size }));
  go.disabled = compare.size < 2;
  go.onclick = compareView;
  bar.append(clear, go);
}

function toggleCompare(x) {
  if (compare.has(x.id)) compare.delete(x.id);
  else if (compare.size < 3) compare.set(x.id, x);
  renderBar();
  if (!inCompare) return syncButtons();
  if (compare.size >= 2) compareView(); else loadCatalog(lastFilters);
}

function compareView() {
  catalogReq++;
  view = compareView;
  clearRoute();
  inCompare = true;
  const items = [...compare.values()];
  const table = h("table", "cmp");
  const head = h("tr");
  head.append(h("th"));
  for (const x of items) {
    const th = h("th");
    const src = (x.photos || [])[0];
    if (src && src.startsWith("/media/")) {
      const img = new Image();
      img.src = src;
      img.alt = x.title;
      img.onerror = () => img.remove();
      th.append(img);
    }
    th.append(h("div", "t", x.title));
    head.append(th);
  }
  table.append(head);
  for (const [label, val, fmt, best] of ROWS) {
    const vals = items.map(val);
    const present = vals.filter((v) => v != null && v !== "");
    const mixed = label === "Цена" && new Set(items.map((x) => x.currency)).size > 1;
    const differs = mixed || new Set(present).size > 1;
    const target = differs && best && !mixed ? (best === "min" ? Math.min(...present) : Math.max(...present)) : null;
    const tr = h("tr", differs ? "diff" : "");
    tr.append(h("th", "", t(label)));
    for (const [i, v] of vals.entries()) {
      const empty = v == null || v === "";
      tr.append(h("td", target !== null && v === target ? "best" : "", empty ? "—" : fmt ? fmt(v, items[i]) : String(v)));
    }
    table.append(tr);
  }
  const back = h("button", "ghost-dark", t("К каталогу"));
  back.onclick = () => loadCatalog(lastFilters);
  const wrap = h("div", "cmpwrap");
  wrap.append(table);
  $("#sandbox").replaceChildren(
    h("h2", "ctitle", t("Сравнение")),
    back,
    h("p", "count", t("Строки с различиями выделены, лучшее значение отмечено цветом.")),
    wrap,
  );
}

const MAX_PHOTOS = 10;
let pending = [], draft = null;

function thumb(src, onRemove) {
  const box = h("div", "thumb");
  const img = new Image();
  img.src = src;
  img.alt = t("Фото");
  const rm = h("button", "", "×");
  rm.type = "button";
  rm.setAttribute("aria-label", t("Убрать фото"));
  rm.onclick = onRemove;
  box.append(img, rm);
  return box;
}

function renderAttach() {
  const box = $("#attach");
  box.hidden = pending.length === 0;
  box.replaceChildren(...pending.map((p) => thumb(p.preview, () => {
    if (busy) return;
    URL.revokeObjectURL(p.preview);
    pending = pending.filter((x) => x !== p);
    renderAttach();
  })));
}

function clearPending() {
  for (const p of pending) URL.revokeObjectURL(p.preview);
  pending = [];
  renderAttach();
}

function openLogin() {
  setMode("login");
  if (!dlg.open) dlg.showModal();
}

async function uploadPending() {
  const fresh = pending.filter((p) => !p.url);
  if (fresh.length) {
    if (!token) { openLogin(); throw new Error(t("Войдите, чтобы отправить фото.")); }
    const fd = new FormData();
    for (const p of fresh) fd.append("files", p.file);
    const res = await api("/upload/photos", { method: "POST", body: fd });
    if (res.status === 401) { openLogin(); throw new Error(t("Войдите, чтобы отправить фото.")); }
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить фото.")));
    const { urls } = await res.json();
    fresh.forEach((p, i) => { p.url = urls[i]; });
  }
  return pending.map((p) => p.url);
}

$("#clip").onclick = () => {
  if (busy) return;
  if (!token) return openLogin();
  $("#file").click();
};
$("#file").onchange = (e) => {
  const files = [...e.target.files];
  e.target.value = "";
  if (busy) return;
  const free = MAX_PHOTOS - pending.length;
  for (const file of files.slice(0, free)) pending.push({ file, preview: URL.createObjectURL(file) });
  if (files.length > free) addMsg("bot err", t("Можно не больше {n} фото за раз.", { n: MAX_PHOTOS }));
  renderAttach();
};

function sellFields() {
  const price = [
    { key: "price", label: t("Цена"), type: "float", min: 0.01, max: 10000000, required: true, group: "Основное", group_az: "Əsas" },
    { key: "currency", label: t("Валюта"), type: "enum", values: CURRENCIES, required: true, group: "Основное", group_az: "Əsas" },
    { key: "city", label: t("Город"), type: "enum", values: CITIES, required: true, group: "Основное", group_az: "Əsas" },
  ];
  const description = { key: "description", label: t("Описание"), type: "area", group: "Описание", group_az: "Təsvir" };
  return [...price, ...FIELDS, description];
}

function addDraftPhotos(urls) {
  for (const u of urls) {
    if (draft.photos.length >= MAX_PHOTOS) break;
    if (!draft.photos.includes(u) && !draft.removed.has(u)) draft.photos.push(u);
  }
}

function openSell(data) {
  draft ??= { values: { currency: "AZN" }, dirty: new Set(), photos: [], removed: new Set() };
  for (const { key } of sellFields())
    if (data[key] != null && !draft.dirty.has(key))
      draft.values[key] = Array.isArray(data[key]) ? [...data[key]] : String(data[key]);
  addDraftPhotos(data.photos || []);
  if ($(".sell:not(.editing)")) renderSell();
  renderCard();
}

let resumeAfterLogin = false;

function showLoginPrompt() {
  if (token) setSession(null);
  $(".loginprompt")?.remove();
  const b = h("button", "primary loginprompt", t("Войти"));
  b.type = "button";
  b.onclick = () => { openLogin(); resumeAfterLogin = true; };
  log.append(b);
  scrollDown();
}

function renderCard(move = true) {
  const old = $(".sellcard");
  const v = draft.values, card = h("div", "sellcard");
  if (draft.photos.length) {
    const list = h("div", "sc-photos");
    for (const url of draft.photos) {
      const img = new Image();
      img.src = url;
      img.alt = t("Фото");
      list.append(img);
    }
    card.append(list);
  }
  card.append(h("div", "price", v.price ? `${nf.format(Number(v.price))} ${v.currency}` : t("Цена не указана")));
  card.append(h("h3", "", [v.make, v.model, v.year].filter(Boolean).join(" ")));
  const spec = [v.km && t("{n} км", { n: nf.format(Number(v.km)) }), attrT("gb", v.gb), attrT("fuel", v.fuel), attrT("body", v.body), v.city && cityT(v.city)].filter(Boolean).join(", ");
  if (spec) card.append(h("p", "spec", spec));
  const extra = FIELDS
    .filter((f) => !["make", "model", "year", "km", "gb", "fuel", "body"].includes(f.key) && f.group !== "Сделка")
    .filter((f) => v[f.key] != null && v[f.key] !== "" && v[f.key].length !== 0)
    .map((f) => `${labelF(f)}: ${fmtAttr({ ...f, key: "" }, v[f.key])}`);
  if (extra.length) card.append(h("p", "sc-desc", extra.join("\n")));
  if (badgesOf(v).length) card.append(badgesEl(v));
  if (v.description) card.append(h("p", "sc-desc", v.description));
  const err = h("p", "sc-err");
  err.setAttribute("role", "alert");
  const pub = h("button", "primary", t("Опубликовать")), edit = h("button", "ghost", t("Изменить"));
  pub.type = edit.type = "button";
  pub.onclick = () => publish((on) => { pub.disabled = edit.disabled = on; }, err);
  edit.onclick = () => {
    if (busy) return;
    renderSell();
    setPane("sandbox");
  };
  const row = h("div", "sc-btns");
  row.append(pub, edit);
  card.append(err, row);
  if (old && !move) return old.replaceWith(card);
  old?.remove();
  log.append(card);
  scrollDown();
}

function fieldEl(f, st) {
  const v = st.values[f.key];
  const set = (val) => {
    if (val === null) delete st.values[f.key]; else st.values[f.key] = val;
    st.dirty.add(f.key);
    if (st === draft) renderCard(false);
  };
  const check = (value, shown, checked, on) => {
    const l = h("label", "check"), c = h("input");
    c.type = "checkbox";
    c.name = f.key;
    c.value = value;
    c.checked = checked;
    c.onchange = () => on(c.checked);
    l.append(c, shown);
    return l;
  };
  if (f.type === "multi") {
    const w = h("div", "wide checks");
    for (const opt of f.values)
      w.append(check(opt, valT(f, opt), (v || []).includes(opt), (yes) => {
        const cur = (st.values[f.key] || []).filter((x) => x !== opt);
        set(yes ? [...cur, opt] : cur);
      }));
    return w;
  }
  if (f.type === "bool" && f.group === "Сделка")
    return check(f.label, labelF(f), String(v) === "true", (yes) => set(yes ? "true" : null));
  const isSelect = f.type === "enum" || f.type === "bool";
  const el = h(isSelect ? "select" : f.type === "area" ? "textarea" : "input");
  if (isSelect) {
    const opts = f.type === "bool"
      ? [["", t("Не указано")], ["true", t("Да")], ["false", t("Нет")]]
      : [...(f.key === "currency" ? [] : [["", t("Не выбрано")]]), ...f.values.map((x) => [x, f.key === "city" ? cityT(x) : valT(f, x)])];
    for (const [val, text] of opts) {
      const o = h("option", "", text);
      o.value = val;
      el.append(o);
    }
  } else if (isNum(f)) {
    el.type = "number";
    el.min = f.min;
    el.max = f.max;
    el.step = f.type === "int" ? "1" : "any";
  } else if (f.type === "area") el.maxLength = 2000;
  else el.maxLength = 60;
  el.name = f.key;
  el.required = !!f.required;
  el.value = v ?? "";
  el.oninput = () => set(el.value);
  const label = h("label", f.type === "area" ? "wide" : "", labelF(f) + (f.required ? " *" : ""));
  label.append(el);
  return label;
}

function renderSell(st = draft) {
  const editing = st !== draft;
  catalogReq++;
  view = () => renderSell(st);
  clearRoute();
  inCompare = false;
  const form = h("form", editing ? "sell editing" : "sell"), fs = h("fieldset");
  let group = null, checks = null;
  for (const f of sellFields()) {
    if (f.group !== group) {
      group = f.group;
      checks = null;
      if (group !== "Описание" && group !== "Оснащение") fs.append(h("h3", "grp-title", groupF(f)));
      if (f.type === "multi") fs.append(h("h3", "grp-title", labelF(f)));
    }
    if (f.type === "bool" && f.group === "Сделка") {
      if (!checks) { checks = h("div", "wide checks"); fs.append(checks); }
      checks.append(fieldEl(f, st));
    } else fs.append(fieldEl(f, st));
  }
  const photos = h("div", "wide", t("Фото"));
  if (st.photos.length) {
    const list = h("div", "thumbs");
    list.append(...st.photos.map((url) => thumb(url, () => {
      st.removed.add(url);
      st.photos = st.photos.filter((u) => u !== url);
      renderSell(st);
      if (!editing) renderCard(false);
    })));
    photos.append(list);
  } else if (!editing) photos.append(h("span", "", t("Фото можно отправить в чат, они появятся здесь.")));
  const err = h("p", "auth-err wide");
  err.setAttribute("role", "alert");
  if (editing) {
    const file = h("input");
    file.type = "file";
    file.multiple = true;
    file.accept = "image/jpeg,image/png,image/webp";
    file.onchange = async () => {
      const files = [...file.files];
      if (!files.length) return;
      if (st.photos.length + files.length > MAX_PHOTOS) { err.textContent = t("Можно не больше {n} фото.", { n: MAX_PHOTOS }); file.value = ""; return; }
      fs.disabled = true;
      err.textContent = "";
      try {
        const fd = new FormData();
        for (const x of files) fd.append("files", x);
        const res = await api("/upload/photos", { method: "POST", body: fd });
        if (!res.ok) { err.textContent = await errText(res, t("Не удалось загрузить фото.")); return; }
        st.photos.push(...(await res.json()).urls);
        if (form.isConnected) renderSell(st);
      } catch {
        err.textContent = t("Нет связи с сервером.");
      } finally {
        fs.disabled = false;
      }
    };
    photos.append(file);
  }
  const submit = h("button", "primary", t(editing ? "Сохранить" : "Опубликовать"));
  fs.append(photos, err, submit);
  form.append(h("h2", "", t(editing ? "Редактирование" : "Продажа машины")), fs);
  const lock = (on) => { fs.disabled = on; };
  form.onsubmit = (e) => { e.preventDefault(); if (editing) saveListing(st, lock, err); else publish(lock, err); };
  $("#sandbox").replaceChildren(form);
}

const STATUS = { active: "В продаже", sold: "Продано", hidden: "Скрыто", blocked: "Заблокировано модератором" }; // ключи для t()

async function openMine() {
  if (!token) return openLogin();
  const box = $("#sandbox");
  const my = ++catalogReq;
  view = openMine;
  clearRoute();
  inCompare = false;
  setPane("sandbox");
  box.replaceChildren(h("div", "note", t("Загружаю…")));
  try {
    const [res] = await Promise.all([api("/listings/my"), loadSchema()]);
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить объявления.")));
    const items = await res.json();
    if (my !== catalogReq) return;
    const list = h("div", "mine");
    list.append(...items.map(mineRow));
    box.replaceChildren(h("h2", "ctitle", t("Мои объявления")), items.length ? list : h("div", "note", t("У вас пока нет объявлений.")));
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = openMine;
    box.replaceChildren(h("div", "note", e instanceof TypeError ? t("Нет связи с сервером.") : e.message), retry);
  }
}

function mineRow(x) {
  const row = h("div", "mrow"), ph = h("div", "ph"), info = h("div", "info"), acts = h("div", "acts");
  const src = (x.photos || [])[0];
  if (src) {
    const img = new Image();
    img.src = src;
    img.alt = x.title;
    img.onerror = () => img.remove();
    ph.append(img);
  }
  const err = h("p", "auth-err");
  err.setAttribute("role", "alert");
  const send_ = async (opts) => {
    err.textContent = "";
    for (const b of acts.children) b.disabled = true;
    try {
      const res = await api(`/listings/${x.id}`, opts);
      if (res.ok) return openMine();
      err.textContent = await errText(res, t("Не получилось. Повторите попытку."));
    } catch {
      err.textContent = t("Нет связи с сервером.");
    }
    for (const b of acts.children) b.disabled = false;
  };
  const btn = (text, fn, cls = "") => {
    const b = h("button", `ghost-dark ${cls}`, text);
    b.type = "button";
    b.onclick = fn;
    acts.append(b);
  };
  const setStatus = (status) => () => send_({
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }),
  });
  btn(t("Редактировать"), () => editListing(x));
  if (x.status === "active") {
    btn(t("Продано"), setStatus("sold"));
    btn(t("Скрыть"), setStatus("hidden"));
  } else if (x.status !== "blocked") btn(t("Вернуть в продажу"), setStatus("active"));
  btn(t("Удалить"), () => {
    if (confirm(t("Удалить «{title}»? Отменить это нельзя.", { title: x.title }))) send_({ method: "DELETE" });
  }, "danger");
  info.append(
    h("div", "price", `${nf.format(Number(x.price))} ${x.currency}`),
    h("h3", "", x.title),
    h("p", "spec", `${t(STATUS[x.status] || x.status)} · ${cityT(x.city)}`),
    acts, err,
  );
  row.append(ph, info);
  return row;
}

function editListing(x) {
  const values = { price: String(Number(x.price)), currency: x.currency, city: x.city, description: x.description };
  for (const [k, v] of Object.entries(x.attrs)) values[k] = Array.isArray(v) ? [...v] : String(v);
  renderSell({ id: x.id, values, dirty: new Set(), photos: [...x.photos], removed: new Set() });
}

async function saveListing(st, lock, err) {
  err.textContent = "";
  const v = st.values, attrs = {};
  for (const { key } of FIELDS) {
    const x = typeof v[key] === "string" ? v[key].trim() : v[key];
    attrs[key] = x == null || x === "" || x.length === 0 ? null : x; // null убирает поле
  }
  lock(true);
  try {
    const res = await api(`/listings/${st.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        price: v.price, currency: v.currency, city: v.city,
        description: (v.description ?? "").trim(), attrs, photos: st.photos,
      }),
    });
    if (!res.ok) { err.textContent = await errText(res, t("Не удалось сохранить.")); return; }
    openMine();
  } catch {
    err.textContent = t("Нет связи с сервером.");
  } finally {
    lock(false);
  }
}

async function publish(lock, err) {
  err.textContent = "";
  if (busy) { err.textContent = t("Дождитесь ответа в чате."); return; }
  if (!token) return openLogin();
  const v = draft.values, attrs = {};
  for (const { key } of FIELDS) {
    const x = typeof v[key] === "string" ? v[key].trim() : v[key];
    if (x != null && x !== "" && x.length !== 0) attrs[key] = x;
  }
  const body = {
    category: "cars", price: v.price, currency: v.currency, city: v.city,
    description: (v.description ?? "").trim(), attrs, photos: draft.photos,
  };
  busy = true;
  send.disabled = true;
  lock(true);
  try {
    const res = await api("/listings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (res.status === 401) { openLogin(); err.textContent = t("Войдите, чтобы опубликовать."); return; }
    if (!res.ok) { err.textContent = await errText(res, t("Не удалось опубликовать.")); return; }
    const listing = await res.json();
    draft = null;
    sessionId = null;
    $(".sellcard")?.replaceWith(h("div", "msg bot", t("Опубликовано: {title}", { title: listing.title })));
    const show = h("button", "ghost-dark", t("Открыть каталог"));
    show.onclick = () => loadCatalog({});
    catalogReq++;
    view = null;
    $("#sandbox").replaceChildren(h("h2", "ctitle", t("Объявление опубликовано")), h("p", "count", listing.title), show);
  } catch {
    err.textContent = t("Нет связи с сервером.");
  } finally {
    busy = false;
    send.disabled = false;
    lock(false);
  }
}

async function ask(text) {
  text = text.trim();
  if ((!text && !pending.length) || busy) return;
  busy = true;
  send.disabled = true;
  let photos = [];
  if (pending.length) {
    try {
      photos = await uploadPending();
    } catch (e) {
      addMsg("bot err", e instanceof TypeError ? t("Нет связи с сервером. Проверьте, что он запущен.") : e.message);
      input.value = text;
      fit();
      busy = false;
      send.disabled = false;
      return;
    }
  }
  text ||= t("Фото машины");
  starters.hidden = true;
  addMsg("user", photos.length ? `${text}\n📎 ${t("Фото: {n}", { n: photos.length })}` : text);
  const bot = addMsg("bot");
  let started = false;
  try {
    const res = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId, photos, lang }),
    });
    if (res.status === 403) sessionId = null; // диалог чужой (например, вышли из аккаунта): следующее сообщение начнёт новый
    if (!res.ok) throw new Error(await errText(res, t("Сервер не принял сообщение. Повторите попытку.")));
    if (photos.length) {
      clearPending();
      if (draft) {
        addDraftPhotos(photos);
        if ($(".sell:not(.editing)")) renderSell();
        renderCard();
      }
    }
    for await (const { event, data } of sse(res)) {
      if (event === "session") sessionId = data.session_id;
      else if (event === "status") bot.textContent = data.text;
      else if (event === "token") {
        if (!started) { bot.textContent = ""; started = true; }
        bot.textContent += data.text;
        scrollDown();
      } else if (event === "action") await showAction(data);
      else if (event === "error") throw new Error(data.message);
      else if (event === "done" && !started) bot.remove();
    }
  } catch (e) {
    if (!started) bot.remove();
    addMsg("bot err", e instanceof TypeError ? t("Нет связи с сервером. Проверьте, что он запущен.") : e.message);
  } finally {
    busy = false;
    send.disabled = false;
    input.focus();
  }
}

function setPane(p) {
  document.body.dataset.pane = p;
  for (const t of document.querySelectorAll(".tabs button")) t.setAttribute("aria-selected", t.dataset.pane === p);
  if (p === "sandbox") delete $("#tab-sandbox").dataset.new;
}

const fit = () => {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 140) + "px";
  input.style.overflowY = input.scrollHeight > 140 ? "auto" : "hidden";
};

$("#form").onsubmit = (e) => {
  e.preventDefault();
  if (busy) return;
  const t = input.value;
  input.value = "";
  fit();
  ask(t);
};
input.oninput = fit;
input.onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#form").requestSubmit(); }
};
starters.onclick = (e) => { const q = e.target.closest("button")?.dataset.q; if (q) ask(t(q)); };
for (const t of document.querySelectorAll(".tabs button")) t.onclick = () => setPane(t.dataset.pane);
$("#reset").onclick = () => {
  if (busy) return;
  catalogReq++;
  clearRoute();
  compare.clear();
  renderBar();
  clearPending();
  draft = null;
  inCompare = false;
  sessionId = null;
  view = null;
  log.replaceChildren(greetEl());
  starters.hidden = false;
  $("#sandbox").replaceChildren(emptyStateEl());
  setPane("chat");
  input.focus();
};

const TOKEN_KEY = "token";
let token = null;
try { token = localStorage.getItem(TOKEN_KEY); } catch {}

let me = null, favsFor = null, unreadTimer = null;
const POLL_MS = 15000; // как часто опрашиваем непрочитанные и новые сообщения в открытой переписке

function setUnread(n) {
  const b = $("#unread");
  b.hidden = !n;
  b.textContent = n > 99 ? "99+" : String(n);
}

async function pollUnread() {
  if (!token || document.hidden) return;
  const sent = token;
  try {
    const res = await api("/conversations/unread");
    if (res.ok && token === sent) setUnread((await res.json()).count);
  } catch {}
}

function setSession(tk, user) {
  token = tk;
  try { tk ? localStorage.setItem(TOKEN_KEY, tk) : localStorage.removeItem(TOKEN_KEY); } catch {}
  for (const id of ["mine", "favorites", "inbox", "chats", "logout"]) $(`#${id}`).hidden = !tk;
  $("#login").hidden = !!tk;
  if (!tk || user) $("#admin").hidden = !user?.is_admin;
  $("#username").textContent = user ? user.name || user.email : "";
  if (tk) {
    if (user) me = user;
    if (favsFor !== tk) { favsFor = tk; loadFavs(); }
    if (!unreadTimer) { pollUnread(); unreadTimer = setInterval(pollUnread, POLL_MS); }
  } else {
    me = null;
    favsFor = null;
    favs.clear();
    syncFavs();
    clearInterval(unreadTimer);
    unreadTimer = null;
    setUnread(0);
  }
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) pollUnread(); });

async function api(url, opts = {}) {
  const sent = token;
  const headers = { ...opts.headers, ...(sent && { Authorization: `Bearer ${sent}` }) };
  const res = await fetch(url, { ...opts, headers });
  if (res.status === 401 && sent && sent === token) setSession(null);
  return res;
}

const dlg = $("#auth"), authForm = $("#auth-form"), authErr = $("#auth-err");
let mode = "login";

function setMode(m) {
  mode = m;
  const reg = m === "register";
  for (const b of dlg.querySelectorAll("[data-mode]")) b.setAttribute("aria-pressed", String(b.dataset.mode === m));
  $("#reg-fields").hidden = $("#reg-fields").disabled = !reg;
  authForm.password.minLength = reg ? 6 : 1;
  authForm.password.autocomplete = reg ? "new-password" : "current-password";
  $("#forgot").hidden = reg;
  $("#auth-submit").textContent = t(reg ? "Зарегистрироваться" : "Войти");
  authErr.textContent = "";
}

$("#login").onclick = () => { setMode("login"); dlg.showModal(); };
$("#logout").onclick = () => {
  if (busy) return;
  setSession(null);
  clearPending();
  draft = null;
  sessionId = null;
  $(".sellcard")?.remove();
  if ($(".sell, .mine, .admin, .favview, .inbox, .threadview")) { view = null; $("#sandbox").replaceChildren(emptyStateEl()); }
};
dlg.addEventListener("close", () => { if (!token) resumeAfterLogin = false; });
$("#auth-close").onclick = () => dlg.close();
for (const b of dlg.querySelectorAll("[data-mode]")) b.onclick = () => setMode(b.dataset.mode);

authForm.onsubmit = async (e) => {
  e.preventDefault();
  const f = authForm, submit = $("#auth-submit");
  if (submit.disabled) return;
  const body = { email: f.email.value.trim(), password: f.password.value };
  if (mode === "register") Object.assign(body, { name: f.elements.name.value.trim(), phone: f.phone.value.trim() });
  submit.disabled = true;
  authErr.textContent = "";
  try {
    const res = await fetch(`/auth/${mode}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!res.ok) { authErr.textContent = await errText(res, t("Не получилось. Повторите попытку.")); return; }
    const data = await res.json();
    setSession(data.access_token, data.user);
    f.reset();
    dlg.close();
    $(".loginprompt")?.remove();
    if (resumeAfterLogin) {
      resumeAfterLogin = false;
      ask(t("Я вошёл, продолжим"));
    }
  } catch {
    authErr.textContent = t("Нет связи с сервером.");
  } finally {
    submit.disabled = false;
  }
};

const pw = $("#pw"), pwForm = $("#pw-form");
let resetToken = null;

function openPw(tok = null) {
  resetToken = tok;
  pwForm.reset();
  $("#pw-email").hidden = pwForm.email.disabled = !!tok;
  $("#pw-new").hidden = pwForm.password.disabled = !tok;
  $("#pw-title").textContent = t(tok ? "Новый пароль" : "Восстановление пароля");
  $("#pw-submit").textContent = t(tok ? "Сохранить" : "Отправить ссылку");
  $("#pw-submit").hidden = false;
  $("#pw-msg").textContent = "";
  if (dlg.open) dlg.close();
  if (!pw.open) pw.showModal();
}

$("#forgot").onclick = () => openPw();
$("#pw-close").onclick = () => pw.close();
pwForm.onsubmit = async (e) => {
  e.preventDefault();
  const submit = $("#pw-submit"), msg = $("#pw-msg");
  submit.disabled = true;
  msg.textContent = "";
  try {
    const res = await fetch(resetToken ? "/auth/reset" : "/auth/forgot", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(resetToken ? { token: resetToken, password: pwForm.password.value } : { email: pwForm.email.value.trim() }),
    });
    if (!res.ok) { msg.textContent = await errText(res, t("Не получилось. Повторите попытку.")); return; }
    msg.textContent = (await res.json()).message;
    submit.hidden = true;
    if (resetToken) setSession(null);
  } catch {
    msg.textContent = t("Нет связи с сервером.");
  } finally {
    submit.disabled = false;
  }
};

$("#mine").onclick = openMine;
// ---------- избранное ----------
async function openFavorites(focus = true) {
  if (!token) return openLogin();
  const box = $("#sandbox"), my = ++catalogReq;
  view = () => openFavorites(false);
  clearRoute();
  inCompare = false;
  if (focus) setPane("sandbox");
  const title = h("h2", "ctitle", t("Избранное"));
  box.replaceChildren(title, h("div", "note", t("Загружаю…")));
  const fetchPage = async (offset) => {
    const res = await api(`/favorites?limit=${PAGE}&offset=${offset}`);
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить избранное.")));
    return res.json();
  };
  try {
    await loadSchema();
    const items = await fetchPage(0);
    if (my !== catalogReq) return;
    if (!items.length) return box.replaceChildren(title, h("div", "note", t("В избранном пока пусто. Нажмите ♡ на карточке объявления.")));
    const wrap = h("div", "favview"), grid = h("div", "grid"), count = h("p", "count"), more = h("button", "ghost-dark more", t("Показать ещё"));
    let shown = 0;
    const add = (page) => {
      for (const x of page) favs.add(x.id);
      grid.append(...page.map(card));
      shown += page.length;
      more.hidden = page.length < PAGE;
      count.textContent = more.hidden ? t("Найдено: {n}", { n: shown }) : t("Показано: {n}", { n: shown });
      syncButtons();
      syncFavs();
    };
    more.onclick = async () => {
      more.disabled = true;
      try {
        const page = await fetchPage(shown);
        if (my !== catalogReq) return;
        add(page);
        more.textContent = t("Показать ещё");
      } catch {
        more.textContent = t("Не загрузилось. Повторить");
      } finally {
        more.disabled = false;
      }
    };
    wrap.append(count, grid, more);
    box.replaceChildren(title, wrap);
    add(items);
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = () => openFavorites(false);
    box.replaceChildren(title, h("div", "note", e instanceof TypeError ? t("Нет связи с сервером.") : e.message), retry);
  }
}

// ---------- история чатов ----------
const DATETIME = { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" };

async function openChats() {
  if (!token) return openLogin();
  const box = $("#sandbox"), my = ++catalogReq;
  view = openChats;
  clearRoute();
  inCompare = false;
  setPane("sandbox");
  const title = h("h2", "ctitle", t("История чатов"));
  box.replaceChildren(title, h("div", "note", t("Загружаю…")));
  try {
    const res = await api("/chats?limit=50");
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить историю.")));
    const items = await res.json();
    if (my !== catalogReq) return;
    const list = h("div", "mine chatlist");
    for (const c of items) list.append(chatRow(c));
    box.replaceChildren(title, items.length ? list : h("div", "note", t("Прошлых диалогов пока нет.")));
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = openChats;
    box.replaceChildren(title, h("div", "note", e instanceof TypeError ? t("Нет связи с сервером.") : e.message), retry);
  }
}

function chatRow(c) {
  const row = h("div", "mrow"), info = h("div", "info"), acts = h("div", "acts");
  const open = h("button", "ghost-dark", t("Открыть")), del = h("button", "ghost-dark danger", t("Удалить"));
  open.type = del.type = "button";
  open.onclick = () => openChat(c.id);
  del.onclick = async () => {
    if (!confirm(t("Удалить этот диалог? Отменить это нельзя."))) return;
    del.disabled = true;
    try {
      const res = await api(`/chats/${c.id}`, { method: "DELETE" });
      if (res.ok || res.status === 404) return row.remove();
    } catch {}
    del.disabled = false;
  };
  acts.append(open, del);
  info.append(h("h3", "", c.title || t("Без названия")), h("p", "spec", fmtDate(c.updated_at, DATETIME)), acts);
  row.append(info);
  return row;
}

async function openChat(id) {
  if (busy) return;
  try {
    const res = await api(`/chats/${id}`);
    if (!res.ok) throw new Error(await errText(res, t("Не удалось открыть диалог.")));
    const d = await res.json();
    clearPending();
    draft = null;
    sessionId = d.id;
    log.replaceChildren();
    for (const turn of d.turns) {
      addMsg("user", turn.user);
      if (turn.reply) addMsg("bot", turn.reply);
    }
    starters.hidden = true;
    setPane("chat");
    input.focus();
  } catch (e) {
    addMsg("bot err", e instanceof TypeError ? t("Нет связи с сервером.") : e.message);
    setPane("chat");
  }
}

// ---------- сообщения продавцу ----------
async function openInbox() {
  if (!token) return openLogin();
  const box = $("#sandbox"), my = ++catalogReq;
  view = openInbox;
  clearRoute();
  inCompare = false;
  setPane("sandbox");
  const title = h("h2", "ctitle", t("Сообщения"));
  box.replaceChildren(title, h("div", "note", t("Загружаю…")));
  try {
    const res = await api("/conversations");
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить сообщения.")));
    const items = await res.json();
    if (my !== catalogReq) return;
    const list = h("div", "mine inbox");
    for (const c of items) list.append(convRow(c));
    box.replaceChildren(title, items.length ? list : h("div", "note", t("Переписок пока нет. Откройте объявление и нажмите «Написать продавцу».")));
    pollUnread();
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = openInbox;
    box.replaceChildren(title, h("div", "note", e instanceof TypeError ? t("Нет связи с сервером.") : e.message), retry);
  }
}

const whoLine = (c) => t(c.role === "buyer" ? "Продавец: {name}" : "Покупатель: {name}", { name: c.with_name });

function convRow(c) {
  const row = h("div", "mrow convrow"), ph = h("div", "ph"), info = h("div", "info");
  if (c.photo) {
    const img = new Image();
    img.src = c.photo;
    img.alt = c.listing_title;
    img.onerror = () => img.remove();
    ph.append(img);
  }
  const head = h("div", "conv-head"), name = h("h3", "", c.listing_title);
  head.append(name);
  if (c.unread) head.append(h("b", "dot", String(c.unread)));
  const note = c.listing_status === null ? t("Объявление удалено") : c.listing_status === "sold" ? t("Продано") : "";
  info.append(head, h("p", "spec", [whoLine(c), note].filter(Boolean).join(" · ")));
  if (c.last) info.append(h("p", "preview", (c.last.mine ? t("Вы: ") : "") + c.last.body.slice(0, 100)));
  row.append(ph, info);
  row.tabIndex = 0;
  row.setAttribute("role", "button");
  row.onclick = () => openThread(c.id);
  row.onkeydown = (e) => { if (e.key === "Enter") openThread(c.id); };
  return row;
}

async function openThread(id) {
  if (!token) return openLogin();
  const box = $("#sandbox"), my = ++catalogReq;
  view = () => openThread(id);
  clearRoute();
  inCompare = false;
  setPane("sandbox");
  const back = h("button", "ghost-dark", t("← К сообщениям"));
  back.onclick = openInbox;
  box.replaceChildren(back, h("div", "note", t("Загружаю…")));
  try {
    const res = await api(`/conversations/${id}`);
    if (res.status === 404) return box.replaceChildren(back, h("div", "note", t("Переписка не найдена.")));
    if (!res.ok) throw new Error(await errText(res, t("Не удалось загрузить сообщения.")));
    const data = await res.json();
    if (my !== catalogReq) return;
    renderThread(box, back, data, my, id);
    pollUnread();
  } catch (e) {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", t("Повторить"));
    retry.onclick = () => openThread(id);
    box.replaceChildren(back, h("div", "note", e instanceof TypeError ? t("Нет связи с сервером.") : e.message), retry);
  }
}

function renderThread(box, back, data, my, id) {
  const c = data.conversation, root = h("div", "threadview");
  const head = h("div", "thread-head");
  if (c.listing_id) {
    const a = h("a", "", c.listing_title);
    a.href = `#/listing/${c.listing_id}`;
    head.append(a);
  } else head.append(h("b", "", c.listing_title));
  head.append(h("p", "spec", whoLine(c)));
  const list = h("div", "thread");
  let lastId = 0;
  const addMessages = (msgs, force = false) => {
    const near = box.scrollHeight - box.scrollTop - box.clientHeight < 120;
    for (const m of msgs) {
      if (m.id <= lastId) continue;
      lastId = m.id;
      const b = h("div", m.mine ? "bub mine" : "bub");
      b.append(h("div", "bt", m.body), h("div", "bm", fmtDate(m.created_at, DATETIME)));
      list.append(b);
    }
    if (force || near) box.scrollTop = box.scrollHeight;
  };
  const form = h("form", "compose-inline"), ta = h("textarea"), err = h("p", "auth-err"), go = h("button", "primary", t("Отправить"));
  ta.rows = 2;
  ta.maxLength = 2000;
  ta.required = true;
  ta.placeholder = t("Сообщение");
  err.setAttribute("role", "alert");
  if (!c.can_send) {
    ta.disabled = go.disabled = true;
    err.textContent = t("В эту переписку писать нельзя.");
  }
  form.append(ta, err, go);
  form.onsubmit = async (e) => {
    e.preventDefault();
    const body = ta.value.trim();
    if (!body) return;
    go.disabled = true;
    err.textContent = "";
    try {
      const res = await api(`/conversations/${id}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body }),
      });
      if (!res.ok) { err.textContent = await errText(res, t("Не получилось. Повторите попытку.")); return; }
      ta.value = "";
      addMessages([await res.json()], true);
    } catch {
      err.textContent = t("Нет связи с сервером.");
    } finally {
      go.disabled = !c.can_send;
    }
  };
  ta.onkeydown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  };
  root.append(head, list, form);
  box.replaceChildren(back, root);
  addMessages(data.messages, true);
  const timer = setInterval(async () => {
    if (my !== catalogReq || !root.isConnected) return clearInterval(timer);
    if (document.hidden) return;
    try {
      const res = await api(`/conversations/${id}?after=${lastId}`);
      if (!res.ok || my !== catalogReq) return;
      const d = await res.json();
      addMessages(d.messages);
      if (d.messages.length) pollUnread();
    } catch {}
  }, POLL_MS);
}

// ---------- переключатель языка ----------
function applyStatic() {
  document.documentElement.lang = lang;
  for (const e of document.querySelectorAll("[data-i18n]")) e.textContent = t(e.dataset.i18n);
  for (const e of document.querySelectorAll("[data-i18n-ph]")) e.placeholder = t(e.dataset.i18nPh);
  for (const e of document.querySelectorAll("[data-i18n-aria]")) e.setAttribute("aria-label", t(e.dataset.i18nAria));
  for (const e of document.querySelectorAll("[data-q]")) e.textContent = t(e.dataset.q);
  for (const b of document.querySelectorAll("[data-lang]")) b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
}

function setLang(l) {
  if (l === lang) return;
  lang = l;
  try { localStorage.setItem(LANG_KEY, l); } catch {}
  nf = new Intl.NumberFormat(locale());
  applyStatic();
  renderBar();
  syncButtons();
  syncFavs();
  if (draft && $(".sellcard")) renderCard(false);
  if (view) view();
}
for (const b of document.querySelectorAll("[data-lang]")) b.onclick = () => setLang(b.dataset.lang);

$("#favorites").onclick = () => openFavorites();
$("#chats").onclick = openChats;
$("#inbox").onclick = openInbox;

$("#browse").onclick = () => { setPane("sandbox"); loadCatalog({}); };

applyStatic();
loadSchema().catch(() => {});
setSession(token);
route();
if (token) {
  const checked = token;
  api("/auth/me")
    .then(async (res) => {
      if (!res.ok) return;
      const user = await res.json();
      if (token === checked) setSession(token, user);
    })
    .catch(() => {});
}

fit();
