const $ = (s) => document.querySelector(s);
const h = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
};

const log = $("#log"), input = $("#input"), send = $("#send"), starters = $("#starters");
const freshLog = log.innerHTML, emptyState = $("#sandbox").innerHTML;
const nf = new Intl.NumberFormat("ru-RU");

const LABELS = {
  make: "Марка", model: "Модель", city: "Город", gb: "Коробка", fuel: "Топливо", body: "Кузов",
  price_min: "Цена от", price_max: "Цена до", year_min: "Год от", year_max: "Год до",
  km_max: "Пробег до", sort: "Сортировка",
};
const SORTS = {
  newest: "сначала новые", price_asc: "сначала дешёвые", price_desc: "сначала дорогие",
  year_desc: "сначала новее по году", km_asc: "меньше пробег",
};
const fmtVal = (k, v) =>
  k === "sort" ? SORTS[v] || v
  : k.startsWith("price") ? `${nf.format(v)} AZN`
  : k === "km_max" ? `${nf.format(v)} км`
  : String(v);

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
    c.append(`${LABELS[k] || k}: `, h("b", "", fmtVal(k, v)));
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
    h("p", "spec", [a.year && `${a.year} год`, a.km != null && `${nf.format(a.km)} км`].filter(Boolean).join(", ")),
    h("p", "spec", [a.gb, a.fuel, a.body].filter(Boolean).join(", ")),
    h("p", "city", x.city),
  );
  const btn = h("button", "cmp-btn", "Сравнить");
  btn.type = "button";
  btn.dataset.id = x.id;
  btn.onclick = () => toggleCompare(x);
  body.append(btn);
  const el = h("article", "card");
  el.append(ph, body);
  return el;
}

async function loadCatalog(filters) {
  const box = $("#sandbox");
  const my = ++catalogReq;
  lastFilters = filters;
  inCompare = false;
  box.replaceChildren(chipsEl(filters), h("div", "note", "Загружаю объявления…"));
  try {
    const q = new URLSearchParams({ category: "cars", limit: "50", ...filters });
    const res = await api(`/listings?${q}`);
    if (!res.ok) throw new Error(res.status);
    const items = await res.json();
    if (my !== catalogReq) return;
    if (!items.length) {
      box.replaceChildren(
        chipsEl(filters),
        h("div", "note", "Ничего не найдено. Смягчите условия: например, уберите ограничение по цене или городу."),
      );
      return;
    }
    const grid = h("div", "grid");
    grid.append(...items.map(card));
    const total = items.length >= 50 ? "Показаны первые 50" : "Найдено: " + items.length;
    box.replaceChildren(chipsEl(filters), h("p", "count", total), grid);
    syncButtons();
  } catch {
    if (my !== catalogReq) return;
    const retry = h("button", "ghost-dark", "Повторить");
    retry.onclick = () => loadCatalog(filters);
    box.replaceChildren(chipsEl(filters), h("div", "note", "Не удалось загрузить каталог."), retry);
  }
}

function showAction(a) {
  if (a.type === "login") return showLoginPrompt();
  if (a.type === "sell_form") return openSell(a.data);
  inCompare = false;
  if (a.type === "catalog") loadCatalog(a.filters || {});
  if (document.body.dataset.pane === "chat") $("#tab-sandbox").dataset.new = "";
}

const ROWS = [
  ["Цена", (x) => Number(x.price), (v, x) => `${nf.format(v)} ${x.currency}`, "min"],
  ["Год", (x) => x.attrs.year, null, "max"],
  ["Пробег", (x) => x.attrs.km, (v) => `${nf.format(v)} км`, "min"],
  ["Коробка", (x) => x.attrs.gb],
  ["Топливо", (x) => x.attrs.fuel],
  ["Кузов", (x) => x.attrs.body],
  ["Город", (x) => x.city],
];

function syncButtons() {
  for (const b of document.querySelectorAll(".cmp-btn")) {
    const on = compare.has(Number(b.dataset.id));
    b.setAttribute("aria-pressed", String(on));
    b.textContent = on ? "В сравнении" : "Сравнить";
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
    rm.setAttribute("aria-label", `Убрать ${x.title}`);
    rm.onclick = () => toggleCompare(x);
    c.append(rm);
    bar.append(c);
  }
  const clear = h("button", "ghost-dark", "Очистить");
  clear.onclick = () => {
    compare.clear();
    renderBar();
    if (inCompare) loadCatalog(lastFilters); else syncButtons();
  };
  const go = h("button", "primary", `Сравнить (${compare.size})`);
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
    tr.append(h("th", "", label));
    for (const [i, v] of vals.entries()) {
      const empty = v == null || v === "";
      tr.append(h("td", target !== null && v === target ? "best" : "", empty ? "—" : fmt ? fmt(v, items[i]) : String(v)));
    }
    table.append(tr);
  }
  const back = h("button", "ghost-dark", "К каталогу");
  back.onclick = () => loadCatalog(lastFilters);
  const wrap = h("div", "cmpwrap");
  wrap.append(table);
  $("#sandbox").replaceChildren(
    h("h2", "ctitle", "Сравнение"),
    back,
    h("p", "count", "Строки с различиями выделены, лучшее значение отмечено цветом."),
    wrap,
  );
}

