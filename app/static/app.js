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
    const res = await fetch(`/listings?${q}`);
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
  inCompare = false;
  if (a.type === "catalog") loadCatalog(a.filters || {});
  else if (a.type === "sell_form") {
    $("#sandbox").replaceChildren(h("div", "stub", "Форма продажи получена: " + Object.keys(a.data).join(", ")));
  }
  if (document.body.dataset.pane === "chat") $("#tab-sandbox").dataset.new = "";
}

const ROWS = [
  ["Цена", (x) => Number(x.price), (v) => `${nf.format(v)} AZN`, "min"],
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
    const differs = new Set(present).size > 1;
    const target = differs && best ? (best === "min" ? Math.min(...present) : Math.max(...present)) : null;
    const tr = h("tr", differs ? "diff" : "");
    tr.append(h("th", "", label));
    for (const v of vals) {
      const empty = v == null || v === "";
      tr.append(h("td", target !== null && v === target ? "best" : "", empty ? "—" : fmt ? fmt(v) : String(v)));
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

async function ask(text) {
  text = text.trim();
  if (!text || busy) return;
  busy = true;
  send.disabled = true;
  starters.hidden = true;
  addMsg("user", text);
  const bot = addMsg("bot");
  let started = false;
  try {
    const res = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId }),
    });
    if (!res.ok) throw new Error("Сервер не принял сообщение. Повторите попытку.");
    for await (const { event, data } of sse(res)) {
      if (event === "session") sessionId = data.session_id;
      else if (event === "status") bot.textContent = data.text;
      else if (event === "token") {
        if (!started) { bot.textContent = ""; started = true; }
        bot.textContent += data.text;
        scrollDown();
      } else if (event === "action") showAction(data);
      else if (event === "error") throw new Error(data.message);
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
  inCompare = false;
  sessionId = null;
  log.innerHTML = freshLog;
  starters.hidden = false;
  $("#sandbox").innerHTML = emptyState;
  setPane("chat");
  input.focus();
};

fit();
