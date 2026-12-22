/* chrome */
(function (SM) {
  'use strict';

  // من باقي التطبيق
  var KEY_TOKEN = SM.KEY_TOKEN;
  var state = SM.state;

  // دوال شاشات تانية
  var $ = function () { return SM.$.apply(this, arguments); };
  var esc = function () { return SM.esc.apply(this, arguments); };
  var paintRole = function () { return SM.paintRole.apply(this, arguments); };
  var paintServerShown = function () { return SM.paintServerShown.apply(this, arguments); };
  var refreshCurrent = function () { return SM.refreshCurrent.apply(this, arguments); };
  var store = function () { return SM.store.apply(this, arguments); };

  // ------------------------------------------------------------- chrome bits
  function showLogin(message) {
    state.token = '';
    store(KEY_TOKEN, null);
    SM.history = [];
    $('shell').hidden = true;
    $('login').hidden = false;
    var box = $('login-error');
    if (message) { box.textContent = message; box.hidden = false; }
    else { box.hidden = true; }
    paintServerShown();
    $('username').value = state.username || '';
    $('login-btn').disabled = false;
    $('login-btn').textContent = 'دخول';
  }

  function paintTopbar() {
    var manager = state.manager || {};
    var center = state.center || {};
    $('me-name').textContent = manager.name || (manager.assistant ? 'مساعد السنتر' : 'مدير السنتر');
    $('center-name').textContent = center.name || 'السنتر';
    paintRole();
  }

  function showShell() {
    $('login').hidden = true;
    $('shell').hidden = false;
    paintTopbar();
  }

  function setTab(tab) {
    state.tab = tab;
    var buttons = document.querySelectorAll('.tab');
    for (var i = 0; i < buttons.length; i++) {
      var active = buttons[i].getAttribute('data-tab') === tab;
      buttons[i].className = 'tab' + (active ? ' active' : '');
    }
  }

  function setView(html) {
    $('view').innerHTML = html;
    window.scrollTo(0, 0);
  }

  function loading() {
    setView(
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>' +
      '<div class="card"><div class="skeleton"><i></i><i></i><i></i></div></div>'
    );
  }

  function errorBox(title, detail, retry) {
    setView(
      '<div class="card"><div class="error-box">' +
      '<h2 style="font-size:15px">' + esc(title) + '</h2>' +
      '<p>' + esc(detail) + '</p>' +
      '<button class="btn small" type="button" id="retry-btn">جرّب تاني</button>' +
      '</div></div>'
    );
    $('retry-btn').onclick = retry;
  }

  function networkError(err) {
    var detail = err === 'timeout'
      ? 'السيرفر بطّأ في الرد. اتأكد إن اللابتوب شغّال والواي فاي متوصل.'
      : 'مش قادر أوصل للسيرفر. اتأكد إن البرنامج شغّال على اللابتوب وإن الموبايل على نفس الشبكة، وإن العنوان مكتوب صح.';
    errorBox('مفيش اتصال', detail, function () { refreshCurrent(); });
  }

  function sessionEnded(message) {
    showLogin(message || 'انتهت الجلسة. سجّل الدخول تاني.');
  }

  SM.showLogin = showLogin;
  SM.paintTopbar = paintTopbar;
  SM.showShell = showShell;
  SM.setTab = setTab;
  SM.setView = setView;
  SM.loading = loading;
  SM.errorBox = errorBox;
  SM.networkError = networkError;
  SM.sessionEnded = sessionEnded;
})(window.SM = window.SM || {});
