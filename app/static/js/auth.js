/* Вход, регистрация, восстановление пароля и сессия. Токен лежит в localStorage ("token"), как раньше. */
(() => {
'use strict';
const { $, esc, ic, t, state: S, ACT } = App;
const dlg = $('#auth'), form = $('#auth-form'), err = $('#auth-err');
const pw = $('#pw'), pwForm = $('#pw-form'), pwMsg = $('#pw-msg');
let mode = 'login', pwMode = 'forgot', resetToken = '';

/* ---------- сессия ---------- */
App.setSession = (tk, user) => {
  S.token = tk || null;
  App.store.set('token', tk || null);
  if (tk) {
    if (user) S.user = user;
    App.loadFavs();
    App.startPoll();
  } else {
    S.user = null;
    S.favs.clear();
    App.syncFavs();
    App.stopPoll();
  }
  App.loadRecent();
  App.renderUser();
};
App.renderUser = () => {
  const u = S.user, box = $('#userbox');
  for (const el of document.querySelectorAll('[data-auth]')) el.hidden = !S.token;
  if (!S.token) {
    box.innerHTML = `<button class="nav-item" data-a="login">${ic('user')}<span class="grow">${esc(t('Войти'))}</span></button>`;
    return;
  }
  const name = (u && (u.name || u.email)) || '';
  box.innerHTML = `<div class="userbox"><span class="avatar">${esc((name.trim()[0] || '?').toUpperCase())}</span><span class="who"><b>${esc(name)}</b>${u && u.email && u.name ? `<small>${esc(u.email)}</small>` : ''}</span><button class="icon-btn" data-a="logout" aria-label="${esc(t('Выйти'))}" title="${esc(t('Выйти'))}">${ic('logout')}</button></div>`;
};
App.restoreSession = async () => {
  S.token = App.store.get('token');
  App.renderUser();
  if (!S.token) return;
  try {
    const res = await App.api('/auth/me');
    if (res.ok) { S.user = await res.json(); App.renderUser(); App.loadFavs(); App.startPoll(); App.loadRecent(); }
  } catch {}
};

/* ---------- вход и регистрация ---------- */
function setMode(m) {
  mode = m;
  const reg = m === 'register';
  for (const b of dlg.querySelectorAll('[data-mode]')) b.setAttribute('aria-pressed', String(b.dataset.mode === m));
  $('#reg-fields').hidden = $('#reg-fields').disabled = !reg;
  form.elements.password.minLength = reg ? 6 : 1;
  form.elements.password.autocomplete = reg ? 'new-password' : 'current-password';
  $('#forgot').hidden = reg;
  $('#auth-submit').textContent = t(reg ? 'Зарегистрироваться' : 'Войти');
  err.textContent = '';
}
App.openAuth = (m = 'login') => { setMode(m); if (!dlg.open) dlg.showModal(); };
App.needLogin = () => { App.toast(t('Войдите, чтобы продолжить.')); App.openAuth('login'); };
ACT.login = () => { if (App.isMobile()) App.setSidebar(false); App.openAuth('login'); };
ACT.logout = () => { App.setSession(null); App.newChat(); };
$('#auth-close').onclick = () => dlg.close();
dlg.addEventListener('close', () => { if (!S.token) S.resume = false; });
for (const b of dlg.querySelectorAll('[data-mode]')) b.onclick = () => setMode(b.dataset.mode);

form.onsubmit = async (e) => {
  e.preventDefault();
  const submit = $('#auth-submit');
  if (submit.disabled) return;
  const body = { email: form.elements.email.value.trim(), password: form.elements.password.value };
  if (mode === 'register') Object.assign(body, { name: form.elements.name.value.trim(), phone: form.elements.phone.value.trim() });
  submit.disabled = true;
  err.textContent = '';
  try {
    const res = await fetch(`/auth/${mode}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    const { access_token, user } = await res.json();
    form.reset();
    App.setSession(access_token, user);
    dlg.close();
    if (S.resume) { S.resume = false; App.ask(t('Я вошёл, продолжим')); }
  } catch (e2) {
    err.textContent = App.netErr(e2);
  } finally { submit.disabled = false; }
};

/* ---------- пароль ---------- */
function setPw(m) {
  pwMode = m;
  $('#pw-title').textContent = t(m === 'forgot' ? 'Восстановление пароля' : 'Новый пароль');
  $('#pw-email').hidden = m !== 'forgot';
  pwForm.elements.email.disabled = m !== 'forgot';
  $('#pw-new').hidden = m !== 'reset';
  pwForm.elements.password.disabled = m !== 'reset';
  $('#pw-submit').textContent = t(m === 'forgot' ? 'Отправить ссылку' : 'Сохранить');
  pwMsg.textContent = '';
  pwMsg.className = 'msg-line';
}
ACT.forgot = () => { dlg.close(); setPw('forgot'); pwForm.elements.email.value = form.elements.email.value; pw.showModal(); };
App.openReset = (token) => { resetToken = token; setPw('reset'); if (!pw.open) pw.showModal(); };
$('#pw-close').onclick = () => pw.close();
pwForm.onsubmit = async (e) => {
  e.preventDefault();
  const submit = $('#pw-submit');
  if (submit.disabled) return;
  submit.disabled = true;
  pwMsg.className = 'msg-line';
  pwMsg.textContent = '';
  try {
    const forgot = pwMode === 'forgot';
    const res = await fetch(forgot ? '/auth/forgot' : '/auth/reset', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(forgot ? { email: pwForm.elements.email.value.trim() } : { token: resetToken, password: pwForm.elements.password.value }),
    });
    if (!res.ok) throw new Error(await App.errText(res, t('Не получилось. Повторите попытку.')));
    pwMsg.className = 'msg-line ok';
    pwMsg.textContent = (await res.json()).message || '';
    if (!forgot) { pwForm.elements.password.value = ''; setTimeout(() => { pw.close(); App.openAuth('login'); }, 1400); }
  } catch (e2) {
    pwMsg.textContent = App.netErr(e2);
  } finally { submit.disabled = false; }
};
})();