const MAX_PHOTOS = 10;
let pending = [], draft = null;

function thumb(src, onRemove) {
  const t = h("div", "thumb");
  const img = new Image();
  img.src = src;
  img.alt = "Фото";
  const rm = h("button", "", "×");
  rm.type = "button";
  rm.setAttribute("aria-label", "Убрать фото");
  rm.onclick = onRemove;
  t.append(img, rm);
  return t;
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
    if (!token) { openLogin(); throw new Error("Войдите, чтобы отправить фото."); }
    const fd = new FormData();
    for (const p of fresh) fd.append("files", p.file);
    const res = await api("/upload/photos", { method: "POST", body: fd });
    if (res.status === 401) { openLogin(); throw new Error("Войдите, чтобы отправить фото."); }
    if (!res.ok) throw new Error(await errText(res, "Не удалось загрузить фото."));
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
  if (files.length > free) addMsg("bot err", `Можно не больше ${MAX_PHOTOS} фото за раз.`);
  renderAttach();
};

const SELL_FIELDS = [
  { key: "make", label: "Марка", required: true, maxLength: 60 },
  { key: "model", label: "Модель", required: true, maxLength: 60 },
  { key: "year", label: "Год", type: "number", min: 1950, max: 2027, required: true },
  { key: "km", label: "Пробег, км", type: "number", min: 0, max: 2000000, required: true },
  { key: "gb", label: "Коробка", values: ["Автомат", "Механика"] },
  { key: "fuel", label: "Топливо", values: ["Бензин", "Дизель", "Гибрид"] },
  { key: "body", label: "Кузов", values: ["Седан", "Внедорожник", "Хэтчбек"] },
  { key: "price", label: "Цена, AZN", type: "number", min: 0.01, max: 10000000, step: "0.01", required: true },
  { key: "city", label: "Город", values: ["Баку", "Сумгаит", "Гянджа", "Мингечевир"], required: true },
  { key: "description", label: "Описание", area: true, maxLength: 2000 },
];

function addDraftPhotos(urls) {
  for (const u of urls) {
    if (draft.photos.length >= MAX_PHOTOS) break;
    if (!draft.photos.includes(u) && !draft.removed.has(u)) draft.photos.push(u);
  }
}

function openSell(data) {
  draft ??= { values: {}, dirty: new Set(), photos: [], removed: new Set() };
  for (const { key } of SELL_FIELDS)
    if (data[key] != null && !draft.dirty.has(key)) draft.values[key] = String(data[key]);
  addDraftPhotos(data.photos || []);
  if ($(".sell")) renderSell();
  renderCard();
}

let resumeAfterLogin = false;

function showLoginPrompt() {
  if (token) setSession(null);
  $(".loginprompt")?.remove();
  const b = h("button", "primary loginprompt", "Войти");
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
      img.alt = "Фото";
      list.append(img);
    }
    card.append(list);
  }
  card.append(h("div", "price", v.price ? `${nf.format(Number(v.price))} AZN` : "Цена не указана"));
  card.append(h("h3", "", [v.make, v.model, v.year].filter(Boolean).join(" ")));
  const spec = [v.km && `${nf.format(Number(v.km))} км`, v.gb, v.fuel, v.body, v.city].filter(Boolean).join(", ");
  if (spec) card.append(h("p", "spec", spec));
  if (v.description) card.append(h("p", "sc-desc", v.description));
  const err = h("p", "sc-err");
  err.setAttribute("role", "alert");
  const pub = h("button", "primary", "Опубликовать"), edit = h("button", "ghost", "Изменить");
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

