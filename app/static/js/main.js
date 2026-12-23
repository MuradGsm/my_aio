/* Запуск: боковая панель, общие обработчики, маршруты (/listing/ID, #/reset/ТОКЕН). */
(() => {
'use strict';
const { $, $$, esc, ic, t, state: S, ACT } = App;

/* ---------- боковая панель ---------- */
App.setSidebar = (open) => {
  const app = $('#app');
  if (App.isMobile()) app.classList.toggle('sb-open', open);
  else app.classList.toggle('sb-off', !open);
};
ACT.sbToggle = () => App.setSidebar(App.isMobile() ? !$('#app').classList.contains('sb-open') : $('#app').classList.contains('sb-off'));
ACT.sbClose = () => App.setSidebar(false);
App.renderSide = () => {
  $('#catNav').innerHTML = App.order().map((s) => `<button class="nav-item" data-a="cat" data-cat="${s}">${ic(App.catIcon(s))}<span class="grow">${esc(App.catTitle(s))}</span></button>`).join('');
  for (const b of $$('[data-lang]')) b.setAttribute('aria-pressed', String(b.dataset.lang === App.lang()));
};

/* ---------- язык ---------- */
ACT.lang = (el) => {
  if (el.dataset.lang === App.lang()) return;
  App.setLang(el.dataset.lang);
  App.applyI18n();
  App.renderSide();
  App.renderSuggest();
  App.renderUser();
  App.renderRecent();
  App.renderMsgs();
  App.syncFavs();
  if (S.cv.open) App.renderCv(false);
};

/* ---------- общие события ---------- */
document.addEventListener('click', (e) => {
  const el = e.target.closest('[data-a]');
  if (el && ACT[el.dataset.a]) ACT[el.dataset.a](el, e);
});
document.addEventListener('keydown', (e) => {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('[role=button][data-a]')) { e.preventDefault(); e.target.click(); }
  if (e.key === 'Escape' && !document.querySelector('dialog[open]')) {
    if (S.cv.open) App.closeCv();
    else if (App.isMobile()) App.setSidebar(false);
  }
});
document.addEventListener('submit', (e) => {
  const f = e.target;
  if (f.id === 'composer') { e.preventDefault(); App.ask($('#input').value); }
  else if (f.dataset.form && ACT[f.dataset.form]) { e.preventDefault(); ACT[f.dataset.form](f, e); }
});
document.addEventListener('change', (e) => {
  const el = e.target;
  if (el.id === 'file') { App.addFiles(el.files); el.value = ''; }
  else if (el.id === 'sfile') App.onSellFile(el);
  else if (el.matches('#fpanel [data-ctrl]')) ACT.rctl();
  else if (el.matches('#sform [data-ctrl], #sform [data-ctrl-price]')) ACT.sctl();
});
$('#input').addEventListener('input', () => { App.autosize(); App.updateSend(); });
$('#input').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && !matchMedia('(pointer:coarse)').matches) { e.preventDefault(); $('#composer').requestSubmit(); }
});

/* ---------- маршруты ---------- */
function route() {
  const h = location.hash;
  let m;
  // старые ссылки вида #/listing/ID переводим на новый адрес
  if ((m = h.match(/^#\/listing\/(\d+)$/))) history.replaceState(null, '', `/listing/${m[1]}`);
  if ((m = location.pathname.match(/^\/listing\/(\d+)$/))) { if (!(S.cv.open && S.cv.view === 'detail' && S.cv.data.id === +m[1])) App.go('detail', { id: +m[1], item: null, error: '', photo: 0 }, true); }
  else if ((m = h.match(/^#\/reset\/([\w.~-]+)$/))) { history.replaceState(null, '', location.pathname + location.search); App.openReset(m[1]); }
}
window.addEventListener('hashchange', route);

/* ---------- старт ---------- */
async function init() {
  document.documentElement.lang = App.lang();
  App.hydrateIcons();
  App.applyI18n();
  await Promise.all([
    App.restoreSession(),
    App.getJSON('/categories').then((list) => { for (const c of list) S.cats[c.slug] = c; }).catch(() => {}),
    App.getJSON('/listings/cities').then((c) => { S.cities = c; }).catch(() => {}),
    App.getJSON('/listings/locations').then((p) => { S.places = p; }).catch(() => {}),
  ]);
  App.renderSide();
  App.renderSuggest();
  App.renderMsgs();
  App.renderRecent();
  App.syncFavs();
  route();
  if (!Object.keys(S.cats).length) App.toast(t('Не удалось загрузить разделы. Обновите страницу.'));
}
App.ready = init();
})();