function renderSell() {
  catalogReq++;
  inCompare = false;
  const form = h("form", "sell"), fs = h("fieldset");
  for (const f of SELL_FIELDS) {
    const el = h(f.values ? "select" : f.area ? "textarea" : "input");
    if (f.values) {
      for (const v of ["", ...f.values]) {
        const o = h("option", "", v || "Не выбрано");
        o.value = v;
        el.append(o);
      }
    } else if (!f.area) {
      el.type = f.type || "text";
      if (f.type) { el.min = f.min; el.max = f.max; el.step = f.step || "1"; }
    }
    if (f.maxLength) el.maxLength = f.maxLength;
    el.name = f.key;
    el.required = !!f.required;
    el.value = draft.values[f.key] ?? "";
    el.oninput = () => { draft.values[f.key] = el.value; draft.dirty.add(f.key); renderCard(false); };
    const label = h("label", f.area ? "wide" : "", f.label + (f.required ? " *" : ""));
    label.append(el);
    fs.append(label);
  }
  const photos = h("div", "wide", "Фото");
  if (draft.photos.length) {
    const list = h("div", "thumbs");
    list.append(...draft.photos.map((url) => thumb(url, () => {
      draft.removed.add(url);
      draft.photos = draft.photos.filter((u) => u !== url);
      renderSell();
      renderCard(false);
    })));
    photos.append(list);
  } else photos.append(h("span", "", "Фото можно отправить в чат, они появятся здесь."));
  const err = h("p", "auth-err wide");
  err.setAttribute("role", "alert");
  const submit = h("button", "primary", "Опубликовать");
  fs.append(photos, err, submit);
  form.append(h("h2", "", "Продажа машины"), fs);
  form.onsubmit = (e) => { e.preventDefault(); publish((on) => { fs.disabled = on; }, err); };
  $("#sandbox").replaceChildren(form);
}

async function publish(lock, err) {
  err.textContent = "";
  if (busy) { err.textContent = "Дождитесь ответа в чате."; return; }
  if (!token) return openLogin();
  const v = draft.values, attrs = {};
  for (const k of ["make", "model", "year", "km", "gb", "fuel", "body"]) {
    const x = (v[k] ?? "").trim();
    if (x) attrs[k] = x;
  }
  const body = {
    category: "cars", price: v.price, city: v.city,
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
    if (res.status === 401) { openLogin(); err.textContent = "Войдите, чтобы опубликовать."; return; }
    if (!res.ok) { err.textContent = await errText(res, "Не удалось опубликовать."); return; }
    const listing = await res.json();
    draft = null;
    sessionId = null;
    $(".sellcard")?.replaceWith(h("div", "msg bot", `Опубликовано: ${listing.title}`));
    const show = h("button", "ghost-dark", "Открыть каталог");
    show.onclick = () => loadCatalog({});
    catalogReq++;
    $("#sandbox").replaceChildren(h("h2", "ctitle", "Объявление опубликовано"), h("p", "count", listing.title), show);
  } catch {
    err.textContent = "Нет связи с сервером.";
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
      addMsg("bot err", e instanceof TypeError ? "Нет связи с сервером. Проверьте, что он запущен." : e.message);
      input.value = text;
      fit();
      busy = false;
      send.disabled = false;
      return;
    }
  }
  text ||= "Фото машины";
  starters.hidden = true;
  addMsg("user", photos.length ? `${text}\n📎 Фото: ${photos.length}` : text);
  const bot = addMsg("bot");
  let started = false;
  try {
    const res = await api("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId, photos }),
    });
    if (!res.ok) throw new Error(await errText(res, "Сервер не принял сообщение. Повторите попытку."));
    if (photos.length) {
      clearPending();
      if (draft) {
        addDraftPhotos(photos);
        if ($(".sell")) renderSell();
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
      } else if (event === "action") showAction(data);
      else if (event === "error") throw new Error(data.message);
      else if (event === "done" && !started) bot.remove();
    }
  } catch (e) {
    if (!started) bot.remove();
    addMsg("bot err", e instanceof TypeError ? "Нет связи с сервером. Проверьте, что он запущен." : e.message);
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
starters.onclick = (e) => { const q = e.target.closest("button")?.dataset.q; if (q) ask(q); };
for (const t of document.querySelectorAll(".tabs button")) t.onclick = () => setPane(t.dataset.pane);
$("#reset").onclick = () => {
  if (busy) return;
  catalogReq++;
  compare.clear();
  renderBar();
  clearPending();
  draft = null;
  inCompare = false;
  sessionId = null;
  log.innerHTML = freshLog;
  starters.hidden = false;
  $("#sandbox").innerHTML = emptyState;
  setPane("chat");
  input.focus();
};

const TOKEN_KEY = "token";
let token = null;
try { token = localStorage.getItem(TOKEN_KEY); } catch {}

function setSession(t, user) {
  token = t;
  try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch {}
  $("#login").hidden = !!t;
  $("#logout").hidden = !t;
  $("#username").textContent = user ? user.name || user.email : "";
}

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
  $("#auth-submit").textContent = reg ? "Зарегистрироваться" : "Войти";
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
  if ($(".sell")) $("#sandbox").innerHTML = emptyState;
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
    if (!res.ok) { authErr.textContent = await errText(res, "Не получилось. Повторите попытку."); return; }
    const data = await res.json();
    setSession(data.access_token, data.user);
    f.reset();
    dlg.close();
    $(".loginprompt")?.remove();
    if (resumeAfterLogin) {
      resumeAfterLogin = false;
      ask("Я вошёл, продолжим");
    }
  } catch {
    authErr.textContent = "Нет связи с сервером.";
  } finally {
    submit.disabled = false;
  }
};

setSession(token);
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